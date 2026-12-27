"""Create fictional Facebook and Instagram exports for tests and screenshots.

Every person, message and picture here is invented and drawn by this script.
Usage: python demo/make_demo.py [folder]
"""

import io
import json
import math
import random
import shutil
import subprocess
import sys
import tempfile
import zipfile
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image, ImageDraw

OWNER = "Robin Vale"
FRIENDS = ["Mira Stone", "Jonas Reed", "Tilda Fern", "Oskar Lund", "Nia Brook", "Pavel Moor", "Zoë Hart", "Émile Côte"]
PLACES = ["Heron Lake", "Pine Ridge", "Old Harbour", "Cloud Pass", "Amber Dunes", "Fox Valley"]
# Invented places, put on open land around the world
SPOTS = dict(zip(PLACES, [(61.2, 15.1), (46.4, 9.7), (40.9, -7.6), (28.6, 84.2), (25.1, 1.8), (45.2, -111.5)]))
SKIES = [((250, 196, 140), (236, 120, 110)), ((150, 200, 235), (225, 238, 245)), ((52, 58, 110), (240, 150, 120)),
         ((120, 190, 190), (245, 235, 200)), ((210, 190, 230), (250, 215, 200)), ((30, 50, 80), (90, 140, 170))]
HILLS = [(38, 70, 66), (74, 50, 84), (44, 62, 92), (92, 62, 48), (34, 78, 96)]
POSTS = ["First light over {p}. Worth the early alarm.", "Two flat tyres, one thermos, no regrets. {p} is still my favourite road.",
         "New bread recipe today. The crust finally works!", "Anyone up for a weekend at {p}?", "Rain all day, so the tent became a reading room.",
         "Ten years since we first camped at {p}.", "Trail closed, picnic open.", "Found my old map of {p}. Half of the paths are gone."]
STORY = ["Coffee first", "Almost there", "Windy up here!", "Who needs a gym?", "Best soup in {p}", "One more hill", "Sunday mode"]
CHAT = ["Are you coming on Saturday?", "Yes, I will bring the stove.", "Perfect. Seven at the station?", "Make it half past, I need to pick up bread.",
        "Did you see the photo from the lake?", "That light was unreal", "I still have your rain jacket", "Keep it until spring", "How was the train?",
        "Late, but the view made up for it", "Can you send me the route?", "Here it is: https://example.org/route", "Thanks!", "See you there"]


# Phone numbers from the ranges reserved for fiction
DETAILS = {0: "My new number is +44 7700 900123, call me any time", 1: "Write to jonas.reed@example.org please",
           2: "Here: 020 7946 0958 or tilda@example.com", 4: "This is me: https://www.instagram.com/nia.brook.example/"}


def stamp(y, m, d, h=12, mi=0):
    return int(datetime(y, m, d, h, mi, tzinfo=timezone.utc).timestamp())


def picture(seed, size=(1280, 960)):
    r, (w, h) = random.Random(seed), size
    top, low = r.choice(SKIES)
    im = Image.new("RGB", size)
    d = ImageDraw.Draw(im)
    for y in range(h):
        k = min(1, y / (h * 0.7))
        d.line([(0, y), (w, y)], fill=tuple(int(a + (b - a) * k) for a, b in zip(top, low)))
    x, y, s = r.uniform(0.15, 0.85) * w, r.uniform(0.18, 0.42) * h, r.uniform(0.04, 0.09) * w
    d.ellipse([x - s, y - s, x + s, y + s], fill=(255, 244, 214))
    dark, layers = r.choice(HILLS), r.randint(3, 5)
    for n in range(layers):
        k, base = (n + 1) / layers, h * (0.48 + 0.42 * n / layers)
        waves = [(r.uniform(0.6, 5) * (1 + n * 0.3), r.uniform(0, 6.3), r.uniform(0.02, 0.07) * h) for _ in range(4)]
        line = [(px, base + sum(a * math.sin(f * px / w * 6.28 + o) for f, o, a in waves)) for px in range(0, w + 8, 8)]
        d.polygon([*line, (w, h), (0, h)], fill=tuple(int(l + (c - l) * (0.35 + 0.65 * k)) for l, c in zip(low, dark)))
    for _ in range(r.randint(0, 26)):
        tx, ty, ts = r.uniform(0, w), r.uniform(0.86, 0.99) * h, r.uniform(0.05, 0.13) * h
        d.polygon([(tx, ty - ts), (tx - ts * 0.3, ty), (tx + ts * 0.3, ty)], fill=tuple(int(c * 0.62) for c in dark))
    return im


