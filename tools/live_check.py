#!/usr/bin/env python3
"""Live oracle for the deployed site (KCB-123). Run after deploy; not run in CI.

  python3 tools/live_check.py https://kedicatbay.net [--out tools/out/live_check.json] [--skip-www]

Checks: / /privacy /support answer 200; /nope answers 404; https://www.<host>/ redirects
(301/308) to the apex; no Set-Cookie on any response; the served privacy and support text
equals tests/approved/* (landing included, with its Play-it-early line); the landing's og/twitter tags are exact. Exit 0 = every check passed. A check that cannot apply is "not_run".
"""
import argparse
import http.client
import json
import sys
from pathlib import Path
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent))
from page_text import PageTextError, html_to_oracle  # noqa: E402
from site_head import og_problems  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
TIMEOUT_S = 20
PAGES = ("/", "/privacy", "/support")
MISSING = "/nope"
LINE = "A twilight walk by the sea, and the stray cats who slowly come to trust you."
REDIRECTS = (301, 308)


def fetch(scheme, host, path):
    cls = http.client.HTTPSConnection if scheme == "https" else http.client.HTTPConnection
    conn = cls(host, timeout=TIMEOUT_S)
    try:
        conn.request("GET", path, headers={"User-Agent": "kedicatbay-live-check"})
        r = conn.getresponse()
        return r.status, r.getheaders(), r.read().decode("utf-8", "replace")
    finally:
        conn.close()


def run(base, skip_www=False):
    u = urlsplit(base)
    scheme, host = u.scheme, u.netloc
    results, cookies, bodies = [], [], {}

    def add(name, status, detail):
        results.append({"name": name, "status": status, "detail": detail})

    for path in PAGES + (MISSING,):
        want = 404 if path == MISSING else 200
        try:
            code, headers, body = fetch(scheme, host, path)
        except OSError as e:
            add("GET " + path, "fail", "request failed: %r" % e)
            continue
        bodies[path] = body
        cookies += [path for k, _ in headers if k.lower() == "set-cookie"]
        add("GET " + path, "pass" if code == want else "fail", "status %d, want %d" % (code, want))
    for name in ("index", "privacy", "support"):
        path = "/" if name == "index" else "/" + name
        want = (REPO / "tests" / "approved" / (name + ".approved.txt")).read_text(encoding="utf-8")
        try:
            got = html_to_oracle(bodies[path])
        except (KeyError, PageTextError) as e:
            add("text " + path, "fail", "cannot read served page: %r" % e)
            continue
        add("text " + path, "pass" if got == want else "fail",
            "equals approved text" if got == want else "served text differs from approved")
    try:
        bad = og_problems(bodies["/"], LINE)
    except KeyError:
        bad = ["landing not fetched"]
    add("og meta /", "fail" if bad else "pass", "; ".join(bad) or "og and twitter tags exact")
    bare = host.split(":")[0]
    if skip_www or bare.endswith(".pages.dev") or bare in ("localhost", "127.0.0.1") or bare.startswith("www."):
        add("www redirect", "not_run", "no www.<host> to test for " + bare)
    else:
        try:
            code, headers, _ = fetch("https", "www." + bare, "/")
            loc = dict((k.lower(), v) for k, v in headers).get("location", "")
            ok = code in REDIRECTS and urlsplit(loc).netloc == bare
            add("www redirect", "pass" if ok else "fail", "status %d, location %r" % (code, loc))
        except OSError as e:
            add("www redirect", "fail", "request failed: %r" % e)
    add("no Set-Cookie", "fail" if cookies else "pass", ("Set-Cookie on " + ", ".join(cookies)) if cookies else "none seen")
    return results


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("base")
    ap.add_argument("--out", default=str(REPO / "tools" / "out" / "live_check.json"))
    ap.add_argument("--skip-www", action="store_true")
    a = ap.parse_args(argv)
    results = run(a.base, a.skip_www)
    for r in results:
        print("%s %s: %s" % (r["status"].upper(), r["name"], r["detail"]))
    green = all(r["status"] != "fail" for r in results)
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"base": a.base, "green": green, "checks": results}, indent=2) + "\n", encoding="utf-8")
    return 0 if green else 1


if __name__ == "__main__":
    sys.exit(main())
