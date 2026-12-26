"""A small website for the tests that answers like src/api/installer.py. On its own: python tests/signin_site.py PORT FILE-WITH-A-LICENCE-KEY EMAIL"""
import json
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

ME = {"state": "done", "email": "siti@example.com", "name": "Siti 明", "business": "SAMPLE Kedai Siti", "key": "LARIS1.abc.def", "plan": "Enterprise", "seats": 50, "until": "2028-01-03", "public_key": "MEBZAE5Ws5WJi1u/W2KsMIZ0kGPxMJjP3fFhFDnbQwY="}


def site(port=0, me=ME):
    s = HTTPServer(("127.0.0.1", port), None)
    s.base, s.asked, s.answers, s.code = f"http://127.0.0.1:{s.server_port}", [], [{"state": "waiting"}, me], "BCDF-GHJK"

    class H(BaseHTTPRequestHandler):
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            s.asked.append((self.path, body))
            d = {"device": "secret", "code": s.code, "url": f"{s.base}/#/installer?code={s.code}", "every": 1, "seconds": 20} if "/answer" not in self.path else s.answers.pop(0)
            plain = "plain=1" in self.path
            out = ("".join(f"{k}={v}\n" for k, v in d.items() if v is not None) if plain else json.dumps(d)).encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8" if plain else "application/json")
            self.send_header("Content-Length", str(len(out)))
            self.end_headers()
            self.wfile.write(out)

        def log_message(self, *a):
            pass
    s.RequestHandlerClass = H
    return s


if __name__ == "__main__":
    site(int(sys.argv[1]), ME | {"key": Path(sys.argv[2]).read_text().strip(), "email": sys.argv[3]}).serve_forever()
