"""Run a packaged app on fictional exports. Usage: python packaging/smoke_test.py path/to/app"""

import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "demo"))
import make_demo  # noqa: E402

app = str(Path(sys.argv[1]).resolve())
with tempfile.TemporaryDirectory() as t:
    exports = make_demo.make(Path(t) / "in")
    for kind in ("facebook", "instagram"):
        parts = [str(p) for p in sorted(exports.glob(f"{kind}*.zip"))]
        subprocess.run([app, *parts, "--out", t, "--tz", "Europe/Paris"], check=True, timeout=300)
        folder = Path(t) / f"{kind.capitalize()} Archive"
        assert (folder / "START HERE.html").exists() and (folder / "app/data.js").stat().st_size > 1000, kind
        assert list((folder / "app/thumbs").glob("*.jpg")), "no thumbnails"

server = subprocess.Popen([app, "--no-browser", "--port", "8765"])
try:
    for _ in range(60):
        try:
            page = urllib.request.urlopen("http://127.0.0.1:8765/", timeout=2).read().decode()
            break
        except OSError:
            time.sleep(0.5)
    assert "Choose ZIP files" in page
    token = page.split("const T='")[1].split("'")[0]
    urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:8765/api/bye?{token}", method="POST", data=b""), timeout=5)
    assert server.wait(30) == 0, "the app did not end after its page was closed"
finally:
    if server.poll() is None:
        server.kill()
print("The packaged app works.")