def jpeg(im):
    b = io.BytesIO()
    im.save(b, "JPEG", quality=84)
    return b.getvalue()


def story_picture(seed, text=""):
    im = picture(seed, (900, 1600))
    if text:
        from PIL import ImageFont
        d, font = ImageDraw.Draw(im), ImageFont.load_default(76)
        w = d.textlength(text, font=font)
        d.rounded_rectangle([450 - w / 2 - 30, 240, 450 + w / 2 + 30, 350], 20, fill="white")
        d.text((450, 295), text, font=font, fill=(25, 20, 30), anchor="mm")
    return im


def video(seed):
    """A two second clip, or None when ffmpeg is missing."""
    if not shutil.which("ffmpeg"):
        return None
    with tempfile.TemporaryDirectory() as t:
        picture(seed, (960, 720)).save(f"{t}/a.png")
        subprocess.run(["ffmpeg", "-loglevel", "error", "-loop", "1", "-i", f"{t}/a.png", "-t", "2", "-r", "12", "-pix_fmt", "yuv420p", f"{t}/a.mp4"], check=True)
        return Path(f"{t}/a.mp4").read_bytes()


def garble(value):
    """Write text the way Meta does: UTF-8 bytes read as Latin-1."""
    if isinstance(value, str):
        return value.encode("utf-8").decode("latin-1")
    if isinstance(value, list):
        return [garble(v) for v in value]
    if isinstance(value, dict):
        return {garble(k): garble(v) for k, v in value.items()}
    return value


class Out:
    def __init__(self, path):
        self.z = zipfile.ZipFile(path, "w")

    def json(self, name, value):
        self.z.writestr(name, json.dumps(garble(value)))

    def file(self, name, data):
        self.z.writestr(name, data)


