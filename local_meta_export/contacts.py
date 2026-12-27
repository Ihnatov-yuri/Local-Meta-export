"""Collect the people in an export with the profile links, phone numbers and emails found for them."""

import re
from collections import Counter

URL = re.compile(r"https?://\S+")
EMAIL = re.compile(r"(?<![\w.+-])[\w.+-]+@[\w-]+(?:\.[\w-]+)*\.[a-z]{2,}(?![\w-])", re.I)
PROFILE = re.compile(r"https?://(?:www\.|m\.)?(?:facebook\.com|fb\.com|instagram\.com|linkedin\.com/in|t\.me|wa\.me)/[\w.%+-]+/?(?=[\s?#),]|$)", re.I)
NOT_PROFILES = re.compile(r"\.com/(?:n|o\.php|p|reel|reels|stories|events?|groups|photo|photo\.php|watch|share|sharer|sharer\.php|permalink\.php|story\.php|posts|hashtag|marketplace|messages|login\w*|l\.php|explore|tv|media|notes|pages|video\.php|videos|profile\.php|plugins|dialog)/?$", re.I)
# A run of digits, not glued to letters or to further groups of digits (bank accounts, cards, tracking codes).
PHONE = re.compile(r"(?<![\w/=.,\-+])(?<!\d[ \t])(?:\+|00)?\(?\d[\d \t().\-]{6,18}\d(?![\w/=])(?![ \t.\-]{1,2}\d)")
DATE = re.compile(r"\b\d{1,2}[./-]\d{1,2}[./-](?:19|20)?\d\d\b|\b(?:19|20)\d\d[./-]\d{1,2}[./-]\d{1,2}\b")
MAX_FOUND = 20


def phones(text):
    """Phone numbers in a text.

    Only numbers that start with +, 0 or an area code in brackets count. Other long numbers in
    chats are mostly tax numbers, booking codes and money transfer codes.
    """
    out = []
    for raw in PHONE.findall(URL.sub(" ", text)):
        raw = raw.strip()
        digits = re.sub(r"\D", "", raw)
        international = raw.startswith("+") or (raw.startswith("00") and len(digits) > 10)
        bracket = re.match(r"\(\d{3}\)[ \t.-]?\d{3}[ \t.-]?\d{4}$", raw)
        if raw.count("(") != raw.count(")"):
            raw = raw.replace("(", "").replace(")", "")
        if DATE.search(raw) or re.search(r"\d\.\d{4,}", raw) or len(set(digits)) < 3:
            continue
        if international:
            good = 9 <= len(digits) <= 15
        elif raw.lstrip("(").startswith("0"):
            good = 9 <= len(digits) <= 11
        else:
            good = bool(bracket)
        if good:
            out.append(re.sub(r"[ \t]+", " ", raw))
    return out


def _add(found, value, key, t, own):
    """Keep one entry per value, with the first date. key makes different spellings equal."""
    old = found.get(key)
    if old:
        if value.startswith("+") and not old[0].startswith("+"):
            old[0] = value
        old[2] = old[2] and own
    elif len(found) < MAX_FOUND:
        found[key] = [value, t, own]


