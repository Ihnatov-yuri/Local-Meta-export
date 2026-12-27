# Build with: pyinstaller packaging/app.spec
import re
import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, copy_metadata

ROOT = Path(SPECPATH).parent
VERSION = re.search(r'"(.+?)"', (ROOT / "local_meta_export/__init__.py").read_text().split("__version__")[1])[1]
MAC = sys.platform == "darwin"

a = Analysis(
    [str(ROOT / "local_meta_export/__main__.py")],
    pathex=[str(ROOT)],
    datas=[(str(ROOT / "local_meta_export" / f), "local_meta_export") for f in ("ui.html", "viewer.html", "land.js")]
    + [(str(ROOT / "LICENSE"), "."), (str(ROOT / "THIRD_PARTY.md"), ".")]
    + collect_data_files("tzdata") + copy_metadata("pillow") + copy_metadata("tzdata"),
    hiddenimports=["tzdata", "local_meta_export.facebook", "local_meta_export.instagram"],
    excludes=["tkinter", "numpy"],
)
pyz = PYZ(a.pure)
parts = [] if MAC else [a.binaries, a.datas]
exe = EXE(pyz, a.scripts, *parts, exclude_binaries=MAC, name="Local Meta export" if MAC else "Local-Meta-export",
          console=sys.platform.startswith("linux"), icon=str(ROOT / "packaging/icon.png"))
if MAC:
    app = BUNDLE(
        COLLECT(exe, a.binaries, a.datas, name="Local Meta export"),
        name="Local Meta export.app",
        icon=str(ROOT / "packaging/icon.png"),
        bundle_identifier="io.github.ihnatov-yuri.local-meta-export",
        version=VERSION,
        info_plist={
            "LSUIElement": True,  # the browser page is the window, so no Dock icon
            "NSDownloadsFolderUsageDescription": "To find your Facebook and Instagram exports.",
            "NSDesktopFolderUsageDescription": "To find your Facebook and Instagram exports.",
            "NSDocumentsFolderUsageDescription": "To read exports and save the archive there.",
            "NSRemovableVolumesUsageDescription": "To read exports and save the archive there.",
        },
    )
