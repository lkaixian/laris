"""A stand-in for an AI service, for the life tests on GitHub: python tests/ai_stand_in.py PORT. It answers only to the key 'cikeycikey'."""
import json
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer


class H(BaseHTTPRequestHandler):
    def reply(self, code, body):
        out = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Length", str(len(out)))
        self.end_headers()
        self.wfile.write(out)

    def do_GET(self):
        self.reply(200, {"data": [{"id": "small"}, {"id": "eyes"}]})

    def do_POST(self):
        self.rfile.read(int(self.headers["Content-Length"]))
        if self.headers.get("Authorization") != "Bearer cikeycikey":
            return self.reply(401, {"error": "no"})
        self.reply(200, {"choices": [{"message": {"content": '{"items": [], "quantity": 2}'}}]})


HTTPServer(("0.0.0.0", int(sys.argv[1])), H).serve_forever()
