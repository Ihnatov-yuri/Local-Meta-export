"""The common shape both exports are turned into."""

import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field


@dataclass
class Media:
    uri: str
    t: int = 0
    taken: str = ""        # camera clock, "YYYY:MM:DD HH:MM:SS"
    taken_ts: int = 0      # capture time as a timestamp, when the export has one
    gps: tuple = ()
    caption: str = ""
    album: str = ""
    camera: tuple = ()


@dataclass
class Post:
    t: int
    text: str = ""
    media: list = field(default_factory=list)
    title: str = ""
    place: str = ""
    gps: tuple = ()
    links: list = field(default_factory=list)
    people: list = field(default_factory=list)
    events: list = field(default_factory=list)
    likes: int = None
    group: bool = False


@dataclass
class Story:
    t: int
    uri: str
    text: str = ""
    exact: bool = True


@dataclass
class Thread:
    key: str
    title: str
    people: list
    messages: list
    kind: str = "people"   # people, groups, requests, notices


@dataclass
class Archive:
    kind: str
    owner: str = ""
    avatar: str = ""
    cover: str = ""
    posts: list = field(default_factory=list)
    stories: list = field(default_factory=list)
    highlights: list = field(default_factory=list)   # (name, [uri])
    media: dict = field(default_factory=dict)        # uri -> Media, posts and albums only
    comments: list = field(default_factory=list)     # dicts: t, title, text, media, links
    notes: list = field(default_factory=list)
    threads: list = field(default_factory=list)
    connections: list = field(default_factory=list)  # (name, t)
    following: list = field(default_factory=list)    # (name, t)
    profile_urls: dict = field(default_factory=dict) # name -> address, only when the export has it
    derived_urls: set = field(default_factory=set)   # names whose address was worked out from other records
    real_names: dict = field(default_factory=dict)   # user name -> real name


def media_from(item, fallback_t=0):
    """Read one Meta media object."""
    m = Media(item["uri"], item.get("creation_timestamp") or fallback_t, caption=item.get("description") or "")
    for block in (item.get("media_metadata") or {}).values():
        if not isinstance(block, dict):
            continue
        for x in block.get("exif_data") or []:
            if x.get("latitude") and x.get("longitude"):
                m.gps = (float(x["latitude"]), float(x["longitude"]))
            if re.match(r"(19|20)\d\d:[01]\d:[0-3]\d [0-2]\d:\d\d:\d\d$", x.get("date_time_original") or ""):
                m.taken = x["date_time_original"]
            if x.get("taken_timestamp"):
                m.taken_ts = int(x["taken_timestamp"])
            if x.get("camera_model"):
                m.camera = (x.get("camera_make", "").strip(), x["camera_model"].strip())
    return m


def media_objects(value, found=None):
    """Collect every media object below a value."""
    found = [] if found is None else found
    if isinstance(value, dict):
        if isinstance(value.get("uri"), str) and value["uri"] and ("creation_timestamp" in value or "media_metadata" in value):
            found.append(value)
        for v in value.values():
            media_objects(v, found)
    elif isinstance(value, list):
        for v in value:
            media_objects(v, found)
    return found


def label_groups(value, found=None):
    """Each {"label": ..., "value": ...} group as a list of its texts. Labels are skipped, they are translated."""
    found = [] if found is None else found
    if isinstance(value, dict):
        for k in ("label_values", "dict"):
            if isinstance(value.get(k), list):
                texts = [x["value"] for x in value[k] if isinstance(x, dict) and isinstance(x.get("value"), str) and x["value"]]
                if texts:
                    found.append(texts)
        for v in value.values():
            label_groups(v, found)
    elif isinstance(value, list):
        for v in value:
            label_groups(v, found)
    return found


def rows_of(data, prefix):
    """The list inside {"prefix_v2": [...]}, or the list itself."""
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        for k, v in data.items():
            if k.startswith(prefix) and isinstance(v, list):
                return v
    return []


THREAD_FILE = re.compile(
    r"(?:^|/)messages/(?P<box>inbox|archived_threads|filtered_threads|message_requests|e2ee_cutover\w*)/(?P<thread>[^/]+?)(?:/message_\d+(?:~\d+)?)?\.json$"
)


def load_threads(source):
    """Join message files into threads and mark message requests. See sort_out for the rest."""
    groups, boxes = defaultdict(list), {}
    for name in source.json_names:
        m = THREAD_FILE.search(name)
        if not m:
            continue
        try:
            data = source.load(name)
        except ValueError:
            continue
        if isinstance(data, dict) and isinstance(data.get("messages"), list) and "participants" in data:
            key = f"{m['box']}/{m['thread']}"
            groups[key].append(data)
            boxes[key] = m["box"]
    names = Counter(n for g in groups.values() for n in {p.get("name", "") for p in g[0]["participants"]})
    owner = names.most_common(1)[0][0] if names and names.most_common(1)[0][1] > 1 else ""

    threads, templates = [], Counter()
    for key, parts in groups.items():
        messages = sorted((m for p in parts for m in p["messages"]), key=lambda m: m.get("timestamp_ms", 0))
        if not messages:
            continue
        people = [p.get("name", "") for p in parts[0]["participants"]]
        title = parts[0].get("title") or ", ".join(n for n in people if n != owner) or "No name"
        t = Thread(key, title, people, messages, "groups" if len(people) > 2 else "people")
        t.shape = _notice_shape(t, owner)
        templates[t.shape] += 1
        t.own = sum(m.get("sender_name") == owner for m in messages)
        # Leaving a spam group leaves one message of your own behind, so one or two do not count as an answer.
        if boxes[key] in ("filtered_threads", "message_requests") and t.own <= 2 and t.own < len(messages) * 0.2:
            t.kind = "requests"
        threads.append(t)
    for t in threads:
        if t.kind == "people" and t.shape and (t.shape == "empty" or templates[t.shape] >= 5):
            t.kind = "notices"
    return owner, threads


def sort_out(a):
    """Set aside strangers you never answered, when they sent a link or wrote only once or twice.

    Friends, followed people and strangers who kept writing without links stay in the main list.
    """
    known = {n for n, _ in a.connections + a.following} | set(a.real_names.values())
    for t in a.threads:
        if t.kind not in ("people", "groups") or t.own or any(p in known for p in t.people if p != a.owner):
            continue
        link = any("://" in (m.get("content") or "") or (m.get("share") or {}).get("link", "").startswith("http") and "instagram.com" not in m["share"]["link"]
                   for m in t.messages)
        if link or len(t.messages) < 3 or t.kind == "groups":
            t.kind = "requests"


def _notice_shape(thread, owner):
    """A single text that repeats across chats once names are removed is an automatic notice."""
    if len(thread.messages) != 1:
        return ""
    m = thread.messages[0]
    if m.get("sender_name") == owner or any(m.get(k) for k in ("photos", "videos", "files", "audio_files", "gifs", "sticker", "share")):
        return ""
    text = m.get("content") or ""
    if not text:
        return "empty"
    if len(text) < 12:
        return ""
    plain = text
    for name in thread.people:
        for part in sorted(name.split(), key=len, reverse=True):
            text = text.replace(part, "*")
    return re.sub(r"(\* ?)+", "* ", text).strip() if text != plain or len(text) >= 25 else ""
