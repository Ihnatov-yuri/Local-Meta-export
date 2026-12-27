"""Read a Facebook export. Relies on keys, since labels follow the account language."""

import re
from collections import Counter, defaultdict
from urllib.parse import unquote

from .model import Archive, Post, Story, label_groups, load_threads, media_from, media_objects, rows_of, sort_out

PROFILE_ALBUMS = {
    "profile pictures", "profilbilder", "profielfoto's", "profielfoto’s", "photos de profil", "fotos del perfil",
    "fotos de perfil", "immagini del profilo", "zdjęcia profilowe", "основні світлини", "фото профиля", "profil resimleri",
}
COVER_ALBUMS = {
    "cover photos", "titelbilder", "omslagfoto's", "omslagfoto’s", "photos de couverture", "fotos de portada",
    "fotos de capa", "immagini di copertina", "zdjęcia w tle", "світлини обкладинки", "фото обложки", "kapak fotoğrafları",
}
TEXT_LABELS = {"Text", "Tekst", "Texte", "Texto", "Testo", "Текст", "Metin"}


def read(source):
    a = Archive("facebook")
    a.owner, a.threads = load_threads(source)

    for _, data in source.find(r"profile_information\.json$"):
        profile = data.get("profile_v2") or data.get("profile") if isinstance(data, dict) else None
        if isinstance(profile, dict):
            name = profile.get("name")
            a.owner = a.owner or (name.get("full_name", "") if isinstance(name, dict) else name or "")

    for _, data in source.find(r"stories/archived_stories[^/]*\.json$"):
        for s in rows_of(data, "archived_stories"):
            for m in media_objects(s.get("attachments")):
                a.stories.append(Story(s["timestamp"], m["uri"], m.get("description") or ""))
    story_uris = {s.uri for s in a.stories}

    for _, data in source.find(r"posts/your_posts[^/]*\.json$"):
        a.posts += [_post(p) for p in rows_of(data, "your_posts") if p.get("timestamp")]
    for _, data in source.find(r"groups/[^/]*posts[^/]*\.json$"):
        for p in rows_of(data, "group_posts"):
            if p.get("timestamp"):
                post = _post(p)
                post.group = True
                a.posts.append(post)

    def keep(item, album="", text=""):
        if item["uri"] in story_uris or "stickers_used" in item["uri"]:
            return
        m = media_from(item)
        old = a.media.get(m.uri)
        if old:
            old.album = old.album or album
            old.caption = old.caption or m.caption or text
        else:
            m.album, m.caption = album, m.caption or text
            a.media[m.uri] = m

    for _, data in source.find(r"/album/\d+(~\d+)?\.json$"):
        name = data.get("name", "")
        photos = data.get("photos") or []
        for p in photos:
            keep(p, name)
        dated = sorted((p for p in photos if p.get("uri") in source.entries), key=lambda p: p.get("creation_timestamp", 0))
        if dated and name.lower() in PROFILE_ALBUMS:
            a.avatar = dated[-1]["uri"]
        if dated and name.lower() in COVER_ALBUMS:
            a.cover = dated[-1]["uri"]
    for _, data in source.find(r"posts/[^/]*(photos|videos)[^/]*\.json$"):
        for prefix in ("other_photos", "videos"):
            if isinstance(data, dict):
                for p in rows_of(data, prefix):
                    if p.get("uri"):
                        keep(p)
    for post in a.posts:
        for item in post.raw_media:
            keep(item, text=post.text)

    for _, data in source.find(r"comments_and_reactions/comments[^/]*\.json$|/comments/comments[^/]*\.json$"):
        for c in rows_of(data, "comments"):
            if not c.get("timestamp"):
                continue
            text = "\n".join(d["comment"].get("comment") or "" for d in c.get("data", []) if isinstance(d.get("comment"), dict))
            links = [["", d["external_context"]["url"]] for d in _parts(c) if (d.get("external_context") or {}).get("url")]
            a.comments.append({"t": c["timestamp"], "title": c.get("title") or "", "text": text,
                               "media": [m["uri"] for m in media_objects(c.get("attachments"))], "links": links})

    for _, data in source.find(r"/notes\.json$"):
        for n in rows_of(data, "notes"):
            a.notes.append((n.get("title") or "", n.get("text") or "", n.get("created_timestamp") or n.get("updated_timestamp") or 0))
    for _, data in source.find(r"friends/(your_)?friends\.json$"):
        a.connections += [(f.get("name", ""), f["timestamp"]) for f in rows_of(data, "friends") if f.get("timestamp")]

    for _, data in source.find(r"followers/who_you[^/]*followed\.json$"):
        a.following += [(f.get("name", ""), f["timestamp"]) for f in rows_of(data, "following") if f.get("timestamp")]

    _highlights(source, a)
    _profile_urls(source, a)
    sort_out(a)
    return a


