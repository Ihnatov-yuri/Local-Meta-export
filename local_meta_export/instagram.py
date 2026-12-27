"""Read an Instagram export."""

from .model import Archive, Post, Story, label_groups, load_threads, media_from, media_objects, rows_of, sort_out


def read(source):
    a = Archive("instagram")
    a.owner, a.threads = load_threads(source)

    for _, data in source.find(r"/stories(_\d+)?(~\d+)?\.json$"):
        for s in rows_of(data, "ig_stories"):
            if s.get("uri"):
                a.stories.append(Story(s.get("creation_timestamp") or 0, s["uri"], s.get("title") or ""))
                a.story_media = getattr(a, "story_media", {})
                a.story_media[s["uri"]] = media_from(s)
    taken = {s.uri for s in a.stories}

    def keep(item, t, caption="", album=""):
        if item["uri"] in taken or item["uri"] in a.media:
            return
        m = media_from(item, t)
        m.t, m.caption, m.album = t or m.t, caption or m.caption, album
        a.media[m.uri] = m

    def posts(rows, album=""):
        for p in rows:
            items = [m for m in p.get("media") or [] if m.get("uri")]
            if not items:
                continue
            t = p.get("creation_timestamp") or items[0].get("creation_timestamp") or 0
            text = p.get("title") or items[0].get("title") or ""
            likes = p.get("like_count")
            a.posts.append(Post(t, text, [m["uri"] for m in items], likes=likes if isinstance(likes, int) else None))
            for m in items:
                keep(m, t, text, album)

    for _, data in source.find(r"/(media|content)/posts_\d+(~\d+)?\.json$"):
        posts(rows_of(data, "ig_posts"))
    for _, data in source.find(r"/(media|content)/(reels|igtv_videos)[^/]*\.json$"):
        posts(rows_of(data, "ig_"))
    for _, data in source.find(r"/(media|content)/profile_photos[^/]*\.json$"):
        for m in rows_of(data, "ig_profile"):
            keep(m, m.get("creation_timestamp") or 0, album="Profile pictures")
            a.avatar = m["uri"]
    for _, data in source.find(r"/(media|content)/(archived_posts|other_content|recently_deleted)[^/]*\.json$"):
        for row in rows_of(data, "ig_"):
            for m in media_objects(row):
                keep(m, m.get("creation_timestamp") or row.get("timestamp") or 0, m.get("title") or "", "Not on the profile")
    # Detailed post files can list extra copies, such as carousel covers.
    for _, data in source.find(r"/(media|content)/posts\.json$"):
        for row in data if isinstance(data, list) else []:
            for m in media_objects(row):
                keep(m, row.get("timestamp") or 0, album="Carousel covers")

    for _, data in source.find(r"/comments/[^/]*comments[^/]*\.json$"):
        for c in rows_of(data, "comments_"):
            f = c.get("string_map_data") or {}
            text, when = _pick(f, "value", 0), _pick(f, "timestamp", 0)
            if text and when:
                a.comments.append({"t": when, "title": _pick(f, "value", 1), "text": text, "media": [], "links": []})
    for _, data in source.find(r"followers_and_following/followers[^/]*\.json$"):
        for f in rows_of(data, "relationships_followers"):
            for x in f.get("string_list_data") or []:
                name = x.get("value") or f.get("title") or ""
                if x.get("timestamp"):
                    a.connections.append((name, x["timestamp"]))
                    a.profile_urls[name] = x.get("href") or ""
    for _, data in source.find(r"followers_and_following/following[^/]*\.json$"):
        for f in rows_of(data, "relationships_following"):
            for x in f.get("string_list_data") or []:
                name = f.get("title") or x.get("value") or ""
                if x.get("timestamp"):
                    a.following.append((name, x["timestamp"]))
                    a.profile_urls.setdefault(name, x.get("href") or "")

    # Other records show an account as address, real name and user name.
    users = {n for n, _ in a.connections + a.following}
    for _, data in source.find(r"/(liked_posts|saved_posts|story_likes|stories_viewed|suggested_profiles_viewed|blocked_profiles|posts_viewed)[^/]*\.json$"):
        for texts in label_groups(data):
            for real, user in zip(texts, texts[1:]):
                if user in users and real != user and "://" not in real and len(real) <= 60:
                    a.real_names.setdefault(user, real)

    for _, data in source.find(r"personal_information/personal_information\.json$"):
        for u in rows_of(data, "profile_user"):
            values = [v.get("value") for v in (u.get("string_map_data") or {}).values() if v.get("value")]
            name = (u.get("string_map_data") or {}).get("Name", {}).get("value")
            a.owner = a.owner or name or (values[0] if values else "")
    sort_out(a)
    return a


def _pick(fields, key, index):
    found = [v[key] for v in fields.values() if isinstance(v, dict) and v.get(key)]
    return found[index] if len(found) > index else ""
