"""Run with: python -m unittest discover tests"""

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "demo")]

import make_demo  # noqa: E402
from local_meta_export import contacts, media, picker  # noqa: E402
from local_meta_export.build import Builder, clean  # noqa: E402
from local_meta_export.server import grouped  # noqa: E402
from local_meta_export.source import ExportError, Source, fix_text  # noqa: E402


def viewer_data(result):
    text = (Path(result["folder"]) / "app/data.js").read_text("utf-8")
    return json.loads(text[len("window.D="):])


class ArchiveTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.exports = make_demo.make(Path(cls.tmp.name) / "in")
        cls.fb = Builder(sorted(cls.exports.glob("facebook*")), cls.tmp.name, "Europe/Paris").run()
        cls.ig = Builder([next(cls.exports.glob("instagram*"))], cls.tmp.name, "UTC").run()

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_nothing_is_lost(self):
        for r in (self.fb, self.ig):
            self.assertEqual((r["missing"], r["problems"]), ([], []))
            for p in viewer_data(r)["M"]:
                self.assertTrue((Path(r["folder"]) / p).exists(), p)

    def test_missing_part_is_reported(self):
        parts = sorted(self.exports.glob("facebook*"))
        self.assertEqual(len(parts), 3)
        with tempfile.TemporaryDirectory() as t:
            r = Builder(parts[:2], t, "UTC").run()
            self.assertIn("ZIP part is probably missing", r["problems"][0])
            with self.assertRaisesRegex(ExportError, "all parts"):
                Builder(parts[1:], t, "UTC")

    def test_chosen_files_are_grouped(self):
        groups = grouped(self.exports.glob("*.zip"))
        self.assertEqual([len(g["paths"]) for g in groups], [3, 1])
        with self.assertRaisesRegex(ExportError, "one archive at a time"):
            Source(self.exports.glob("*.zip"))

    def test_counts(self):
        self.assertEqual((self.fb["posts"], self.fb["stories"], self.fb["comments"]), (74, 46, 40))
        self.assertEqual((self.ig["posts"], self.ig["stories"], self.ig["comments"]), (48, 60, 10))

    def test_owner_names_and_requests(self):
        d = viewer_data(self.fb)
        self.assertEqual(d["me"]["n"], "Robin Vale")
        kinds = {t["n"]: t["g"] for t in d["threads"]}
        self.assertEqual((kinds["Zoë Hart"], kinds["Lake crew"], kinds["Lucky Winner Desk"]), (0, 1, 2))
        self.assertEqual((kinds["Hot Deals 24/7"], kinds["Unknown Sender"]), (2, 2))
        names = {p["n"] for p in d["people"]}
        self.assertFalse(names & {"Stranger 1", "Unknown Sender", "Lucky Winner Desk"})

    def test_map_and_best_photos(self):
        fb, ig = viewer_data(self.fb), viewer_data(self.ig)
        self.assertGreater(len(fb["geo"]), 20)
        self.assertIn([10.5, -20.25], [g[:2] for g in ig["geo"]])
        self.assertTrue((Path(self.ig["folder"]) / "app/land.js").exists())
        self.assertEqual(len(list((Path(self.ig["folder"]) / "Best photos").iterdir())), len(ig["best"]))
        self.assertGreaterEqual(len(ig["best"]), 5)
        self.assertFalse((Path(self.fb["folder"]) / "Best photos").exists())

    def test_keep_in_touch(self):
        rows = (Path(self.fb["folder"]) / "Contacts/Keep in touch.csv").read_text("utf-8-sig").splitlines()
        self.assertGreater(len(rows), 4)
        self.assertTrue(any("NONE" in r for r in rows))
        months = [int(r.split(",")[2]) for r in rows[1:]]
        self.assertEqual(months, sorted(months, reverse=True))

    def test_highlight_text(self):
        d = viewer_data(self.fb)
        self.assertEqual(len(d["hl"]), 4)
        self.assertIn("Heron Lake, stop 1", [s.get("x") for s in d["stories"]])

    def test_picture_metadata(self):
        photo = next((Path(self.ig["folder"]) / "Photos").rglob("*_0_0.jpg"))
        with Image.open(photo) as image:
            exif = image.getexif()
            taken, gps = exif.get_ifd(0x8769)[0x9003], exif.get_ifd(0x8825)
        self.assertRegex(taken, r"^20\d\d:\d\d:\d\d ")
        self.assertEqual((gps[1], gps[3], float(gps[2][0]), float(gps[4][1])), ("N", "W", 10.0, 15.0))

    def test_wrong_extension_is_fixed(self):
        folder = Path(self.fb["folder"])
        self.assertFalse(list((folder / "Photos").rglob("*.avif")))

    def test_picture_data_is_untouched(self):
        data = make_demo.jpeg(make_demo.picture("x", (64, 64)))
        tagged = media.tag_jpeg(data, media.exif_block("2020:01:02 03:04:05", "+01:00", (-33.9, 18.4), ("A", "B")), "Tea & <cake>")
        self.assertGreater(len(tagged), len(data))
        cut = data.index(b"\xff\xdb")
        self.assertTrue(tagged.endswith(data[cut:]))


    def test_contacts(self):
        people = {p["n"]: p for p in viewer_data(self.fb)["people"]}
        self.assertEqual(people["Mira Stone"]["p"][0][0], "+44 7700 900123")
        self.assertEqual(people["Jonas Reed"]["e"][0][0], "jonas.reed@example.org")
        self.assertIn("nia.brook.example", people["Nia Brook"]["l"][0][0])
        self.assertNotIn("Lucky Winner Desk", people)
        card = (Path(self.fb["folder"]) / "Contacts/Contacts with phone or email.vcf").read_bytes()
        self.assertIn(b"TEL:+447700900123\r\nURL" if b"URL:" in card else b"TEL:+447700900123\r\nNOTE", card)
        ig = {p["n"]: p for p in viewer_data(self.ig)["people"]}
        self.assertEqual(ig["friend_3"]["u"], "https://www.instagram.com/friend_3")
        self.assertEqual(ig["friend_3"]["a"], "Ada Birch")
        self.assertEqual(people["Mira Stone"]["u"], "https://www.facebook.com/mira.stone.demo")
        self.assertNotIn("u", people[make_demo.FRIENDS[5]])