POST_OF = re.compile(r"https?://(?:www\.|m\.)?facebook\.com/([\w.%-]{4,})/(?:posts|videos|photos|activity)/")
POST_OF_ID = re.compile(r"https?://(?:www\.|m\.)?facebook\.com/(?:permalink|story|profile)\.php\?(?:\S*&)?id=(\d+)")
NOT_USERS = {"groups", "events", "pages", "watch", "photo", "stories", "reel", "share", "permalink.php"}


def _profile_urls(source, a):
    """Friends come without an address. Reactions name the author of a post next to the address of the post."""
    known = {" ".join(n.split()).casefold(): n for n, _ in a.connections}
    seen = defaultdict(Counter)
    for _, data in source.find(r"likes_and_reactions[^/]*\.json$"):
        for row in data if isinstance(data, list) else []:
            texts = [t for g in label_groups(row) for t in g]
            users = {unquote(u) for t in texts for u in POST_OF.findall(t)} - NOT_USERS
            users |= {f"profile.php?id={i}" for t in texts for i in POST_OF_ID.findall(t)}
            names = {known[k] for t in texts if (k := " ".join(t.split()).casefold()) in known}
            if len(users) == 1 and len(names) == 1:
                seen[names.pop()][users.pop()] += 1
    owners = Counter(u for c in seen.values() for u in c)
    for name, users in seen.items():
        user, n = users.most_common(1)[0]
        # Two people with one name, or a post on someone else's page, give a mixed picture: leave those out.
        if n / sum(users.values()) >= 0.7 and owners[user] == 1:
            a.profile_urls[name] = f"https://www.facebook.com/{user}"
            a.derived_urls.add(name)


def _parts(item):
    return [d for att in item.get("attachments") or [] for d in att.get("data") or []]


def _post(p):
    post = Post(p["timestamp"], title=p.get("title") or "")
    post.text = "\n".join(d["post"] for d in p.get("data") or [] if isinstance(d, dict) and d.get("post"))
    post.raw_media, extra = [], []
    for d in _parts(p):
        m = d.get("media")
        if m and m.get("uri") and m["uri"] not in post.media:
            post.media.append(m["uri"])
            post.raw_media.append(m)
            if m.get("description") and m["description"] not in extra + [post.text]:
                extra.append(m["description"])
        if d.get("text") and d["text"] not in extra + [post.text]:
            extra.append(d["text"])
        place = (d.get("place") or {}).get("name")
        if place and place not in post.place:
            post.place = f"{post.place}, {place}" if post.place else place
        spot = (d.get("place") or {}).get("coordinate") or {}
        if spot.get("latitude") and spot.get("longitude") and not post.gps:
            post.gps = (float(spot["latitude"]), float(spot["longitude"]))
        link = d.get("external_context")
        if link and (link.get("url") or link.get("name")):
            post.links.append([link.get("name") or "", link.get("url") or ""])
        event = d.get("event") or d.get("life_event")
        if event:
            post.events.append(event.get("name") or event.get("title") or "")
    post.text = "\n\n".join(x for x in [post.text, *extra] if x)
    post.people = [t.get("name", "") if isinstance(t, dict) else str(t) for t in p.get("tags") or []]
    return post


def _highlights(source, a):
    """Story highlights keep the typed text and the order of stories."""
    stories = {s.uri: s for s in a.stories}
    for _, data in source.find(r"stories/[^/]*highlight[^/]*\.json$"):
        for h in data if isinstance(data, list) else [data]:
            fields = h.get("label_values") or []
            name = next((f["value"] for f in fields if isinstance(f.get("value"), str) and f["value"]), "")
            uris = []
            for f in fields:
                for item in f.get("dict") or []:
                    found = [u for u in dict.fromkeys(m["uri"] for m in media_objects(item)) if u in stories]
                    texts = list(dict.fromkeys(_labelled(item, TEXT_LABELS, [])))
                    if found and texts and not stories[found[0]].text:
                        stories[found[0]].text = "\n".join(texts)
                    uris += found
            if uris:
                a.highlights.append((name, list(dict.fromkeys(uris))))


def _labelled(value, labels, out):
    if isinstance(value, dict):
        if value.get("label") in labels and isinstance(value.get("value"), str) and value["value"].strip():
            out.append(value["value"].strip())
        for v in value.values():
            _labelled(v, labels, out)
    elif isinstance(value, list):
        for v in value:
            _labelled(v, labels, out)
    return out
