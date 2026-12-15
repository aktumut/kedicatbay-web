"""Landing head checks kept out of check_site.py (KCB-241): link-preview tags, the preview image, the icons.

Every page carries the two icon links (paw PNGs, no blank data: icon); the landing carries the Open Graph and
Twitter tags, whose image and url point at kedicatbay.net only. The image files are read as bytes (stdlib).
"""
import struct
from pathlib import Path

from site_scan import PageScan

SITE_URL = "https://kedicatbay.net/"
OG_IMAGE = "assets/og-1200x630.jpg"
OG_SIZE = (1200, 630)
ICONS = (("icon", "32x32", "/assets/favicon-32.png", (32, 32)),
         ("apple-touch-icon", "180x180", "/assets/apple-touch-icon-180.png", (180, 180)))
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
SOF = set(range(0xC0, 0xD0)) - {0xC4, 0xC8, 0xCC}


def png_size(data):
    if data[:8] != PNG_MAGIC or data[12:16] != b"IHDR":
        return None
    return struct.unpack(">II", data[16:24])


def jpeg_size(data):
    if data[:2] != b"\xff\xd8":
        return None
    i = 2
    while i + 9 < len(data):
        if data[i] != 0xFF:
            return None
        marker = data[i + 1]
        if marker in SOF:
            h, w = struct.unpack(">HH", data[i + 5:i + 9])
            return w, h
        i += 2 + struct.unpack(">H", data[i + 2:i + 4])[0]
    return None


def icon_link_problems(links):
    """Per-page: both icon links present with the stated sizes and hrefs; the blank data: icon is gone."""
    bad = [] if not any(a.get("href", "").startswith("data:") for a in links) else ["blank data: icon link"]
    for rel, sizes, href, _ in ICONS:
        ok = any(a.get("rel") == rel and a.get("sizes") == sizes and a.get("href") == href
                 and (rel != "icon" or a.get("type") == "image/png") for a in links)
        if not ok:
            bad.append('no <link rel="%s" sizes="%s" href="%s">' % (rel, sizes, href))
    return bad


def og_problems(html, line):
    """The link-preview tags of a served or local landing page: each present exactly once with the exact value."""
    metas = [a for t, a in PageScan(html).tags if t == "meta"]
    want = {("property", "og:title"): "Kedi Cat Bay", ("property", "og:description"): line,
            ("property", "og:image"): SITE_URL + OG_IMAGE, ("property", "og:url"): SITE_URL,
            ("name", "twitter:card"): "summary_large_image"}
    bad = []
    for (key, name), value in want.items():
        got = [a.get("content") for a in metas if a.get(key) == name]
        if got != [value]:
            bad.append("%s %r, want exactly %r" % (name, got, value))
    return bad


def check_head_meta(root, _approved, line):
    try:
        bad = og_problems((root / "index.html").read_text(encoding="utf-8"), line)
    except OSError as e:
        return False, str(e)
    files = [(root / OG_IMAGE, jpeg_size, OG_SIZE, "JPEG")]
    files += [(root / href.lstrip("/"), png_size, size, "PNG") for _, _, href, size in ICONS]
    for path, reader, size, kind in files:
        try:
            got = reader(path.read_bytes())
        except OSError:
            got = None
        if got != size:
            bad.append("%s is not a %dx%d %s (read %r)" % (path.name, size[0], size[1], kind, got))
    return not bad, "\n".join(bad) or "og/twitter tags exact; og image 1200x630 JPEG; icons 32 and 180 px PNG"
