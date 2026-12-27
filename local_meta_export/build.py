"""Build the sorted archive and the offline viewer."""

import csv
import json
import os
import re
import shutil
import statistics
import time
import zlib
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from . import contacts, facebook, instagram, insights, media, stored
from .source import ExportError, Source

HERE = Path(__file__).parent
BLOCK = 1 << 20
RESERVED = {"con", "prn", "aux", "nul", *(f"{n}{i}" for n in ("com", "lpt") for i in range(1, 10))}


def clean(text, limit=60):
    """A name that is safe on macOS, Windows and Linux."""
    text = re.sub(r'[\x00-\x1f\x7f/\\:*?"<>|\u200b-\u200f\u202a-\u202e\ufe0e\ufe0f]+', " ", text or "")
    text = re.sub(r"\s+", " ", text).strip(" .")[:limit].strip(" .")
    return f"{text} file" if text.lower() in RESERVED else text


class Builder:
    def __init__(self, paths, out=None, tz=None, ocr=None, progress=None):
        self.say = progress or (lambda step, done=0, total=0: None)
        try:
            self.tz = ZoneInfo(tz) if tz else None
        except Exception as e:
            raise ExportError(f"Unknown time zone: {tz}") from e
        self.ocr = ocr
        self.say("Reading the export")
        self.source = Source(paths)
        self.kind = self.source.kind
        base = Path(out) if out else Path(paths[0]).resolve().parent
        self.out = base / f"{self.kind.capitalize()} Archive"
        n = 2
        while self.out.exists():
            self.out = base / f"{self.kind.capitalize()} Archive {n}"
            n += 1
        self.dest, self._taken, self.problems = {}, set(), []

    # time

    def dt(self, t):
        t = max(0, float(t))
        moment = datetime.fromtimestamp(t, timezone.utc)
        return moment.astimezone(self.tz) if self.tz else moment.astimezone()

    def wall(self, t):
        """Local wall clock as a number, so the viewer needs no time zone data."""
        return int(t + self.dt(t).utcoffset().total_seconds()) if t else 0

    # steps

    def run(self):
        size = sum(e.size for e in self.source.entries.values())
        parent = next(p for p in [self.out, *self.out.parents] if p.exists())
        if shutil.disk_usage(parent).free < size * 1.15 + 2e8:
            raise ExportError(f"Not enough free space. About {size * 1.15 / 1e9 + 0.2:.1f} GB is needed.")
        self.a = (facebook if self.kind == "facebook" else instagram).read(self.source)
        self.a.posts.sort(key=lambda p: p.t)
        shown = media.IMAGES | media.VIDEOS | {".jpeg"}
        self.a.media = {u: m for u, m in self.a.media.items() if os.path.splitext(u)[1].lower() in shown}
        seen = set()
        self.a.stories = [s for s in sorted(self.a.stories, key=lambda s: s.t) if not (s.uri in seen or seen.add(s.uri))]
        self.a.comments.sort(key=lambda c: c["t"])
        self.a.threads.sort(key=lambda t: -t.messages[-1].get("timestamp_ms", 0))
        self._plan()
        self._check_parts()
        self._copy()
        self._raw()
        self._thumbs()
        self._best()
        if self.ocr:
            self._read_stories()
        self.say("Writing texts")
        self.people = contacts.collect(self.a)
        self._texts()
        self.say("Building the viewer")
        self._viewer()
        result = self._verify()
        self.source.close()
        return result

    def _put(self, uri, folder, t=0, stem=None):
        if uri not in self.source.entries or uri in self.dest:
            return
        with self.source.entries[uri].open() as f:
            ext = media.true_ext(uri, f.read(12))
        stem = clean(stem or os.path.splitext(os.path.basename(uri))[0], 80) or "file"
        base = f"{folder}/{self.dt(t):%Y-%m-%d_%H%M}_{stem}" if t else f"{folder}/{stem}"
        path, n = base + ext, 2
        while path.casefold() in self._taken:
            path, n = f"{base}_{n}{ext}", n + 1
        self._taken.add(path.casefold())
        self.dest[uri] = path

    def _plan(self):
        for s in self.a.stories:
            self._put(s.uri, f"Stories/{self.dt(s.t).year}" if s.t else "Stories/Undated", s.t)
        for m in self.a.media.values():
            t = self._when(m)
            ext = os.path.splitext(m.uri)[1].lower()
            top = "Videos" if ext in media.VIDEOS else "Photos"
            self._put(m.uri, f"{top}/{self.dt(t).year}" if t else f"{top}/Undated", t)
        used = set()
        for t in self.a.threads:
            group = {"people": "People", "groups": "Groups", "requests": "Spam and unanswered", "notices": "Empty notices"}[t.kind]
            name = clean(t.title, 50) or "No name"
            n, unique = 2, name
            while (group + unique).casefold() in used:
                unique, n = f"{name} {n}", n + 1
            used.add((group + unique).casefold())
            t.folder = f"Messages/{group}/{unique}"
            for m in t.messages:
                for uri in message_files(m):
                    self._put(uri, "Messages/Stickers" if "stickers_used" in uri else f"{t.folder}/media",
                              0 if "stickers_used" in uri else m.get("timestamp_ms", 0) // 1000)
        for uri in self.source.media_names:
            self._put(uri, "Other files/" + (clean(uri.split("/")[-2], 40) if "/" in uri else "files"))

    def _check_parts(self):
        """The data files name every photo and video, so a forgotten ZIP part shows up here."""
        named = {u for p in self.a.posts for u in p.media} | {s.uri for s in self.a.stories} | set(self.a.media)
        named |= {u for t in self.a.threads for m in t.messages for u in message_files(m)}
        lost = [u for u in named if u and "://" not in u and u not in self.source.entries]
        if lost:
            self.problems.append(f"{len(lost):,} photos, videos or files are named in the export but not included. "
                                 "A ZIP part is probably missing. Add all parts and build the archive again.")

    @staticmethod
    def _when(m):
        """Capture time when it is plausible, otherwise the upload time."""
        return m.taken_ts if 631152000 < m.taken_ts <= m.t + 172800 else m.t

    def _copy(self):
        own = {**self.a.media, **getattr(self.a, "story_media", {})}
        for s in self.a.stories:
            own.setdefault(s.uri, None)
        story_time = {s.uri: s for s in self.a.stories}
        total = len(self.dest)
        for n, (uri, rel) in enumerate(self.dest.items(), 1):
            if n % 25 == 0 or n == total:
                self.say("Copying photos, videos and files", n, total)
            entry, target = self.source.entries[uri], self.out / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            m, s = own.get(uri), story_time.get(uri)
            t = s.t if s else self._when(m) if m else 0
            try:
                if uri in own and rel.endswith(".jpg") and entry.size < 80e6 and t:
                    with entry.open() as f:
                        data = f.read()
                    d = self.dt(t)
                    exact = m.taken if m and m.taken else ""
                    offset = "" if exact else f"{d:%z}"[:3] + ":" + f"{d:%z}"[3:5]
                    block = media.exif_block(exact or f"{d:%Y:%m:%d %H:%M:%S}", offset, m.gps if m else (), m.camera if m else ())
                    target.write_bytes(media.tag_jpeg(data, block, (s.text if s else m.caption) or ""))
                else:
                    with entry.open() as f, open(target, "wb") as o:
                        shutil.copyfileobj(f, o, BLOCK)
                    if uri in own and rel.endswith(".mp4") and t:
                        media.tag_mp4(target, t)
                stamp = t or self._stamp_from_name(rel)
                if stamp:
                    os.utime(target, (stamp, stamp))
            except Exception as e:  # report the file and go on with the rest
                self.problems.append(f"{uri}: {e}")

    def _stamp_from_name(self, rel):
        m = re.match(r"(\d{4}-\d\d-\d\d_\d{4})_", rel.rsplit("/", 1)[-1])
        if not m:
            return 0
        d = datetime.strptime(m[1], "%Y-%m-%d_%H%M")
        return (d.replace(tzinfo=self.tz) if self.tz else d).timestamp()

    def _raw(self):
        self.say("Saving the original data files")
        for name in self.source.json_names:
            target = self.out / "Raw data (private)" / name
            target.parent.mkdir(parents=True, exist_ok=True)
            with self.source.entries[name].open() as f, open(target, "wb") as o:
                shutil.copyfileobj(f, o, BLOCK)

    def _thumbs(self):
        self.shown = sorted({p for u, p in self.dest.items() if p.split("/")[0] in ("Photos", "Videos", "Stories")})
        self.index = {p: i for i, p in enumerate(self.shown)}
        folder = self.out / "app" / "thumbs"
        folder.mkdir(parents=True, exist_ok=True)
        ffmpeg, self.looks = media.tool("ffmpeg"), {}
        with ThreadPoolExecutor(max(2, min(8, os.cpu_count() or 2))) as pool:
            jobs = pool.map(lambda i: media.make_thumb(self.out / self.shown[i], folder / f"{i}.jpg", ffmpeg), range(len(self.shown)))
            for i, seen in enumerate(jobs):
                if seen:
                    self.looks[i] = seen
                if i % 50 == 0:
                    self.say("Making thumbnails", i, len(self.shown))

    def _best(self):
        """Copy the most liked pictures. Likes are compared within a year, since the audience changes."""
        years, self.best, days = {}, [], {}
        for p in self.a.posts:
            if p.likes is not None:
                years.setdefault(self.dt(p.t).year, []).append(p.likes)
        middle = {y: statistics.median(v) or 1 for y, v in years.items() if len(v) >= 3}
        ranked = sorted((p for p in self.a.posts if p.likes and self.dt(p.t).year in middle),
                        key=lambda p: -p.likes / middle[self.dt(p.t).year])
        for p in ranked:
            i = next((i for u in p.media if (i := self.index.get(self.dest.get(u, ""))) in self.looks and self.shown[i].endswith((".jpg", ".png"))), None)
            day = f"{self.dt(p.t):%Y-%m-%d}"
            if i is None or days.get(day, 0) >= 2 or any(media.alike(self.looks[i], self.looks[j]) for j in self.best):
                continue
            days[day] = days.get(day, 0) + 1
            self.best.append(i)
            if len(self.best) >= min(100, max(10, len(ranked) // 5)):
                break
        folder = self.out / "Best photos"
        for i in self.best:
            folder.mkdir(exist_ok=True)
            shutil.copy2(self.out / self.shown[i], folder / Path(self.shown[i]).name)

    def _read_stories(self):
        tesseract = media.tool("tesseract")
        if not tesseract:
            self.problems.append("Text recognition was skipped, because Tesseract is not installed.")
            return
        todo = [s for s in self.a.stories if not s.text and self.dest.get(s.uri, "").endswith((".jpg", ".png"))]
        with ThreadPoolExecutor(max(1, (os.cpu_count() or 2) - 1)) as pool:
            for n, (s, text) in enumerate(zip(todo, pool.map(lambda s: media.read_text(self.out / self.dest[s.uri], self.ocr, tesseract), todo)), 1):
                if text:
                    s.text, s.exact = text, False
                if n % 5 == 0:
                    self.say("Reading text on stories", n, len(todo))

    # plain files

    def _write(self, rel, text):
        target = self.out / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8", newline="")

    def _csv(self, rel, head, rows):
        target = self.out / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        # Spreadsheets run cells that start like a formula. A phone number is harmless.
        safe = lambda v: "'" + v if isinstance(v, str) and v[:1] in "=+@-" and v[1:] and not re.fullmatch(r"\+[\d ().;+-]+", v) else v
        with open(target, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f)
            w.writerow(head)
            w.writerows([[safe(v) for v in r] for r in rows])

    def _texts(self):
        stamp = lambda t: f"{self.dt(t):%Y-%m-%d %H:%M}"
        years = {}
        for p in self.a.posts:
            lines = [f"[{stamp(p.t)}]" + (f" {p.place}" if p.place else "") + (f" ({p.likes} likes)" if p.likes is not None else ""), p.text or p.title]
            lines += [f"Event: {e}" for e in p.events] + [f"Link: {' '.join(filter(None, l))}" for l in p.links]
            lines += [f"With: {', '.join(p.people)}"] if p.people else []
            lines += [f"Media: {self.dest[u]}" for u in p.media if u in self.dest]
            years.setdefault(self.dt(p.t).year, []).append("\n".join(filter(None, lines)))
        for y, items in years.items():
            self._write(f"Texts/Posts {y}.txt", "\n\n".join(items) + "\n")
        years = {}
        for c in self.a.comments:
            years.setdefault(self.dt(c["t"]).year, []).append(f"[{stamp(c['t'])}] {c['title']}\n{c['text']}")
        for y, items in years.items():
            self._write(f"Texts/Comments {y}.txt", "\n\n".join(items) + "\n")
        for title, text, t in self.a.notes:
            self._write(f"Texts/Note {clean(title, 50) or 'untitled'}.txt", f"{title}\n\n{text}\n")
        rows = [[stamp(s.t), self.dest.get(s.uri, ""), s.text, "export" if s.exact else "read from image"] for s in self.a.stories if s.text]
        if rows:
            self._csv("Texts/Story texts.csv", ["Date", "File", "Text", "Source"], rows)
        if self.a.connections:
            self._csv("Texts/" + ("Friends.csv" if self.kind == "facebook" else "Followers.csv"), ["Name", "Since"],
                      [[n, stamp(t)] for n, t in sorted(self.a.connections, key=lambda c: c[1])])
        if self.people:
            theirs = lambda rows, own: "; ".join(x[0] for x in rows if x[2] == own)
            self._csv("Contacts/Contacts.csv",
                      ["Name", "Real name", "Relation", "Since", "Messages", "Last message", "Profile", "Profile source", "Phones they wrote", "Emails they wrote",
                       "Profile links they wrote", "Phones and emails you wrote in this chat"],
                      [[p["name"], p["real"], ", ".join(p["relation"]), stamp(p["since"]) if p["since"] else "", p["count"] or "",
                        stamp(p["last"]) if p["last"] else "", p["url"], ("worked out from your reactions" if p["derived"] else "export") if p["url"] else "", theirs(p["phones"], False), theirs(p["emails"], False),
                        theirs(p["links"], False), theirs(p["phones"] + p["emails"], True)] for p in self.people])
            keep = contacts.keep_in_touch(self.people)
            if keep:
                self._csv("Contacts/Keep in touch.csv", ["Name", "Real name", "Months you both wrote", "Messages", "Last message", "Phone or email", "Profile"],
                          [[p["name"], p["real"], p["months"], p["count"], stamp(p["last"]), theirs(p["phones"] + p["emails"], False) or "NONE", p["url"]] for p in keep])
            cards = contacts.vcard(self.people, lambda t: f"{self.dt(t):%Y-%m-%d}")
            if cards:
                self._write("Contacts/Contacts with phone or email.vcf", cards)
        for t in self.a.threads:
            out = []
            for m in t.messages:
                share = m.get("share") or {}
                parts = [m.get("content"), share.get("link"), share.get("share_text")]
                parts += [f"[file: {os.path.relpath(self.dest[u], t.folder)}]" if u in self.dest else "[file missing from the export]" for u in message_files(m)]
                out.append(f"[{stamp(m.get('timestamp_ms', 0) / 1000)}] {m.get('sender_name', '')}: " + "\n".join(filter(None, parts)))
            self._write(f"{t.folder}/chat.txt", "\n".join(out) + "\n")
        self._csv("Raw data (private)/File map.csv", ["Archive path", "Path in the export", "Size", "CRC32 in the export"],
                  [[p, u, self.source.entries[u].size, f"{self.source.entries[u].crc:08x}" if self.source.entries[u].crc is not None else ""] for u, p in self.dest.items()])

    # viewer

    def _js(self, rel, before, value, after=""):
        text = json.dumps(value, ensure_ascii=False, separators=(",", ":")).replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
        self._write(rel, before + text + after)

    def _viewer(self):
        a, ix = self.a, lambda u: self.index.get(self.dest.get(u, ""))
        in_post, posts = set(), []
        for p in a.posts:
            ids = [i for i in map(ix, p.media) if i is not None]
            in_post.update(ids)
            r = {"t": self.wall(p.t), "i": p.title, "x": p.text}
            for k, v in (("m", ids), ("p", p.place), ("l", p.links), ("w", p.people), ("e", p.events), ("g", int(p.group))):
                if v:
                    r[k] = v
            if p.likes is not None:
                r["k"] = p.likes
            posts.append(r)
        stories, at = [], {}
        for s in a.stories:
            if ix(s.uri) is None:
                continue
            at[s.uri] = len(stories)
            r = {"t": self.wall(s.t), "m": ix(s.uri)}
            if s.text:
                r["x"], r["q"] = s.text, int(s.exact)
            stories.append(r)
        items = []
        for m in a.media.values():
            if ix(m.uri) is None:
                continue
            r = {"t": self.wall(self._when(m)), "m": ix(m.uri)}
            for k, v in (("a", m.album), ("c", m.caption), ("p", int(ix(m.uri) in in_post))):
                if v:
                    r[k] = v
            items.append(r)
        items.sort(key=lambda r: r["t"])
        comments = []
        for c in a.comments:
            r = {"t": self.wall(c["t"]), "i": c["title"], "x": c["text"]}
            files = [self.dest[u] for u in c["media"] if u in self.dest]
            if files:
                r["f"] = files
            if c["links"]:
                r["l"] = c["links"]
            comments.append(r)
        threads = [self._thread(n, t) for n, t in enumerate(a.threads)]
        cover = ix(a.cover) if a.cover else None
        if cover is None:
            wide = [p for p in a.posts if p.media and ix(p.media[0]) in self.looks and self.looks[ix(p.media[0])][2] > 1.2]
            wide = wide or [p for p in a.posts if p.media and ix(p.media[0]) in self.looks]
            cover = ix(max(wide, key=lambda p: (p.likes or 0, p.t)).media[0]) if wide else None
        data = {
            "site": self.kind, "made": self.wall(time.time()), "me": {"n": a.owner or "My archive", "a": ix(a.avatar) if a.avatar else None, "c": cover},
            "posts": posts, "stories": stories, "media": items, "comments": comments, "threads": threads,
            "hl": [[n, k] for n, us in a.highlights if (k := [at[u] for u in us if u in at])],
            "notes": [[t, x, self.wall(w)] for t, x, w in a.notes], "M": self.shown,
            "geo": self._places(), "best": self.best, "people": [self._person(p) for p in self.people],
            "nt": [i for i in range(len(self.shown)) if i not in self.looks], "dup": self._lookalikes([*stories, *items]),
            "ins": insights.compute(a, self.dt),
        }
        self._js("app/data.js", "window.D=", data)
        self._js("app/stored.js", "STORED(", stored.tables(self.source, self.dt), ")")
        if data["geo"]:
            shutil.copyfile(HERE / "land.js", self.out / "app/land.js")
        # The number makes browsers load fresh data after an update.
        page = (HERE / "viewer.html").read_text("utf-8").replace('src="app/data.js"', f'src="app/data.js?{int(time.time())}"')
        self._write("START HERE.html", page)

    def _places(self):
        """[latitude, longitude, picture, time, place name] for everything that can go on the map."""
        rows, used = [], set()

        def add(uri, gps, t, name=""):
            i = self.index.get(self.dest.get(uri, ""))
            if i is not None and i not in used and gps and abs(gps[0]) <= 85 and abs(gps[1]) <= 180:
                used.add(i)
                rows.append([round(gps[0], 5), round(gps[1], 5), i, self.wall(t), name])

        names = {u: p.place for p in self.a.posts for u in p.media}
        for m in self.a.media.values():
            add(m.uri, m.gps, self._when(m), names.get(m.uri, ""))
        for s in self.a.stories:
            m = getattr(self.a, "story_media", {}).get(s.uri)
            add(s.uri, m.gps if m else (), s.t)
        for p in self.a.posts:
            for u in p.media:
                add(u, p.gps, p.t, p.place)
        return sorted(rows, key=lambda r: r[3])

    def _person(self, p):
        r = {"n": p["name"]}
        found = lambda rows: [[v, self.wall(t), int(own)] for v, t, own in rows]
        for k, v in (("a", p["real"]), ("g", int(p["derived"])), ("r", p["relation"]), ("s", self.wall(p["since"])), ("u", p["url"]), ("c", p["count"]), ("k", p["months"]), ("z", self.wall(p["last"])),
                     ("p", found(p["phones"])), ("e", found(p["emails"])), ("l", found(p["links"]))):
            if v:
                r[k] = v
        if p["thread"] is not None:
            r["h"] = p["thread"]
        return r

    def _thread(self, n, t):
        people, rows = [self.a.owner], []
        for m in t.messages:
            name = m.get("sender_name") or ""
            if name not in people:
                people.append(name)
            r, e = [self.wall(m.get("timestamp_ms", 0) / 1000), people.index(name), m.get("content") or ""], {}
            uris = [u for u in message_files(m) if "stickers_used" not in u]
            files = [self.dest[u] for u in uris if u in self.dest]
            if files:
                e["f"] = files
            if len(files) < len(uris):
                e["h"] = "[File missing from the export]"
            sticker = (m.get("sticker") or {}).get("uri")
            if sticker in self.dest:
                e["s"] = self.dest[sticker]
            share = m.get("share") or {}
            if share.get("link") and share["link"] not in r[2]:
                e["l"] = share["link"]
            if share.get("share_text"):
                e["h"] = share["share_text"]
            if "call_duration" in m:
                e["c"] = m["call_duration"]
            if m.get("is_unsent"):
                e["u"] = 1
            if m.get("reactions"):
                e["r"] = "".join(x.get("reaction") or "" for x in m["reactions"])
            rows.append(r + [e] if e else r)
        self._js(f"app/m/{n}.js", f"MSG({n},", {"p": people, "m": rows}, ")")
        last = next((m["content"] for m in reversed(t.messages) if m.get("content")), "")
        return {"n": t.title, "g": {"people": 0, "groups": 1, "requests": 2, "notices": 3}[t.kind], "c": len(rows),
                "z": rows[-1][0], "l": last[:90]}

    def _lookalikes(self, rows):
        """Pictures that appear twice within a few days, such as a story that is also a post."""
        rows = sorted((r for r in rows if r["m"] in self.looks and r["t"]), key=lambda r: r["t"])
        same = {}
        for i, r in enumerate(rows):
            for other in rows[max(0, i - 80):i]:
                if r["t"] - other["t"] < 5 * 86400 and media.alike(self.looks[r["m"]], self.looks[other["m"]]):
                    same[r["m"]] = same[other["m"]] = same.get(other["m"], other["m"])
                    break
        return same

    def _verify(self):
        self.say("Checking every file")
        missing = [u for u, p in self.dest.items() if not (self.out / p).exists()]
        for name in self.source.json_names:
            target, crc = self.out / "Raw data (private)" / name, self.source.entries[name].crc
            if not target.exists() or (crc is not None and zlib.crc32(target.read_bytes()) != crc):
                missing.append(name)
        return {
            "folder": str(self.out), "start": str(self.out / "START HERE.html"), "kind": self.kind,
            "files": len(self.source.entries), "missing": missing, "problems": self.problems,
            "posts": len(self.a.posts), "stories": len(self.a.stories), "media": len(self.a.media),
            "chats": sum(t.kind in ("people", "groups") for t in self.a.threads),
            "messages": sum(len(t.messages) for t in self.a.threads), "comments": len(self.a.comments),
        }


def message_files(m):
    out = [x["uri"] for k in ("photos", "videos", "gifs", "audio_files", "files") for x in m.get(k) or [] if x.get("uri")]
    sticker = (m.get("sticker") or {}).get("uri")
    return out + [sticker] if sticker else out
