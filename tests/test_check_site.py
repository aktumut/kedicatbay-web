"""Each site check goes RED on its mutation and GREEN on the untouched tree (KCB-123)."""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
TOOL = REPO / "tools" / "check_site.py"
HEAD = '<title>Kedi Cat Bay</title>'


class CheckSiteTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.root = self.tmp / "site"
        shutil.copytree(REPO / "site", self.root)

    def run_check(self):
        out = self.tmp / "result.json"
        p = subprocess.run([sys.executable, str(TOOL), "--root", str(self.root), "--out", str(out)],
                           capture_output=True, text=True)
        res = {c["name"]: c["pass"] for c in json.loads(out.read_text(encoding="utf-8"))["checks"]}
        return p.returncode, res

    def edit(self, name, old, new):
        f = self.root / name
        text = f.read_text(encoding="utf-8")
        self.assertIn(old, text)
        f.write_text(text.replace(old, new, 1), encoding="utf-8")

    def assertRed(self, check):
        code, res = self.run_check()
        self.assertNotEqual(code, 0)
        self.assertFalse(res[check], check + " should be red")
        return res

    def test_green_on_unmutated_tree(self):
        code, res = self.run_check()
        self.assertEqual(code, 0, res)
        self.assertTrue(all(res.values()), res)
        self.assertEqual(len(res), 7)

    def test_changed_word_in_privacy_is_red(self):
        self.edit("privacy.html", "No ads, no tracking", "No ads, no tracing")
        self.assertRed("verbatim_privacy_support")

    def test_changed_word_in_support_is_red(self):
        self.edit("support.html", "we read every message", "we read each message")
        self.assertRed("verbatim_privacy_support")

    def test_dropped_noindex_is_red(self):
        self.edit("index.html", '<meta name="robots" content="noindex">\n', "")
        self.assertRed("page_rules")

    def test_added_script_is_red(self):
        self.edit("index.html", "</main>", "<script>1</script></main>")
        self.assertRed("page_rules")

    def test_event_attribute_and_style_attribute_are_red(self):
        self.edit("index.html", '<p class="soon">', '<p onclick="x" class="soon">')
        self.assertRed("page_rules")
        self.edit("index.html", ' onclick="x"', ' style="color:red"')
        self.assertRed("page_rules")

    def test_external_src_is_red(self):
        self.edit("index.html", "</main>", '<img src="https://example.com/x.png" alt=""></main>')
        self.assertRed("page_rules")

    def test_studio_name_is_red(self):
        self.edit("index.html", SOON_P, SOON_P + " Lean Software Studio")
        self.assertRed("page_rules")

    def test_angle_bracket_is_red(self):
        self.edit("index.html", SOON_P, SOON_P + " ⟨x⟩")
        self.assertRed("no_angle_brackets")

    def test_missing_local_file_is_red(self):
        (self.root / "assets" / "promenade-393.jpg").unlink()
        self.assertRed("local_refs")

    def test_landing_line_changed_is_red(self):
        self.edit("index.html", "slowly come to trust you", "slowly come to trust us")
        self.assertRed("landing")

    def test_csp_changed_is_red(self):
        self.edit("_headers", "default-src 'none'", "default-src 'self'")
        self.assertRed("headers")

    def test_low_contrast_link_is_red(self):
        self.edit("assets/site.css", "--link: #a15c39;", "--link: #a9603c;")
        self.assertRed("contrast")


SOON_P = "Coming soon to Google Play and the App Store"

if __name__ == "__main__":
    unittest.main()
