"""File types, capture dates, thumbnails and look-alike detection."""

import os
import shutil
import struct
import subprocess
import sys
import tempfile

from PIL import Image, ImageOps

# No console window flashes up when the Windows app starts a helper.
QUIET = {"creationflags": 0x08000000} if sys.platform == "win32" else {}

IMAGES = {".jpg", ".png", ".gif", ".webp", ".heic", ".avif"}
VIDEOS = {".mp4", ".mov"}
AUDIO = {".aac", ".mp3", ".m4a", ".ogg", ".wav"}


def true_ext(name, head):
    """Meta often labels plain JPEG files as .heic, .webp or .avif."""
    ext = os.path.splitext(name)[1].lower()
    if head[:3] == b"\xff\xd8\xff":
        return ".jpg"
    if head[:8] == b"\x89PNG\r\n\x1a\n":
        return ".png"
    if head[:3] == b"ID3" and ext in VIDEOS:
        return ".mp3"
    return ".jpg" if ext == ".jpeg" else ext


# JPEG metadata, inserted without touching the picture data

def _ifd(entries, offset):
    """Pack one TIFF directory. entries: (tag, type, count, bytes)."""
    entries = sorted(entries)
    body, extra = struct.pack(">H", len(entries)), b""
    data_at = offset + 2 + 12 * len(entries) + 4
    for tag, kind, count, raw in entries:
        if len(raw) <= 4:
            value = raw.ljust(4, b"\0")
        else:
            value = struct.pack(">I", data_at + len(extra))
            extra += raw + (b"\0" if len(raw) % 2 else b"")
        body += struct.pack(">HHI", tag, kind, count) + value
    return body + b"\0\0\0\0" + extra


def _ascii(tag, text):
    raw = text.encode("ascii", "replace") + b"\0"
    return tag, 2, len(raw), raw


def _degrees(tag, value):
    value = abs(value)
    d, rest = int(value), (value % 1) * 60
    m, s = int(rest), round((rest % 1) * 60 * 10000)
    return tag, 5, 3, struct.pack(">6I", d, 1, m, 1, s, 10000)


def exif_block(when, offset="", gps=(), camera=()):
    def build(exif_at, gps_at):
        main = [(0x8769, 4, 1, struct.pack(">I", exif_at))]
        if camera:
            main += [_ascii(0x010F, camera[0] or "Unknown"), _ascii(0x0110, camera[1])]
        if gps:
            main.append((0x8825, 4, 1, struct.pack(">I", gps_at)))
        return _ifd(main, 8)

    exif = [_ascii(0x9003, when), _ascii(0x9004, when)]
    if offset:
        exif.append(_ascii(0x9011, offset))
    first = build(0, 0)
    exif_at = 8 + len(first)
    exif_raw = _ifd(exif, exif_at)
    gps_at = exif_at + len(exif_raw)
    gps_raw = b""
    if gps:
        lat, lon = gps
        gps_raw = _ifd([_ascii(1, "N" if lat >= 0 else "S"), _degrees(2, lat),
                        _ascii(3, "E" if lon >= 0 else "W"), _degrees(4, lon)], gps_at)
    return b"MM\0*\0\0\0\x08" + build(exif_at, gps_at) + exif_raw + gps_raw


def xmp_block(caption):
    text = "".join(c for c in caption[:5000] if c >= " " or c in "\n\t")
    for a, b in (("&", "&amp;"), ("<", "&lt;"), (">", "&gt;")):
        text = text.replace(a, b)
    return (
        '<?xpacket begin="\ufeff" id="W5M0MpCehiHzreSzNTczkc9d"?><x:xmpmeta xmlns:x="adobe:ns:meta/">'
        '<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"><rdf:Description rdf:about="" '
        'xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:description><rdf:Alt><rdf:li xml:lang="x-default">'
        f"{text}</rdf:li></rdf:Alt></dc:description></rdf:Description></rdf:RDF></x:xmpmeta><?xpacket end=\"w\"?>"
    ).encode("utf-8")


def tag_jpeg(data, exif=b"", caption=""):
    """Add EXIF and caption segments. Existing metadata is left alone."""
    pos, insert_at, has_exif, has_xmp = 2, 2, False, False
    while pos + 4 <= len(data) and data[pos] == 0xFF and 0xE0 <= data[pos + 1] <= 0xEF:
        size = struct.unpack(">H", data[pos + 2:pos + 4])[0]
        segment = data[pos + 4:pos + 2 + size]
        has_exif |= segment.startswith(b"Exif\0\0")
        has_xmp |= segment.startswith(b"http://ns.adobe.com/xap/1.0/\0")
        pos += 2 + size
        if data[insert_at + 1] == 0xE0 and insert_at == 2:
            insert_at = pos
    added = b""
    if exif and not has_exif:
        added += _app1(b"Exif\0\0" + exif)
    if caption and not has_xmp:
        added += _app1(b"http://ns.adobe.com/xap/1.0/\0" + xmp_block(caption))
    return data[:insert_at] + added + data[insert_at:]


def _app1(payload):
    return b"\xff\xe1" + struct.pack(">H", len(payload) + 2) + payload if len(payload) < 65500 else b""


