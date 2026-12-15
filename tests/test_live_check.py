"""live_check against a local server that mimics Cloudflare Pages (clean URLs, 404 page)."""
import contextlib
import http.server
import io
import json
import tempfile
import threading
import unittest
from pathlib import Path

import sys
REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "tools"))
import live_check  # noqa: E402

SITE = REPO / "site"


def handler(cookie):
    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            name = {"/": "index.html", "/privacy": "privacy.html", "/support": "support.html"}.get(self.path)
            code, f = (200, name) if name else (404, "404.html")
            body = (SITE / f).read_bytes()
            self.send_response(code)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            if cookie:
                self.send_header("Set-Cookie", "a=b")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass
    return H


class LiveCheckTests(unittest.TestCase):
    def serve(self, cookie):
        srv = http.server.HTTPServer(("127.0.0.1", 0), handler(cookie))
        self.addCleanup(srv.server_close)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.shutdown)
        return "http://127.0.0.1:%d" % srv.server_port

    def run_live(self, cookie):
        base = self.serve(cookie)
        out = Path(tempfile.mkdtemp()) / "live.json"
        with contextlib.redirect_stdout(io.StringIO()):
            code = live_check.main([base, "--out", str(out)])
        return code, json.loads(out.read_text())

    def test_green_against_a_faithful_server(self):
        code, res = self.run_live(False)
        self.assertEqual(code, 0, res)
        self.assertEqual([c["status"] for c in res["checks"]].count("pass"), 9)
        self.assertEqual([c["name"] for c in res["checks"] if c["status"] == "not_run"], ["www redirect"])

    def test_landing_text_and_og_tags_are_checked(self):
        code, res = self.run_live(False)
        names = [c["name"] for c in res["checks"]]
        self.assertIn("text /", names)
        self.assertIn("og meta /", names)

    def test_set_cookie_is_red(self):
        code, res = self.run_live(True)
        self.assertEqual(code, 1)
        self.assertEqual([c["name"] for c in res["checks"] if c["status"] == "fail"], ["no Set-Cookie"])


if __name__ == "__main__":
    unittest.main()
