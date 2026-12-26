"""The developer pages (web/src/developers) say what the server really does, and the samples on them run."""
import hashlib
import hmac
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

from src import outbound, pipeline
from src.api import ai_connect, mcp, public_api

WEB = Path(__file__).parent.parent / "web/src"
PAGE, TEXT, CODE = ((WEB / n).read_text(encoding="utf-8") for n in ("Developers.tsx", "developers/text.ts", "developers/code.ts"))


def sample(name: str, host="") -> str:
    """The text a reader copies: the template string after `export const <name>`, with its escapes undone."""
    raw = re.search(rf"export const {name}\b[^`]*`((?:[^`\\]|\\.)*)`", CODE, re.S)[1]
    return raw.replace("${host}", host).replace("\\\\", "\\")


def port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def call(url, body=None, headers=None, tries=50):
    for _ in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, body, headers or {}), timeout=5) as r:
                return r.status, r.read()
        except urllib.error.HTTPError as e:
            return e.code, e.read()
        except OSError:
            time.sleep(0.1)
    raise AssertionError("the sample did not start")


def test_the_numbers_and_names_are_the_real_ones():
    assert f"'{public_api.PER_MIN} a minute'" in TEXT and f"'{public_api.MAX_BODY // 1024} KB'" in PAGE
    assert f"'1 to {pipeline.MAX_ITEMS} products'" in TEXT and f"up to {pipeline.MAX_QTY:,}" in TEXT and f"[t(S.l3), '{pipeline.MAX_ITEMS}']" in PAGE
    assert ", ".join(mcp.SUPPORTED) in PAGE and all(f"<C>{x['name']}</C>" in PAGE for x in [*mcp.TOOLS, mcp.LIST])
    assert ai_connect.ACCESS_SECONDS == 3600 and f"{ai_connect.REFRESH_DAYS} days" in TEXT
    assert outbound.MAX_FAILURES == 20 and "[t(S.l6), '20']" in PAGE and "After 20 failures" in TEXT
    for event in ("job.created", "job.done", "payment.recorded", "delivery.signed"):
        assert f"'{event}'" in outbound.EVENTS and f"<C>{event}</C>" in PAGE
    fields = set(public_api.PriceIn.model_fields) | {"items[]." + f for f in public_api.PriceItem.model_fields}
    assert all(f"['{f}'," in PAGE for f in fields)


def test_every_text_is_in_four_languages():
    rows = re.findall(r"\bx\(((?:'(?:[^'\\]|\\.)*'(?:, )?)+)\)", TEXT)
    assert len(rows) > 150
    for r in rows:
        four = re.findall(r"'((?:[^'\\]|\\.)*)'", r)
        assert len(four) == 4 and all(four), r[:80]


def test_the_python_signature_check_agrees_with_the_sender():
    space, body = {}, b'{"event": "job.done"}'
    exec(sample("PY"), space)
    good = "sha256=" + hmac.new(b"made-up", body, hashlib.sha256).hexdigest()
    assert space["is_from_laris"]("made-up", body, good) and not space["is_from_laris"]("other", body, good)


def test_the_receiver_keeps_signed_events_once(tmp_path):
    (tmp_path / "events.py").write_text(sample("RECEIVER"), encoding="utf-8")
    p, secret = port(), "made-up"
    run = subprocess.Popen([sys.executable, "events.py"], cwd=tmp_path, env={**os.environ, "LARIS_SECRET": secret, "PORT": str(p)}, stderr=subprocess.DEVNULL)
    try:
        body = b'{"event": "payment.recorded", "id": "1", "ref": "A", "at": "2026-12-25T00:00:00+00:00"}'
        sign = "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
        url = f"http://127.0.0.1:{p}/"
        assert call(url, body, {"X-Laris-Signature": "sha256=0"})[0] == 401
        assert [call(url, body, {"X-Laris-Signature": sign})[0] for _ in range(2)] == [204, 204]
        lines = (tmp_path / "events.jsonl").read_text().splitlines()
        assert len(lines) == 1 and json.loads(lines[0])["ref"] == "A"
    finally:
        run.kill()
        run.wait()


@pytest.mark.skipif(not shutil.which("node"), reason="needs Node.js")
def test_the_price_server_gives_a_total_or_says_ask(tmp_path):
    asked = []

    class Laris(BaseHTTPRequestHandler):
        def do_POST(self):
            asked.append((self.path, self.headers["X-API-Key"], json.loads(self.rfile.read(int(self.headers["Content-Length"])))))
            review = ["signboard_60x30"] if asked[-1][2]["items"][0]["qty"] > 100 else []
            out = json.dumps({"total": "170.00", "needs_review": review}).encode()
            self.send_response(200)
            self.end_headers()
            self.wfile.write(out)

        def log_message(self, *a):
            pass

    fake = HTTPServer(("127.0.0.1", 0), Laris)
    threading.Thread(target=fake.serve_forever, daemon=True).start()
    (tmp_path / "price.mjs").write_text(sample("PRICE_SERVER", f"http://127.0.0.1:{fake.server_port}"), encoding="utf-8")
    p = port()
    run = subprocess.Popen([shutil.which("node"), "price.mjs"], cwd=tmp_path, env={**os.environ, "LARIS_API_KEY": "lar_test", "PORT": str(p)})
    try:
        ask = lambda q: json.loads(call(f"http://127.0.0.1:{p}/?{q}")[1])
        assert ask("product=signboard_60x30&qty=2") == {"total": "170.00"}
        assert asked == [("/api/v1/quote-price", "lar_test", {"items": [{"recipe_key": "signboard_60x30", "qty": 2}]})]
        assert ask("product=signboard_60x30&qty=200") == {"ask": True}  # a person must price it
        n = len(asked)
        assert ask("product=secret_item&qty=1") == ask("product=signboard_60x30&qty=x") == {"ask": True} and len(asked) == n
    finally:
        run.kill()
        run.wait()
        fake.shutdown()


def test_the_two_copies_of_the_site_menu_agree_and_support_leads_to_the_rest():
    from src import privacypage, sitepage
    chrome, support = ((WEB / n).read_text(encoding="utf-8") for n in ("SiteChrome.tsx", "Support.tsx"))
    nav = re.findall(r"href: '([^']+)' \}", chrome.split("SITE_NAV", 1)[1].split("].filter", 1)[0])
    server = [h.removeprefix("/") if h.startswith("/#") else h for h, _ in sitepage.NAV]
    assert nav == server and not {"#/developers", "/privacy"} & set(nav)
    foot = re.findall(r"\['([#/][^']+)', ", chrome.split("const FOOT", 1)[1].split("] as [", 1)[0])
    assert foot + ["#/login"] == [h.removeprefix("/") if h.startswith("/#") else h for h, _ in sitepage.FOOT]
    for href in ("#/developers/start", *sitepage.PAPERS):  # what left the menu has its own part on the Support page
        assert f"['{href}'," in support, href
    for page in (privacypage.privacy("x.test"), privacypage.terms("x.test"), privacypage.deletion()):
        assert 'href="/#/support" aria-current="true"' in page and 'href="/#/support?at=legal"' in page
