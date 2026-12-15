#!/usr/bin/env python3
"""Site oracle (KCB-123). Exit 0 = green. Read-only except its result JSON.

  python3 tools/check_site.py [--root site] [--approved tests/approved] [--out tools/out/check_site.json]
"""
import argparse
import difflib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from page_text import PageTextError, html_to_oracle  # noqa: E402
from site_head import check_head_meta, icon_link_problems  # noqa: E402
from site_rules import STUDIO, check_no_address, studio_problems  # noqa: E402
from site_scan import PageScan, is_external, srcset_urls  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
MAIL = "mailto:hello@leansoftwarestudio.com"
ANCHORS = {"/", "/privacy", "/support", MAIL, "https://autoriteitpersoonsgegevens.nl"}
TITLES = {"index": "Kedi Cat Bay", "privacy": "Kedi Cat Bay — Privacy policy",
          "support": "Kedi Cat Bay — Support", "404": "Kedi Cat Bay"}
LINE = "A twilight walk by the sea, and the stray cats who slowly come to trust you."
SOON = "Coming soon to Google Play and the App Store"
JOIN = ('<p class="join">Play it early: write to <a href="%s">hello@leansoftwarestudio.com</a></p>' % MAIL)
COPY = "© 2026 Lean Software Studio"
CSP = ("Content-Security-Policy: default-src 'none'; style-src 'self'; font-src 'self'; "
       "img-src 'self' data:; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
ON_ATTR = re.compile(r"^on", re.I)
CSS_URL = re.compile(r"url\(\s*['\"]?([^'\")]+?)['\"]?\s*\)", re.I)
CSS_IMPORT = re.compile(r"@import", re.I)
ANGLES = ("\u27e8", "\u27e9")
CONTRAST_MIN = {"--ink": 7.0, "--ink-secondary": 7.0, "--link": 4.5}


def read(p):
    return p.read_text(encoding="utf-8")


def pages(root):
    return sorted(root.glob("*.html"))


def check_verbatim(root, approved):
    bad = []
    for name in ("index", "privacy", "support"):
        try:
            got = html_to_oracle(read(root / (name + ".html")))
        except (PageTextError, OSError) as e:
            bad.append("%s: %s" % (name, e))
            continue
        want = read(approved / (name + ".approved.txt"))
        if got != want:
            bad.append("%s differs:\n%s" % (name, "".join(difflib.unified_diff(
                want.splitlines(True), got.splitlines(True), "approved", "page"))))
        html = read(root / (name + ".html"))
        if html.count("<main") != 1:
            bad.append("%s: expected exactly one <main>" % name)
    return not bad, "\n".join(bad) or "index, privacy and support equal the approved text"


def page_problems(path):
    html, name, bad = read(path), path.stem, []
    scan = PageScan(html)
    if not html.lower().startswith("<!doctype html>"):
        bad.append("no doctype")
    if scan.attrs("html", "lang") != ["en"]:
        bad.append('html lang is not "en"')
    if "utf-8" not in [c.lower() for c in scan.attrs("meta", "charset")]:
        bad.append("no meta charset utf-8")
    metas = [a for t, a in scan.tags if t == "meta"]
    if not any(a.get("name") == "viewport" and a.get("content") == "width=device-width, initial-scale=1" for a in metas):
        bad.append("no viewport meta")
    if not any(a.get("name") == "robots" and a.get("content") == "noindex" for a in metas):
        bad.append("no robots noindex meta")
    links = [a for t, a in scan.tags if t == "link"]
    bad += icon_link_problems(links)
    if not any(a.get("rel") == "stylesheet" and a.get("href") == "/assets/site.css" for a in links):
        bad.append("no stylesheet link to /assets/site.css")
    if (scan.title or "").strip() != TITLES.get(name):
        bad.append("title %r, want %r" % (scan.title, TITLES.get(name)))
    for tag in ("script", "style"):
        if scan.count(tag):
            bad.append("<%s> present" % tag)
    for tag, attrs in scan.tags:
        for a in attrs:
            if ON_ATTR.match(a):
                bad.append("<%s %s=> event attribute" % (tag, a))
            if a == "style":
                bad.append("<%s style=> attribute" % tag)
        for u in ([attrs["src"]] if "src" in attrs else []) + (srcset_urls(attrs["srcset"]) if "srcset" in attrs else []):
            if is_external(u):
                bad.append("<%s> external src %s" % (tag, u))
        if tag == "link" and "href" in attrs and is_external(attrs["href"]):
            bad.append("<link> external href %s" % attrs["href"])
        if tag == "a" and attrs.get("href") not in ANCHORS:
            bad.append("anchor to %r not allowed" % attrs.get("href"))
    bad += studio_problems(name, html)
    return bad


def check_page_rules(root, _approved):
    files, bad = pages(root), []
    if not files:
        return False, "no site/*.html"
    for p in files:
        bad += ["%s: %s" % (p.name, b) for b in page_problems(p)]
    for p in root.rglob("*"):
        if p.suffix in (".css", ".txt") and p.parent.name != "fonts" and STUDIO.search(read(p)):
            bad.append("%s: studio name appears" % p.name)
    return not bad, "\n".join(bad) or "%d pages pass the per-page rules" % len(files)


def resolve(root, ref, base):
    ref = ref.split("#")[0].split("?")[0]
    if not ref or ref.startswith(("mailto:", "data:")) or is_external(ref):
        return None
    if ref == "/":
        return root / "index.html"
    target = root / ref.lstrip("/") if ref.startswith("/") else base.parent / ref
    if not target.suffix and (root / (ref.lstrip("/") + ".html")).exists():
        return root / (ref.lstrip("/") + ".html")
    return target


def check_local_refs(root, _approved):
    bad, n = [], 0
    refs = []
    for p in pages(root):
        scan = PageScan(read(p))
        for tag, attrs in scan.tags:
            refs += [(p, attrs[k]) for k in ("href", "src") if k in attrs]
            if "srcset" in attrs:
                refs += [(p, u) for u in srcset_urls(attrs["srcset"])]
    for c in root.rglob("*.css"):
        refs += [(c, u) for u in CSS_URL.findall(read(c))]
        if CSS_IMPORT.search(read(c)):
            bad.append("%s: @import" % c.name)
    for src, ref in refs:
        if ref is None:
            continue
        if src.suffix == ".css" and is_external(ref):
            bad.append("%s: external url() %s" % (src.name, ref))
            continue
        t = resolve(root, ref, src)
        if t is not None:
            n += 1
            if not t.is_file():
                bad.append("%s: %s does not resolve to a file" % (src.name, ref))
    return not bad, "\n".join(bad) or "%d local references resolve" % n


def check_landing(root, _approved):
    bad = []
    try:
        html = read(root / "index.html")
    except OSError as e:
        return False, str(e)
    scan = PageScan(html)
    if '<p class="line">%s</p>' % LINE not in html:
        bad.append("exact line missing")
    if SOON not in html:
        bad.append("coming-soon text missing")
    hrefs = scan.attrs("a", "href")
    for want in ("/privacy", "/support"):
        if want not in hrefs:
            bad.append("no link to " + want)
    if JOIN not in html:
        bad.append("exact join line missing")
    if COPY not in html:
        bad.append("copyright text missing")
    return not bad, "\n".join(bad) or "landing has the line, coming-soon text, join line, footer links and copyright"


def check_headers(root, _approved):
    try:
        lines = [l.strip() for l in read(root / "_headers").splitlines()]
    except OSError as e:
        return False, str(e)
    return (CSP in lines), "CSP line present" if CSP in lines else "CSP line missing or different"


def check_no_brackets(root, _approved):
    bad = [str(p.relative_to(root)) for p in root.rglob("*") if p.is_file()
           and any(a.encode() in p.read_bytes() for a in ANGLES)]
    return not bad, ("angle brackets in: " + ", ".join(bad)) if bad else "no U+27E8/U+27E9 in site/"


def luminance(hexcolor):
    c = [int(hexcolor[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    c = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def ratio(fg, bg):
    hi, lo = sorted((luminance(fg), luminance(bg)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def check_contrast(root, _approved):
    try:
        css = read(root / "assets" / "site.css")
    except OSError as e:
        return False, str(e)
    val = lambda n: (re.search(r"%s:\s*(#[0-9a-fA-F]{6})\s*;" % re.escape(n), css) or [None, None])[1]
    paper, bad, out = val("--paper"), [], []
    for name, minimum in CONTRAST_MIN.items():
        if not (paper and val(name)):
            bad.append("%s or --paper not found" % name)
            continue
        r = ratio(val(name), paper)
        out.append("%s %s on %s = %.2f (min %.1f)" % (name, val(name), paper, r, minimum))
        if r < minimum:
            bad.append("%s contrast %.2f below %.1f" % (name, r, minimum))
    return not bad, "\n".join(bad + out)


CHECKS = [("verbatim_approved_text", check_verbatim), ("page_rules", check_page_rules),
          ("local_refs", check_local_refs), ("landing", check_landing), ("head_meta", lambda r, a: check_head_meta(r, a, LINE)),
          ("headers", check_headers),
          ("no_angle_brackets", check_no_brackets), ("contrast", check_contrast),
          ("no_street_address", check_no_address)]


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(REPO / "site"))
    ap.add_argument("--approved", default=str(REPO / "tests" / "approved"))
    ap.add_argument("--out", default=str(REPO / "tools" / "out" / "check_site.json"))
    a = ap.parse_args(argv)
    results = []
    for name, fn in CHECKS:
        try:
            ok, detail = fn(Path(a.root), Path(a.approved))
        except Exception as e:  # a crashing check is a red check
            ok, detail = False, "check crashed: %r" % e
        results.append({"name": name, "pass": bool(ok), "detail": detail})
        print("%s %s" % ("PASS" if ok else "FAIL", name))
        if not ok:
            print(detail)
    green = all(r["pass"] for r in results)
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"green": green, "checks": results}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return 0 if green else 1


if __name__ == "__main__":
    sys.exit(main())
