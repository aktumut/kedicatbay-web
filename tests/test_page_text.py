import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "tools"))
from page_text import PageTextError, html_to_oracle  # noqa: E402

WRAP = "<!doctype html><html><head><title>x</title></head><body>%s</body></html>"


class PageTextTests(unittest.TestCase):
    def test_blocks_lists_bold_br_and_entities(self):
        html = WRAP % ("<main><h1>A &amp; B</h1><p>one<br>two <strong>bold</strong> "
                       '<a href="/x">link</a></p><ul><li>a</li><li>b</li></ul><!-- c --></main>')
        self.assertEqual(html_to_oracle(html), "# A & B\none<br>two **bold** link\n- a\n- b\n")

    def test_unknown_tag_text_and_entity_raise(self):
        for bad in ("<main><div>x</div></main>", "stray", "<main><p>&nope;</p></main>",
                    "<main><p>open</main>", "<main></main>"):
            with self.assertRaises(PageTextError, msg=bad):
                html_to_oracle(WRAP % bad)

    def test_footer_is_a_block_and_an_image_is_one_line(self):
        html = WRAP % ('<main><img src="/a.jpg" alt="A cat."><p>x</p></main>'
                       '<footer><a href="/p">Privacy</a> · © 2026</footer>')
        self.assertEqual(html_to_oracle(html), "![A cat.]\nx\nPrivacy · © 2026\n")

    def test_image_without_alt_or_in_a_block_raises(self):
        for bad in ('<main><img src="/a.jpg"></main>', '<main><p>a<img alt="x"></p></main>'):
            with self.assertRaises(PageTextError, msg=bad):
                html_to_oracle(WRAP % bad)

    def test_repo_pages_equal_approved_text(self):
        for name in ("index", "privacy", "support"):
            got = html_to_oracle((REPO / "site" / (name + ".html")).read_text(encoding="utf-8"))
            self.assertEqual(got, (REPO / "tests" / "approved" / (name + ".approved.txt")).read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