def chats(out, root, shift=0):
    r = random.Random(3 + shift)
    for n, friend in enumerate(FRIENDS):
        messages = []
        for y in range(2016, 2026):
            for _ in range(r.randint(1, 5) if n < 5 else r.randint(0, 1)):
                t = stamp(y, r.randint(1, 12), r.randint(1, 28), r.choice([8, 9, 12, 13, 17, 18, 19, 20, 20, 21]), r.randint(0, 40))
                start = r.randrange(0, len(CHAT) - 5)
                for k in range(r.randint(3, 6)):
                    t += r.randint(20, 400)
                    m = {"sender_name": friend if k % 2 == 0 else OWNER, "timestamp_ms": t * 1000, "content": CHAT[start + k]}
                    if r.random() < 0.12:
                        m["reactions"] = [{"reaction": "❤", "actor": friend}]
                    if r.random() < 0.08:
                        uri = f"{root}/messages/inbox/chat{n}_{100 + n}/photos/{t}.jpg"
                        out.file(uri, jpeg(picture(t, (900, 675))))
                        m["photos"] = [{"uri": uri, "creation_timestamp": t}]
                    messages.append(m)
        if n in DETAILS:
            messages.append({"sender_name": friend, "timestamp_ms": stamp(2025, 12, 27, 10 + n) * 1000, "content": DETAILS[n]})
        messages.sort(key=lambda m: -m["timestamp_ms"])
        out.json(f"{root}/messages/inbox/chat{n}_{100 + n}/message_1.json",
                 {"participants": [{"name": friend}, {"name": OWNER}], "messages": messages, "title": friend})
    out.json(f"{root}/messages/inbox/lakecrew_300/message_1.json", {
        "participants": [{"name": x} for x in (*FRIENDS[:3], OWNER)], "title": "Lake crew",
        "messages": [{"sender_name": x, "timestamp_ms": stamp(2024, 6, 1, 18, i) * 1000, "content": c}
                     for i, (x, c) in enumerate(zip([*FRIENDS[:3], OWNER] * 3, CHAT))]})
    crowd = [f"Stranger {n}" for n in range(1, 41)]
    out.json(f"{root}/messages/filtered_threads/deals_401/message_1.json", {
        "participants": [{"name": x} for x in (*crowd, OWNER)], "title": "Hot Deals 24/7",
        "messages": [{"sender_name": OWNER, "timestamp_ms": stamp(2025, 4, 9) * 1000, "content": "You left the group."}]
        + [{"sender_name": x, "timestamp_ms": stamp(2025, 4, 8, 9, n) * 1000, "content": "Call +44 7700 900999 now"} for n, x in enumerate(crowd)]})
    out.json(f"{root}/messages/inbox/unknown_402/message_1.json", {
        "participants": [{"name": "Unknown Sender"}, {"name": OWNER}], "title": "Unknown Sender",
        "messages": [{"sender_name": "Unknown Sender", "timestamp_ms": stamp(2025, 5, 3) * 1000, "content": "Look at this https://example.net/x write to win@example.net"}]})
    out.json(f"{root}/messages/message_requests/prize_400/message_1.json", {
        "participants": [{"name": "Lucky Winner Desk"}, {"name": OWNER}], "title": "Lucky Winner Desk",
        "messages": [{"sender_name": "Lucky Winner Desk", "timestamp_ms": stamp(2025, 3, 3) * 1000, "content": "You won a prize! Click here to claim it."}]})


