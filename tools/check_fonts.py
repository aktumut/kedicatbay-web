#!/usr/bin/env python3
"""Font coverage (KCB-123). Needs fonttools: python3 -m venv v && v/bin/pip install fonttools brotli.
Not run in CI (CI is stdlib only). Every character a page renders must be in the woff2 subset
of the face that draws it: h1/h2 in Baloo 2 (Bold, SemiBold), everything else in Nunito
(Regular, SemiBold, Bold). Writes tools/out/check_fonts.json; exit 0 = all covered.
"""
import json
import sys
from pathlib import Path

from fontTools.ttLib import TTFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
from site_scan import PageScan  # noqa: E402

SITE = Path(__file__).resolve().parent.parent / "site"
FACES = {"heading": ["Baloo2-Bold", "Baloo2-SemiBold"], "body": ["Nunito-Regular", "Nunito-SemiBold", "Nunito-Bold"]}


def main():
    cmaps = {f: set(TTFont(SITE / "assets" / "fonts" / (f + ".woff2")).getBestCmap())
             for fs in FACES.values() for f in fs}
    report, ok = [], True
    for page in sorted(SITE.glob("*.html")):
        scan = PageScan(page.read_text(encoding="utf-8"))
        used = {"heading": set("".join(scan.heading_text)), "body": set("".join(scan.body_text))}
        for role, chars in used.items():
            chars = {c for c in chars if not c.isspace()}
            for face in FACES[role]:
                missing = sorted(c for c in chars if ord(c) not in cmaps[face])
                ok = ok and not missing
                report.append({"page": page.name, "face": face, "chars": len(chars),
                               "missing": ["U+%04X" % ord(c) for c in missing]})
    out = Path(__file__).resolve().parent / "out" / "check_fonts.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps({"green": ok, "report": report}, indent=2) + "\n", encoding="utf-8")
    for r in report:
        print("%s %-18s %3d chars, missing %s" % (r["page"], r["face"], r["chars"], r["missing"] or "none"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
