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
        self.assertEqual(len(res), 8)

    def test_changed_word_in_privacy_is_red(self):
        self.edit("privacy.html", "This version has no ads", "This version has no adz")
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

    def test_studio_name_in_footer_and_approved_lines_is_green(self):
        code, res = self.run_check()
        self.assertTrue(res["page_rules"])
        for page in ("index.html", "404.html"):
            self.assertIn(FOOTER_COPY, (self.root / page).read_text(encoding="utf-8"))

    def test_studio_name_in_a_heading_or_css_or_robots_is_red(self):
        self.edit("index.html", "<h1>", "<h1>Lean Software Studio ")
        self.assertRed("page_rules")
        self.edit("index.html", "<h1>Lean Software Studio ", "<h1>")
        self.edit("assets/site.css", ":root", "/* Lean Software Studio */\n:root")
        self.assertRed("page_rules")

    def test_old_footer_is_red(self):
        self.edit("404.html", FOOTER_COPY, "© 2026 Umut Aktaş")
        self.assertRed("page_rules")
        self.edit("index.html", FOOTER_COPY, "© 2026 Umut Aktaş")
        self.assertRed("landing")

    def test_old_support_contact_block_is_red(self):
        self.edit("support.html", "<p>Lean Software Studio<br>Utrecht, the Netherlands<br>",
                  "<p>Umut Aktaş<br>Daelwijcklaan 188<br>3554 HL Utrecht<br>the Netherlands<br>")
        res = self.assertRed("no_street_address")
        self.assertFalse(res["verbatim_privacy_support"])

    def test_street_or_postcode_anywhere_is_red(self):
        for bad in ("Daelwijcklaan", "3554 HL", "1011 AB"):
            self.edit("index.html", SOON_P, SOON_P + " " + bad)
            self.assertRed("no_street_address")
            self.edit("index.html", SOON_P + " " + bad, SOON_P)
        self.edit("assets/site.css", ":root", "/* 3554 HL */\n:root")
        self.assertRed("no_street_address")

    def test_street_in_approved_text_is_red(self):
        approved = self.tmp / "approved"
        shutil.copytree(REPO / "tests" / "approved", approved)
        f = approved / "support.approved.txt"
        f.write_text(f.read_text(encoding="utf-8") + "Daelwijcklaan 188\n", encoding="utf-8")
        out = self.tmp / "r.json"
        p = subprocess.run([sys.executable, str(TOOL), "--root", str(self.root), "--approved", str(approved),
                            "--out", str(out)], capture_output=True, text=True)
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("Daelwijcklaan", p.stdout)

    def test_privacy_carries_v1_1(self):
        html = (self.root / "privacy.html").read_text(encoding="utf-8")
        self.assertIn("privacy policy v1.1 · december 2026", html)
        self.assertIn("<strong>v1.1 · december 2026</strong>", html)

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


FOOTER_COPY = "© 2026 Lean Software Studio"
SOON_P = "Coming soon to Google Play and the App Store"

if __name__ == "__main__":
    unittest.main()
