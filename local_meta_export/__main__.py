import argparse
import sys

from . import __version__


def main():
    p = argparse.ArgumentParser(prog="local_meta_export", description="Turn Facebook and Instagram exports into a private offline archive.")
    p.add_argument("paths", nargs="*", help="all ZIP parts of one export, or an unpacked folder. Leave empty to open the app page.")
    p.add_argument("-o", "--out", help="where to put the archive (default: next to the export)")
    p.add_argument("--tz", help="time zone such as Europe/Paris (default: this computer's)")
    p.add_argument("--ocr", metavar="LANGS", help="read text on story pictures with Tesseract, for example eng or eng+fra")
    p.add_argument("--port", type=int, default=0, help="port for the app page")
    p.add_argument("--no-browser", action="store_true", help="do not open the browser")
    p.add_argument("--version", action="version", version=__version__)
    o = p.parse_args()
    try:
        import PIL  # noqa: F401
    except ImportError:
        sys.exit("Pillow is missing. Run: python -m pip install pillow")
    if not o.paths:
        from .server import serve
        return serve(o.port, not o.no_browser)

    from .build import Builder
    from .source import ExportError
    last = [""]

    def progress(step, done=0, total=0):
        line = f"{step} {done:,} of {total:,}" if total else step
        end = "" if total and done < total else "\n"
        if sys.stdout.isatty():
            print("\r" + line.ljust(70), end=end, flush=True)
        elif step != last[0]:
            print(step, flush=True)
        last[0] = step

    try:
        r = Builder(o.paths, o.out, o.tz, o.ocr, progress).run()
    except ExportError as e:
        sys.exit(f"Error: {e}")
    print(f"\nDone: {r['files']:,} files, {r['posts']:,} posts, {r['stories']:,} stories, {r['messages']:,} messages.")
    for x in r["problems"] + [f"Missing: {m}" for m in r["missing"]]:
        print("Problem:", x)
    print("Open:", r["start"])
    return 1 if r["missing"] else 0


if __name__ == "__main__":
    sys.exit(main())
