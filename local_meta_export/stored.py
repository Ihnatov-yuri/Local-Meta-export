"""Turn the remaining JSON files into plain tables: ads, logins, devices, searches and settings."""

import re

FOLDERS = re.compile(r"^(ads_information|apps_and_websites\w*|connections|logged_information|personal_information|preferences|security_and_login_information|your_topics)/")
MAX_ROWS = 5000


def tables(source, dt):
    out = []
    for name in sorted(source.json_names):
        if not FOLDERS.search(name):
            continue
        try:
            data = source.load(name)
        except ValueError:
            continue
        rows = []
        for item in _items(data):
            when, cells = [], []
            _flatten(item, "", cells, when, dt)
            text = "\n".join(dict.fromkeys(cells))
            if text:
                rows.append([when[0] if when else "", text[:3000]])
        if rows:
            title = re.sub(r"~\d+$", "", name.rsplit("/", 1)[-1][:-5]).replace("_", " ").strip().capitalize()
            out.append([name.split("/")[0].replace("_", " ").capitalize(), title, len(rows), rows[:MAX_ROWS]])
    return out


def _items(data):
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        if len(data) == 1:
            value = next(iter(data.values()))
            if isinstance(value, list):
                return value
        return [data]
    return []


def _date(value, dt):
    if isinstance(value, (int, float)) and 946684800 < value < 4102444800:
        return dt(value).strftime("%Y-%m-%d %H:%M")
    return ""


def _flatten(value, label, cells, when, dt):
    if isinstance(value, dict):
        own = value.get("label") or value.get("title") or value.get("name")
        own = own if isinstance(own, str) else ""
        plain = value.get("value")
        if own and plain not in (None, "") and not isinstance(plain, (dict, list)):
            cells.append(f"{own}: {plain}")
        elif own and _date(value.get("timestamp_value"), dt):
            cells.append(f"{own}: {_date(value['timestamp_value'], dt)}")
        elif own and "label" not in value:
            cells.append(own)
        for k, v in value.items():
            if k in ("label", "title", "name", "media", "href", "ent_name") or (own and k in ("value", "timestamp_value")):
                continue
            if isinstance(v, (dict, list)):
                _flatten(v, k if not k.endswith("_data") and k not in ("dict", "vec") else label, cells, when, dt)
            elif "timestamp" in k or k == "time":
                if _date(v, dt):
                    when.append(_date(v, dt)) if not when else cells.append(f"{(label or k).replace('_', ' ')}: {_date(v, dt)}")
            elif v not in (None, "", False):
                shown = label if k == "value" and label else k
                cells.append(f"{shown.replace('_', ' ')}: {v}")
    elif isinstance(value, list):
        for v in value:
            if isinstance(v, (dict, list)):
                _flatten(v, label, cells, when, dt)
            elif v not in (None, ""):
                cells.append(f"{label.replace('_', ' ')}: {v}" if label else str(v))
