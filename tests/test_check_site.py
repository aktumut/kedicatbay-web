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
        self.assertEqual(len(res), 9)

    def test_changed_word_in_privacy_is_red(self):
        self.edit("privacy.html", "This version has no ads", "This version has no adz")
        self.assertRed("verbatim_approved_text")

    def test_changed_word_on_landing_is_red(self):
        self.edit("index.html", "write to ", "mail ")
        self.assertRed("verbatim_approved_text")

    def test_join_line_without_mailto_link_is_red(self):
        self.edit("index.html", '<a href="mailto:hello@leansoftwarestudio.com">', "<a>")
        self.assertRed("landing")

    def test_join_line_with_other_address_is_red(self):
        self.edit("index.html", 'href="mailto:hello@leansoftwarestudio.com"', 'href="mailto:x@example.com"')
        self.assertRed("page_rules")

    def test_join_line_promise_words_are_red(self):
        self.edit("index.html", "Play it early", "Play it early, free")
        self.assertRed("landing")

    def test_changed_word_in_support_is_red(self):
        self.edit("support.html", "we read every message", "we read each message")
        self.assertRed("verbatim_approved_text")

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
        self.assertFalse(res["verbatim_approved_text"])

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
        self.edit("index.html", "slowly come to trust you.</p>", "slowly come to trust us.</p>")
        self.assertRed("landing")

    def test_csp_changed_is_red(self):
        self.edit("_headers", "default-src 'none'", "default-src 'self'")
        self.assertRed("headers")

    def test_low_contrast_link_is_red(self):
        self.edit("assets/site.css", "--link: #a45c3a;", "--link: #a9603c;")
        self.assertRed("contrast")


    def test_each_head_tag_is_required(self):
        for old in ('<meta property="og:title" content="Kedi Cat Bay">',
                    '<meta property="og:description" content="A twilight walk by the sea, and the stray cats who slowly come to trust you.">',
                    '<meta property="og:image" content="https://kedicatbay.net/assets/og-1200x630.jpg">',
                    '<meta property="og:url" content="https://kedicatbay.net/">',
                    '<meta name="twitter:card" content="summary_large_image">'):
            self.edit("index.html", old + "\n", "")
            self.assertRed("head_meta")
            self.edit("index.html", "<title>", old + "\n<title>")

    def test_og_wrong_values_are_red(self):
        for old, new in (("og:description\" content=\"A twilight", "og:description\" content=\"Free. A twilight"),
                         ("https://kedicatbay.net/assets/og-1200x630.jpg", "https://example.com/og-1200x630.jpg"),
                         ("https://kedicatbay.net/\">", "https://example.com/\">"),
                         ("summary_large_image", "summary")):
            self.edit("index.html", old, new)
            self.assertRed("head_meta")
            self.edit("index.html", new, old)

    def test_og_image_must_be_a_1200_by_630_jpeg(self):
        f = self.root / "assets" / "og-1200x630.jpg"
        good = f.read_bytes()
        f.write_bytes((self.root / "assets" / "promenade-393.jpg").read_bytes())
        self.assertRed("head_meta")
        f.write_bytes(b"\x89PNG\r\n\x1a\n" + good[8:])
        self.assertRed("head_meta")
        f.unlink()
        self.assertRed("head_meta")

    def test_icons_are_png_files_of_the_stated_size(self):
        for name in ("favicon-32.png", "apple-touch-icon-180.png"):
            f = self.root / "assets" / name
            good = f.read_bytes()
            f.write_bytes((self.root / "assets" / "promenade-393.jpg").read_bytes())
            self.assertRed("head_meta")
            f.write_bytes(good)
        self.edit("index.html", 'sizes="180x180"', 'sizes="32x32"')
        self.assertRed("page_rules")

    def test_blank_data_icon_or_missing_icon_is_red_on_every_page(self):
        for page in ("index.html", "privacy.html", "support.html", "404.html"):
            self.edit(page, '<link rel="icon" type="image/png" sizes="32x32" href="/assets/favicon-32.png">',
                      '<link rel="icon" href="data:,">')
            self.assertRed("page_rules")
            self.edit(page, '<link rel="icon" href="data:,">',
                      '<link rel="icon" type="image/png" sizes="32x32" href="/assets/favicon-32.png">')
            self.edit(page, '<link rel="apple-touch-icon" sizes="180x180" href="/assets/apple-touch-icon-180.png">\n', "")
            self.assertRed("page_rules")
            self.edit(page, "<link rel=\"stylesheet\"", '<link rel="apple-touch-icon" sizes="180x180" href="/assets/apple-touch-icon-180.png">\n<link rel="stylesheet"')

    def test_og_url_only_on_kedicatbay_net_and_no_new_csp_host(self):
        self.edit("_headers", "img-src 'self' data:", "img-src 'self' data: https://kedicatbay.net")
        self.assertRed("headers")


FOOTER_COPY = "© 2026 Lean Software Studio"
SOON_P = "Coming soon to Google Play and the App Store"

if __name__ == "__main__":
    unittest.main()
