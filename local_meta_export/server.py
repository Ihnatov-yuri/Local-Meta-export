"""A small local page for choosing the export and following the progress."""

import json
import re
import secrets
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from . import media, picker
from .build import Builder
from .source import ExportError

PAGE = Path(__file__).parent / "ui.html"
NAMED = re.compile(r"^(facebook|instagram|meta)-.*\.zip$", re.I)


class State:
    def __init__(self):
        self.lock = threading.Lock()
        self.job = {"state": "idle"}

    def start(self, options):
        with self.lock:
            if self.job["state"] == "running":
                raise ExportError("An archive is already being built.")
            self.job = {"state": "running", "step": "Starting", "done": 0, "total": 0}
        threading.Thread(target=self._work, args=(options,), daemon=True).start()

    def _progress(self, step, done=0, total=0):
        self.job.update(step=step, done=done, total=total)

    def _work(self, o):
        try:
            result = Builder(o["paths"], o.get("out") or None, o.get("tz") or None, o.get("ocr") or None, self._progress).run()
            self.job = {"state": "done", "result": result}
        except ExportError as e:
            self.job = {"state": "failed", "error": str(e)}
        except Exception as e:
            self.job = {"state": "failed", "error": f"{type(e).__name__}: {e}"}


def exports_nearby():
    """Export ZIPs in Downloads, on the Desktop and in the current folder."""
    files = set()
    for folder in (Path.home() / "Downloads", Path.home() / "Desktop", Path.cwd()):
        try:
            files.update(f for f in folder.iterdir() if NAMED.match(f.name))
        except OSError:
            continue
    return grouped(files)


def grouped(files):
    """Put the parts of one export together. Meta names them alike up to the last dash."""
    groups = {}
    for f in map(Path, files):
        name = re.sub(r"-[^-]+$", "", f.stem) if NAMED.match(f.name) else "Chosen files"
        groups.setdefault((str(f.parent), name), {})[str(f)] = f.stat().st_size
    return [{"name": name, "folder": folder, "paths": sorted(v), "size": sum(v.values())} for (folder, name), v in sorted(groups.items())]


class Presence:
    """Lets the double-click app end by itself once its page is closed."""

    TICK = 1
    PATIENCE = 300   # browsers slow down hidden pages, so wait long before giving up
    GOODBYE = 5      # a reload says goodbye too, so leave time for the page to return

    def __init__(self):
        self.left = None

    def seen(self):
        self.left = self.PATIENCE

    def goodbye(self):
        self.left = self.GOODBYE

    def watch(self, state, stop):
        while True:
            time.sleep(self.TICK)
            if self.left is not None and state.job["state"] != "running":
                self.left -= self.TICK
                if self.left <= 0:
                    return stop()


def serve(port=0, open_browser=True, until_closed=False):
    state, token, presence = State(), secrets.token_urlsafe(24), Presence()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def _allowed(self, need_token=True):
            """Only this computer's own page may talk to the server."""
            host = self.headers.get("Host", "")
            good = host in (f"127.0.0.1:{self.server.server_port}", f"localhost:{self.server.server_port}")
            if good and (not need_token or secrets.compare_digest(self.headers.get("X-Token", ""), token)):
                presence.seen()
                return True
            self.send_error(403)
            return False

        def _send(self, body, kind="application/json"):
            data = body if isinstance(body, bytes) else json.dumps(body).encode()
            self.send_response(200)
            self.send_header("Content-Type", kind + "; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Frame-Options", "DENY")
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            if self.path == "/":
                if self._allowed(False):
                    self._send(PAGE.read_bytes().replace(b"__TOKEN__", token.encode()), "text/html")
            elif self.path == "/api/exports" and self._allowed():
                self._send({"exports": exports_nearby(), "ocr": bool(media.tool("tesseract")), "pick": bool(picker.command())})
            elif self.path == "/api/status" and self._allowed():
                self._send(state.job)
            elif not self.path.startswith("/api/"):
                self.send_error(404)

        def do_POST(self):
            if self.path == f"/api/bye?{token}" and self._allowed(False):
                presence.goodbye()
                return self._send({"ok": True})
            if not self._allowed():
                return
            try:
                body = json.loads(self.rfile.read(min(int(self.headers.get("Content-Length", 0)), 1 << 20)) or b"{}")
                if self.path == "/api/start":
                    paths = [str(Path(p.strip().strip("'\"")).expanduser()) for p in body.get("paths", []) if p.strip()]
                    missing = [p for p in paths if not Path(p).exists()]
                    if not paths or missing:
                        raise ExportError(f"File not found: {missing[0]}" if missing else "Choose an export first.")
                    state.start({**body, "paths": paths})
                    self._send({"ok": True})
                elif self.path == "/api/choose" and picker.command():
                    self._send({"exports": grouped(p for p in picker.choose_files() if Path(p).is_file())})
                elif self.path == "/api/open" and state.job.get("state") == "done":
                    webbrowser.open(Path(state.job["result"]["start"]).as_uri())
                    self._send({"ok": True})
                else:
                    self.send_error(404)
            except (ExportError, ValueError) as e:
                self._send({"error": str(e)})

    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    address = f"http://127.0.0.1:{server.server_port}/"
    print(f"Local Meta export is running at {address}" + ("" if until_closed else "\nClose this window or press Ctrl+C to stop."))
    if until_closed:
        threading.Thread(target=presence.watch, args=(state, server.shutdown), daemon=True).start()
    if open_browser:
        webbrowser.open(address)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
