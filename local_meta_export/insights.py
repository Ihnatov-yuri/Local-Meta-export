"""Statistics computed on this computer. No text leaves it and no AI is involved."""

import statistics
from collections import Counter, defaultdict

DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


def compute(a, dt):
    charts, facts = [], []

    def yearly(title, text, times):
        c = Counter(dt(t).year for t in times if t)
        if len(c) >= 2:
            years = list(range(min(c), max(c) + 1))
            charts.append({"t": title, "s": text, "x": years, "v": [c[y] for y in years]})

    yearly("Posts per year", "Everything you published on your profile.", [p.t for p in a.posts])
    yearly("Stories per year", "Archived stories in the export.", [s.t for s in a.stories])

    chats = [t for t in a.threads if t.kind in ("people", "groups")]
    every = [(m["timestamp_ms"] / 1000, m.get("sender_name") == a.owner) for t in chats for m in t.messages if m.get("timestamp_ms")]
    mine = [t for t, own in every if own]
    yearly("Messages per year", "Sent and received, without requests.", [t for t, _ in every])
    if len(mine) >= 24:
        hours = Counter(dt(t).hour for t in mine)
        charts.append({"t": "Your day", "s": "Messages you sent, by hour. The quiet hours show when you sleep.", "x": list(range(24)), "v": [hours[h] for h in range(24)]})
    shared = [p.t for p in a.posts] + [s.t for s in a.stories]
    if len(shared) >= 14:
        days = Counter(dt(t).weekday() for t in shared if t)
        charts.append({"t": "Your week", "s": "Posts and stories by weekday.", "x": DAYS, "v": [days[d] for d in range(7)]})
    active = defaultdict(set)
    for t in chats:
        if len(t.people) == 2:
            for m in t.messages:
                active[dt(m["timestamp_ms"] / 1000).year].add(t.key)
    if len(active) >= 2:
        years = list(range(min(active), max(active) + 1))
        charts.append({"t": "Active circle", "s": "One-to-one chats with at least one message in the year.", "x": years, "v": [len(active.get(y, ())) for y in years]})
    yearly("New friends per year" if a.kind == "facebook" else "Followers by year they joined", "Connections that still exist today.", [t for _, t in a.connections])
    likes = defaultdict(list)
    for p in a.posts:
        if p.likes is not None:
            likes[dt(p.t).year].append(p.likes)
    if len(likes) >= 2:
        years = sorted(likes)
        charts.append({"t": "Median likes per post", "s": "Half of the posts got more, half got fewer.", "x": years, "v": [statistics.median(likes[y]) for y in years]})

    if every:
        facts.append(["Who writes more", f"{100 * len(mine) / len(every):.0f} percent of the messages in your chats are yours."])
    gaps = [b["timestamp_ms"] - x["timestamp_ms"] for t in chats if len(t.people) == 2 for x, b in zip(t.messages, t.messages[1:])
            if x.get("sender_name") != a.owner == b.get("sender_name") and b["timestamp_ms"] - x["timestamp_ms"] < 86_400_000]
    if len(gaps) >= 10:
        facts.append(["Reply speed", f"Half of your replies arrive within {statistics.median(gaps) / 60000:.1f} minutes. Pauses over a day are not counted."])
    if mine:
        night = sum(dt(t).hour < 5 for t in mine)
        facts.append(["Night messages", f"{100 * night / len(mine):.1f} percent of your messages were sent between 00:00 and 04:59."])
    months = Counter(dt(t).strftime("%B %Y") for t in shared if t)
    if months:
        name, n = months.most_common(1)[0]
        facts.append(["Busiest month", f"{name}, with {n:,} posts and stories."])
    ordered = sorted(t for t in shared if t)
    if len(ordered) > 2:
        gap, start = max((b - x, x) for x, b in zip(ordered, ordered[1:]))
        facts.append(["Longest silence", f"{gap / 86400:.0f} days without a post or story, from {dt(start):%d %B %Y}."])
    places = Counter(p.place for p in a.posts if p.place)
    if places:
        facts.append(["Places you tagged", f"{len(places):,} different places. Most used: " + "; ".join(k for k, _ in places.most_common(3)) + "."])
    located = sum(bool(m.gps) for m in a.media.values()) + sum(bool(m.gps) for m in getattr(a, "story_media", {}).values())
    if located:
        facts.append(["Exact locations", f"{located:,} photos and videos carry GPS coordinates."])
    top = max((p for p in a.posts if p.likes), key=lambda p: p.likes, default=None)
    if top:
        facts.append(["Most liked post", f"{top.likes:,} likes on {dt(top.t):%d %B %Y}."])
    return {"charts": charts, "facts": facts}
