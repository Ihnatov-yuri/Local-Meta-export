"""Read one or more export ZIPs (or unpacked folders) as a single file tree."""

import json
import os
import re
import zipfile
from pathlib import Path


class ExportError(Exception):
    """A problem the person can fix. The message is shown as is."""


def fix_text(value):
    """Repair Meta's double encoded text, recursively."""
    if isinstance(value, str):
        try:
            return value.encode("latin-1").decode("utf-8")
        except (UnicodeEncodeError, UnicodeDecodeError):
            return value
    if isinstance(value, list):
        return [fix_text(v) for v in value]
    if isinstance(value, dict):
        return {fix_text(k): fix_text(v) for k, v in value.items()}
    return value


class Entry:
    def __init__(self, name, size, opener, crc=None):
        self.name, self.size, self.open, self.crc = name, size, opener, crc


class Source:
    def __init__(self, paths):
        self.entries = {}
        self._zips = []
        for path in map(Path, paths):
            if path.is_dir():
                self._add_folder(path)
            elif zipfile.is_zipfile(path):
                self._add_zip(path)
            else:
                raise ExportError(f"Not a ZIP file or folder: {path}")
        if not self.entries:
            raise ExportError("The export is empty.")
        self.kind = self._detect()

    def close(self):
        for z in self._zips:
            z.close()

    def _add(self, entry):
        """Keep both copies when two parts hold different files of one name."""
        name = entry.name.replace("\\", "/").lstrip("/")
        if any(part in ("..", "") for part in name.split("/")) or name.endswith(".DS_Store"):
            return
        root, ext = os.path.splitext(name)
        n = 2
        while name in self.entries:
            old = self.entries[name]
            if old.size == entry.size and old.crc == entry.crc:
                return
            name = f"{root}~{n}{ext}"
            n += 1
        entry.name = name
        self.entries[name] = entry

    def _add_zip(self, path):
        z = zipfile.ZipFile(path)
        self._zips.append(z)
        for info in z.infolist():
            if not info.is_dir():
                self._add(Entry(info.filename, info.file_size, lambda z=z, i=info: z.open(i), info.CRC))

    def _add_folder(self, path):
        for file in sorted(path.rglob("*")):
            if file.is_file() and not file.is_symlink():
                rel = file.relative_to(path).as_posix()
                self._add(Entry(rel, file.stat().st_size, lambda f=file: open(f, "rb")))

    def _detect(self):
        names = self.entries
        if not any(n.endswith(".json") for n in names):
            if any(n.endswith(".html") for n in names):
                raise ExportError(
                    "This export is in HTML format. Request it again from Meta and choose the JSON format."
                )
            raise ExportError("No data files found. The chosen ZIP may be only one part of an export. Choose all parts together.")
        text = "\n".join(names)
        if "your_instagram_activity/" in text and "your_facebook_activity/" in text:
            raise ExportError("These files come from both Facebook and Instagram. Build one archive at a time.")
        if "your_instagram_activity/" in text or "followers_and_following/" in text or "ig_stories" in text:
            return "instagram"
        if re.search(r"your_facebook_activity/|your_posts|/friends/|messages/inbox/", text):
            return "facebook"
        raise ExportError("This does not look like a Facebook or Instagram export.")

    @property
    def json_names(self):
        return [n for n in self.entries if n.endswith(".json")]

    @property
    def media_names(self):
        return [n for n in self.entries if not n.endswith(".json")]

    def load(self, name):
        with self.entries[name].open() as f:
            return fix_text(json.load(f))

    def find(self, pattern, messages=False):
        """Load each JSON file whose path matches. Message files are left out."""
        rx = re.compile(pattern)
        for name in sorted(self.json_names):
            if not messages and re.search(r"/(inbox|archived_threads|filtered_threads|message_requests|e2ee_cutover\w*)/", name):
                continue
            if rx.search(name):
                try:
                    yield name, self.load(name)
                except ValueError:
                    continue