def collect(a):
    """One record per name. Every phone, email and link is [value, time, written by the owner]."""
    people = {}

    def person(name):
        return people.setdefault(name, {"name": name, "since": 0, "real": "", "relation": [], "url": "", "derived": False, "count": 0, "last": 0, "months": 0,
                                        "thread": None, "phones": {}, "emails": {}, "links": {}})

    relation = "Friend" if a.kind == "facebook" else "Follower"
    for name, t in a.connections:
        if name:
            p = person(name)
            p["since"] = p["since"] or t
            p["relation"] = [relation]
    for name, t in a.following:
        if name:
            p = person(name)
            p["since"] = p["since"] or t
            p["relation"].append("You follow")
    for name, url in a.profile_urls.items():
        if name in people and re.match(r"https?://", url):
            people[name]["url"] = url.replace("instagram.com/_u/", "instagram.com/")
            people[name]["derived"] = name in a.derived_urls
    for user, real in a.real_names.items():
        if user in people:
            people[user]["real"] = real

    # Closed accounts all share one name, such as "Facebook user".
    seen = Counter(n for t in a.threads if t.kind == "people" for n in t.people if n != a.owner)
    nobody = {n for n, c in seen.items() if c >= 5} | {""}

    for index, thread in enumerate(a.threads):
        if thread.kind not in ("people", "groups"):
            continue
        others = [n for n in thread.people if n not in nobody and n != a.owner]
        single = others[0] if thread.kind == "people" and len(others) == 1 else None
        if single:
            p = person(single)
            last = thread.messages[-1].get("timestamp_ms", 0) // 1000
            if p["thread"] is None or last > p["last"]:
                p["thread"], p["last"] = index, last
            p["count"] += len(thread.messages)
            wrote = {True: set(), False: set()}
            for m in thread.messages:
                if m.get("sender_name") in (single, a.owner) and (m.get("content") or m.get("photos") or m.get("audio_files")):
                    wrote[m["sender_name"] == a.owner].add(m.get("timestamp_ms", 0) // 2_629_800_000)
            p["months"] += len(wrote[True] & wrote[False])
        for m in thread.messages:
            sender, t = m.get("sender_name") or "", m.get("timestamp_ms", 0) // 1000
            own = sender == a.owner
            who = single if own else sender
            share = (m.get("share") or {}).get("link") or ""
            text = m.get("content") or ""
            if not who or who in nobody or not (text or share):
                continue
            numbers = phones(text) if sum(c.isdigit() for c in text) >= 9 else []
            emails = [e for e in EMAIL.findall(text) if not e.lower().endswith("facebookmail.com") and "@async.facebook" not in e.lower()] if "@" in text else []
            links = [u for u in PROFILE.findall(f"{text} {share}") if not NOT_PROFILES.search(u)] if "://" in text or share else []
            if numbers or emails or links:
                p = person(who)
                for v in numbers:
                    _add(p["phones"], v, re.sub(r"\D", "", v)[-9:], t, own)
                for v in emails:
                    _add(p["emails"], v, v.lower(), t, own)
                for v in links:
                    _add(p["links"], v, v.lower().rstrip("/"), t, own)
    out = []
    for p in people.values():
        for k in ("phones", "emails", "links"):
            p[k] = list(p[k].values())
        out.append(p)
    return sorted(out, key=lambda p: p["name"].casefold())


def keep_in_touch(people):
    """People you really talked with, strongest first. Months in which both wrote say more than message counts."""
    return sorted((p for p in people if p["months"] >= 2), key=lambda p: (-p["months"], -p["count"]))


def reachable(p):
    """Did this person write a phone number or email? One you wrote yourself may be your own."""
    return any(not x[2] for x in p["phones"] + p["emails"])


def vcard(people, date):
    """Address book entries for people who shared a phone number or email themselves."""
    def safe(text):
        return re.sub(r"[\r\n]+", " ", text).replace("\\", "\\\\").replace(",", "\\,").replace(";", "\\;")

    cards = []
    for p in people:
        numbers = [x for x in p["phones"] if not x[2]]
        emails = [x for x in p["emails"] if not x[2]]
        if not numbers and not emails:
            continue
        first = min(x[1] for x in numbers + emails)
        lines = ["BEGIN:VCARD", "VERSION:3.0", f"FN:{safe(p['real'] or p['name'])}", f"N:;{safe(p['real'] or p['name'])};;;"]
        lines += [f"TEL:{re.sub(r'[^0-9+]', '', x[0])}" for x in numbers] + [f"EMAIL:{safe(x[0])}" for x in emails]
        lines += [f"URL:{p['url']}"] if p["url"] else []
        lines += [f"NOTE:Written by this person in a chat\\, first on {date(first)}. It may belong to someone else.", "END:VCARD"]
        cards.append("\r\n".join(lines))
    return "\r\n".join(cards) + "\r\n" if cards else ""
