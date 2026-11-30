"""Small stdlib HTML scanner shared by the site checks: tags, attributes, title, text."""
import re
from html.parser import HTMLParser

EXTERNAL_RE = re.compile(r"^(?:[a-z][a-z0-9+.-]*:|//)", re.I)
SRCSET_SPLIT = re.compile(r"\s*,\s*")


class PageScan(HTMLParser):
    def __init__(self, html):
        super().__init__(convert_charrefs=True)
        self.tags = []        # (tag, {attr: value})
        self.title = None
        self.heading_text = []  # text inside h1/h2
        self.body_text = []     # all other body text
        self._in_title = False
        self._open = []
        self.feed(html)
        self.close()

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, {k: (v or "") for k, v in attrs}))
        if tag == "title":
            self._in_title = True
        if tag not in ("meta", "link", "img", "br", "input", "hr"):
            self._open.append(tag)

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False
        if tag in self._open:
            while self._open and self._open.pop() != tag:
                pass

    def handle_data(self, data):
        if self._in_title:
            self.title = (self.title or "") + data
        elif "body" in self._open:
            (self.heading_text if {"h1", "h2"} & set(self._open) else self.body_text).append(data)

    def attrs(self, tag, name):
        return [a[name] for t, a in self.tags if t == tag and name in a]

    def count(self, tag):
        return sum(1 for t, _ in self.tags if t == tag)


def is_external(url):
    return bool(EXTERNAL_RE.match(url.strip())) and not url.strip().startswith("data:")


def srcset_urls(value):
    return [c.split()[0] for c in SRCSET_SPLIT.split(value.strip()) if c.strip()]