def facebook(path):
    out, a, r = Out(path), "your_facebook_activity", random.Random(11)
    posts, album, stories = [], [], []
    for n in range(74):
        y = 2014 + n * 12 // 74
        t = stamp(y, r.randint(1, 12), r.randint(1, 28), r.randint(7, 21), r.randint(0, 59))
        place = r.choice(PLACES)
        data, media = [{"post": r.choice(POSTS).format(p=place)}], []
        for k in range(r.choice([0, 1, 1, 1, 2, 3, 5, 7])):
            uri = f"{a}/posts/media/album/{n}_{k}.jpg"
            out.file(uri, jpeg(picture(f"fb{n}-{k}")))
            item = {"uri": uri, "creation_timestamp": t, "media_metadata": {"photo_metadata": {"exif_data": [{"upload_ip": "192.0.2.1", "taken_timestamp": t - 3600}]}}}
            media.append({"media": item})
            album.append(item)
        att = [{"data": media}] if media else []
        if r.random() < 0.5:
            lat, lon = SPOTS[place]
            att.append({"data": [{"place": {"name": place, "coordinate": {"latitude": lat + r.uniform(-1, 1), "longitude": lon + r.uniform(-1, 1)}}}]})
        if r.random() < 0.12:
            att.append({"data": [{"external_context": {"name": "Trail guide", "url": "https://example.org/trails"}}]})
        posts.append({"timestamp": t, "attachments": att, "data": data, "title": f"{OWNER} shared a memory.", "tags": [{"name": r.choice(FRIENDS)}] if r.random() < 0.2 else []})
    clip = video("clip")
    if clip:
        out.file(f"{a}/posts/media/videos/1.mp4", clip)
        out.json(f"{a}/posts/your_videos.json", {"videos_v2": [{"uri": f"{a}/posts/media/videos/1.mp4", "creation_timestamp": stamp(2023, 7, 9), "description": "Wind on the ridge"}]})
    for name, seed, i in (("Profile pictures", "me", 1), ("Cover photos", "cover-3", 2)):
        uri = f"{a}/posts/media/{i}.jpg"
        # The wrong extension is on purpose: real exports do this too.
        uri = uri.replace(".jpg", ".avif") if i == 2 else uri
        out.file(uri, jpeg(picture(seed, (1600, 900) if i == 2 else (800, 800))))
        out.json(f"{a}/posts/album/{i}.json", {"name": name, "photos": [{"uri": uri, "creation_timestamp": stamp(2025, 5, i)}]})
    out.json(f"{a}/posts/album/0.json", {"name": "Mobile uploads", "photos": album})
    for n in range(46):
        t = stamp(2018 + (n // 6), 3 + n // 6 % 9, 2 + n * 3 % 24, 9 + n % 11)
        text = r.choice(STORY).format(p=r.choice(PLACES)) if n % 2 else ""
        uri = f"{a}/posts/media/stories/{n}.jpg"
        out.file(uri, jpeg(story_picture(f"story{n}", text)))
        stories.append({"timestamp": t, "attachments": [{"data": [{"media": {"uri": uri, "creation_timestamp": t}}]}], "title": "Added to the archive."})
    out.json(f"{a}/stories/archived_stories.json", {"archived_stories_v2": stories})
    out.json(f"{a}/stories/highlights_cover_photos.json", [
        {"timestamp": 1, "label_values": [{"label": "Name", "value": name}, {"dict": [
            {"dict": [{"label": "Photo", "media": [{"uri": f"{a}/posts/media/stories/{k}.jpg", "creation_timestamp": 1}]}, {"label": "Text", "value": f"{name}, stop {k % 6 + 1}"}]}
            for k in range(i * 6, i * 6 + 6)]}]} for i, name in enumerate(["Heron Lake", "Winter", "Kitchen", "On the road"])])
    out.json(f"{a}/posts/your_posts__check_ins__photos_and_videos_1.json", posts)
    out.json(f"{a}/comments_and_reactions/comments.json", {"comments_v2": [
        {"timestamp": stamp(2015 + n % 11, 1 + n % 12, 3 + n % 20), "data": [{"comment": {"comment": r.choice(["Lovely!", "Count me in", "That view 😍", "Where is this?"])}}],
         "title": f"{OWNER} commented on {r.choice(FRIENDS)}'s photo."} for n in range(40)]})
    out.json(f"{a}/comments_and_reactions/likes_and_reactions.json", [
        {"timestamp": stamp(2024, 1 + n, 5), "label_values": [{"label": "Reaction", "value": "Like"}, {"label": "URL", "value": f"https://www.facebook.com/{user}/posts/pfbid{n}"},
                                                              {"dict": [{"label": "Name", "value": name}], "title": "Owner"}]}
        for n, (user, name) in enumerate([("mira.stone.demo", FRIENDS[0]), ("mira.stone.demo", FRIENDS[0]), ("first.page", FRIENDS[5]), ("second.page", FRIENDS[5])])])
    out.json("connections/friends/your_friends.json", {"friends_v2": [{"name": f, "timestamp": stamp(2014 + i, 4, 2)} for i, f in enumerate(FRIENDS)]})
    out.json("ads_information/advertisers_you've_interacted_with.json", [{"timestamp": stamp(2025, 9, n), "label_values": [{"label": "Action", "value": "Click"}, {"label": "Title", "value": x}]}
                                                                        for n, x in enumerate(["Tents and more", "Night train tickets", "Rain jackets"], 1)])
    out.json("security_and_login_information/account_activity.json", {"account_activity_v2": [{"action": "Login", "timestamp": stamp(2025, 8, n), "ip_address": f"192.0.2.{n}", "city": "Sampletown"} for n in range(1, 9)]})
    chats(out, a)
    out.z.close()


def instagram(path):
    out, a, r = Out(path), "your_instagram_activity", random.Random(5)
    posts, stories = [], []
    for n in range(48):
        t = stamp(2017 + n * 9 // 48, r.randint(1, 12), r.randint(1, 28), r.randint(7, 21))
        items = []
        lat, lon = (10.5, -20.25) if n == 0 else [x + r.uniform(-3, 3) for x in r.choice(list(SPOTS.values()))]
        for k in range(r.choice([1, 1, 1, 3])):
            uri = f"media/posts/{n}_{k}.jpg"
            out.file(uri, jpeg(picture(f"ig{n}-{k}", (1080, 1080))))
            items.append({"uri": uri, "creation_timestamp": t, "title": r.choice(POSTS).format(p=r.choice(PLACES)) if k == 0 else "",
                          "media_metadata": {"photo_metadata": {"exif_data": [{"latitude": lat, "longitude": lon}]}}})
        posts.append({"media": items, "like_count": r.randint(8, 140), **({"title": items[0]["title"], "creation_timestamp": t} if len(items) > 1 else {})})
    for n in range(60):
        t = stamp(2020 + n // 10, 4 + n // 10, 2 + n * 3 % 24, 9 + n % 11)
        out.file(f"media/stories/{n}.jpg", jpeg(story_picture(f"igs{n}")))
        stories.append({"uri": f"media/stories/{n}.jpg", "creation_timestamp": t, "title": r.choice(STORY).format(p=r.choice(PLACES)) if n % 2 else ""})
    out.file("media/profile/me.jpg", jpeg(picture("me", (800, 800))))
    out.json(f"{a}/media/posts_1.json", posts)
    out.json(f"{a}/media/stories.json", {"ig_stories": stories})
    out.json(f"{a}/media/profile_photos.json", {"ig_profile_picture": [{"uri": "media/profile/me.jpg", "creation_timestamp": stamp(2024, 1, 1)}]})
    out.json(f"{a}/comments/post_comments_1.json", [{"string_map_data": {"Comment": {"value": "Great light"}, "Media Owner": {"value": "mira.stone"}, "Time": {"timestamp": stamp(2023, 1 + n, 5)}}} for n in range(10)])
    out.json("connections/followers_and_following/followers_1.json", [{"title": "", "string_list_data": [{"href": f"https://www.instagram.com/friend_{n}", "value": f"friend_{n}", "timestamp": stamp(2017 + n % 9, 5, 5)}]} for n in range(60)])
    out.json(f"{a}/likes/liked_posts.json", [{"timestamp": stamp(2025, 2, 2), "label_values": [{"title": "Owner", "dict": [
        {"label": "URL", "value": "https://www.instagram.com/friend_3"}, {"label": "Name", "value": "Ada Birch"}, {"label": "Username", "value": "friend_3"}]}]}])
    out.json("logged_information/link_history/link_history.json", [{"timestamp": stamp(2025, 9, 3), "label_values": [{"label": "Website link", "value": "https://example.org/tents"}]}])
    chats(out, a, 9)
    out.z.close()


def split(path, parts):
    """Spread one export over several ZIP files, the way Meta delivers large ones."""
    with zipfile.ZipFile(path) as z:
        files = [(i.filename, z.read(i)) for i in z.infolist()]
    path.unlink()
    media = [f for f in files if not f[0].endswith(".json")]
    for n, code in enumerate(parts):
        with zipfile.ZipFile(path.with_name(f"{path.stem}-{code}.zip"), "w") as z:
            for name, data in media[n::len(parts)] + ([f for f in files if f[0].endswith(".json")] if n == 0 else []):
                z.writestr(name, data)


def make(folder):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    facebook(folder / "facebook-robinvale-01.10.2025.zip")
    split(folder / "facebook-robinvale-01.10.2025.zip", ["Ab12Cd34", "Ef56Gh78", "Jk90Lm12"])
    instagram(folder / "instagram-robin.vale-2025-10-01-Np34Qr56.zip")
    return folder


if __name__ == "__main__":
    print("Demo exports are in", make(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).parent / "out"))