# MP4 dates, patched in place so the file keeps its size

def tag_mp4(path, t):
    """Set the creation time in the movie, track and media headers."""
    stamp = int(t) + 2082844800
    if not 0 < stamp < 2 ** 32:
        return
    with open(path, "r+b") as f:
        end = f.seek(0, 2)
        _walk_mp4(f, 0, end, stamp, 0)


def _walk_mp4(f, pos, end, stamp, depth):
    while pos + 8 <= end and depth < 6:
        f.seek(pos)
        size, kind = struct.unpack(">I4s", f.read(8))
        head = 8
        if size == 1:
            size, head = struct.unpack(">Q", f.read(8))[0], 16
        elif size == 0:
            size = end - pos
        if size < head or pos + size > end:
            return
        if kind in (b"moov", b"trak", b"mdia"):
            _walk_mp4(f, pos + head, pos + size, stamp, depth + 1)
        elif kind in (b"mvhd", b"tkhd", b"mdhd"):
            f.seek(pos + head)
            version = f.read(1)[0]
            f.seek(pos + head + 4)
            f.write(struct.pack(">QQ" if version == 1 else ">II", stamp, stamp))
        pos += size


# Thumbnails and look-alikes

def make_thumb(path, target, ffmpeg=None):
    """Return (difference hash, average colour), or None when no thumbnail is possible."""
    ext = os.path.splitext(path)[1].lower()
    if ext in VIDEOS:
        if not ffmpeg:
            return None
        for seek in ("0.5", "0"):
            subprocess.run([ffmpeg, "-nostdin", "-y", "-loglevel", "error", "-ss", seek, "-i", str(path), "-frames:v", "1",
                            "-vf", "scale=400:-2", "-q:v", "5", str(target)], timeout=90, check=False, **QUIET)
            if os.path.exists(target) and os.path.getsize(target):
                break
        else:
            return None
        image = Image.open(target)
        return look(image.convert("RGB"))
    if ext not in IMAGES:
        return None
    try:
        image = Image.open(path)
        profile = image.info.get("icc_profile")
        image.draft("RGB", (800, 800))
        image = ImageOps.exif_transpose(image).convert("RGB")
        image.thumbnail((420, 560))
        image.save(target, "JPEG", quality=76, icc_profile=profile)
        return look(image)
    except Exception:  # one unreadable picture must not stop the archive
        return None


def look(image):
    grey = image.convert("L").resize((17, 16), Image.LANCZOS).tobytes()
    bits = 0
    for y in range(16):
        for x in range(16):
            bits = bits << 1 | (grey[y * 17 + x + 1] > grey[y * 17 + x])
    colour = tuple(image.resize((3, 3), Image.BOX).tobytes())
    return bits, colour, round(image.width / image.height, 2)


def alike(a, b):
    return (abs(a[2] - b[2]) < 0.05 and bin(a[0] ^ b[0]).count("1") <= 22
            and sum(abs(x - y) for x, y in zip(a[1], b[1])) / len(a[1]) < 9)


# Optional text recognition

def read_text(path, languages, tesseract):
    """Text on a story picture, read with a local Tesseract install."""
    with tempfile.TemporaryDirectory() as folder:
        small = os.path.join(folder, "in.png")
        try:
            image = Image.open(path)
            image.draft("L", (1200, 1200))
            image = image.convert("L")
            image.thumbnail((1000, 2000))
            image.save(small)
        except Exception:
            return ""
        best, best_score = "", 0
        overlay = os.path.join(folder, "white.png")
        image.point(lambda v: 0 if v > 225 else 255).save(overlay)
        for file in (small, overlay):
            out = subprocess.run([tesseract, file, "-", "-l", languages, "--psm", "11", "tsv"], capture_output=True,
                                 text=True, encoding="utf-8", errors="replace", timeout=120, check=False, **QUIET,
                                 env={**os.environ, "OMP_THREAD_LIMIT": "1"}).stdout
            text, score = _good_lines(out)
            if score > best_score:
                best, best_score = text, score
        return best


def _good_lines(tsv):
    lines = {}
    for row in tsv.splitlines()[1:]:
        c = row.split("\t")
        if len(c) == 12 and c[11].strip():
            try:
                lines.setdefault((c[2], c[3], c[4]), []).append((c[11].strip(), float(c[10])))
            except ValueError:
                continue
    out, score = [], 0
    for words in lines.values():
        text = " ".join(w for w, _ in words)
        conf = sum(p for _, p in words) / len(words)
        letters = sum(ch.isalpha() for ch in text)
        long_words = [w for w, _ in words if sum(ch.isalpha() for ch in w) >= 3]
        if conf >= 78 and letters >= 4 and letters / len(text) > 0.6 and long_words and (len(long_words) > 1 or conf >= 90):
            out.append(text)
            score += len(text) * (conf - 60)
    return "\n".join(out), score


def tool(name):
    """Apps started from the macOS Finder do not see Homebrew folders, so look there too."""
    return shutil.which(name) or shutil.which(name, path="/opt/homebrew/bin:/usr/local/bin:/opt/local/bin")
