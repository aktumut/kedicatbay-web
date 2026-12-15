"""Two site rules kept out of check_site.py (KCB-198): the studio-name rule and the no-address rule.

Studio name: Umut, 14 Dec 2026 (design book D10): "Lean Software Studio" may appear only in the
approved texts' contact and controller lines and in the footer. Never anywhere else.
Address: no street, house number or postcode on any page, stylesheet or text file.
"""
import re

STUDIO = re.compile(r"Lean\s+Software\s+Studio", re.I)
FOOTER = re.compile(r"<footer>.*?</footer>", re.S)
# The approved-text lines (html_to_oracle format) that may name the studio.
STUDIO_LINES = ("Kedi Cat Bay is made by Lean Software Studio, Utrecht, the Netherlands.",
                "Lean Software Studio<br>Utrecht, the Netherlands<br>")
FOOTER_COPY = "© 2026 Lean Software Studio"
STREET = re.compile(r"Daelwijcklaan", re.I)
POSTCODE = re.compile(r"\b\d{4} ?[A-Z]{2}\b")
TEXT_SUFFIXES = (".html", ".css", ".txt", ".js", ".json", ".xml", ".md")


def studio_in_page(html, oracle=None):
    """True if the studio name appears outside the footer and the approved contact/controller lines."""
    rest = FOOTER.sub("", html)
    if oracle is not None:
        lines = [l for l in oracle.splitlines() if STUDIO.search(l)]
        if not all(l.startswith(STUDIO_LINES) for l in lines):
            return True
        return bool(STUDIO.search(rest)) and not lines
    return bool(STUDIO.search(rest))


def studio_problems(name, html):
    """Per-page studio-name problems: the footer reads the approved copyright; no other place names the studio."""
    from page_text import PageTextError, html_to_oracle
    bad = []
    if name in ("index", "404") and FOOTER_COPY not in html:
        bad.append('footer does not read "%s"' % FOOTER_COPY)
    oracle = None
    if name in ("privacy", "support"):
        try:
            oracle = html_to_oracle(html)
        except PageTextError:
            oracle = ""
    if studio_in_page(html, oracle):
        bad.append('"Lean Software Studio" outside the footer and the approved contact/controller lines')
    return bad


def address_hits(text):
    return STREET.findall(text) + POSTCODE.findall(text)


def check_no_address(root, approved):
    bad, n = [], 0
    for base in (root, approved):
        for p in sorted(base.rglob("*")):
            if p.is_file() and (p.suffix in TEXT_SUFFIXES or p.name == "_headers"):
                n += 1
                hits = address_hits(p.read_text(encoding="utf-8", errors="ignore"))
                if hits:
                    bad.append("%s: street address or postcode %r" % (p.name, hits[0]))
    return not bad, "\n".join(bad) or "%d text files hold no street address or postcode" % n