class PageTest(unittest.TestCase):
    @unittest.skipUnless(shutil.which("node"), "needs Node.js")
    def test_page_scripts_parse(self):
        for name in ("viewer.html", "ui.html"):
            page = (ROOT / "local_meta_export" / name).read_text("utf-8")
            script = page[page.rindex("<script>") + 8:page.rindex("</script>")]
            with tempfile.TemporaryDirectory() as t:
                file = Path(t) / "page.js"
                file.write_text(script, "utf-8")
                subprocess.run([shutil.which("node"), "--check", str(file)], check=True)


class SafetyTest(unittest.TestCase):
    def test_phone_numbers(self):
        for text, wanted in {
            "call +44 7700 900123!": ["+44 7700 900123"], "(020) 7946-0958": ["(020) 7946-0958"], "0044 7700 900123": ["0044 7700 900123"],
            "between 12.05.2019 and 14.06.2019": [], "card 4111 1111 1111 1111": [], "GB29 NWBK 6016 1331 9268 19": [],
            "NL91 1234 0417 1643 0012 34": [], "at 50.45010 30.52340": [], "https://example.org/id/4477009001234": [], "order 123": [],
            "0000000000": [], "Recipient code: 3123456789": [], "MTCN: 123-456-7890": [], "(555) 010-4477": ["(555) 010-4477"],
        }.items():
            self.assertEqual(contacts.phones(text), wanted, text)

    def test_file_window_script(self):
        """Compile the system script without opening a window."""
        if sys.platform == "darwin":
            with tempfile.TemporaryDirectory() as t:
                subprocess.run(["osacompile", "-o", f"{t}/x.scpt", "-e", picker.MAC], check=True)
        elif sys.platform == "win32":
            check = f"$e = $null; [void][Management.Automation.Language.Parser]::ParseInput(@'\n{picker.WINDOWS}\n'@, [ref]$null, [ref]$e); exit $e.Count"
            subprocess.run(["powershell", "-NoProfile", "-Command", check], check=True)

    def test_text_repair(self):
        self.assertEqual(fix_text("Zo\u00c3\u00ab"), "Zoë")
        self.assertEqual(fix_text("Zoë ✓"), "Zoë ✓")

    def test_names(self):
        self.assertEqual(clean('a/b:c*"d" .'), "a b c d")
        self.assertEqual(clean("CON"), "CON file")

    def test_paths_cannot_escape(self):
        with tempfile.TemporaryDirectory() as t:
            z = Path(t) / "facebook-x.zip"
            with zipfile.ZipFile(z, "w") as f:
                f.writestr("../../evil.json", "{}")
                f.writestr("your_facebook_activity/posts/your_posts_1.json", "[]")
            s = Source([z])
            self.assertEqual(list(s.entries), ["your_facebook_activity/posts/your_posts_1.json"])
            s.close()

    def test_html_export_is_explained(self):
        with tempfile.TemporaryDirectory() as t:
            z = Path(t) / "facebook-x.zip"
            with zipfile.ZipFile(z, "w") as f:
                f.writestr("index.html", "")
            with self.assertRaisesRegex(ExportError, "JSON"):
                Source([z])


if __name__ == "__main__":
    unittest.main()
