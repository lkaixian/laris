"""The developer pages (web/src/developers) say what the server really does, and the samples on them run."""
import hashlib
import hmac
import importlib.util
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
from src.api import ai_commands, ai_connect, mcp, public_api, read_api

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
    for event in ("enquiry.created", "job.created", "job.done", "payment.recorded", "delivery.signed"):
        assert f"'{event}'" in outbound.EVENTS and f"<C>{event}</C>" in PAGE
    assert f"Up to {ai_commands.MOST} ready-made jobs" in TEXT and "50 records, or up to 200 with limit" in TEXT


def calls(host="") -> list[dict]:
    """Every call in developers/api.ts, with its samples as a reader copies them."""
    out = subprocess.run([shutil.which("node"), "--input-type=module", "-e", f"""import {{ APIS, errorBody, request }} from {json.dumps((WEB / 'developers/api.ts').as_uri())}
console.log(JSON.stringify(APIS.map(a => ({{ ...a, sample: request({json.dumps(host)}, a), errors: a.bad.map(errorBody) }}))))"""], capture_output=True, text=True, encoding="utf-8", timeout=30)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


@pytest.mark.skipif(not shutil.which("node"), reason="needs Node.js")
def test_each_call_has_a_page_with_its_real_parameters_and_working_samples(tmp_path):
    routes = {x.path: x for x in [*read_api.r.routes, *public_api.r.routes] if x.path.startswith("/api/v1/") and x.path != "/api/v1/openapi.json"}
    asked = []

    class Laris(BaseHTTPRequestHandler):
        def do_GET(self):
            body = self.rfile.read(int(self.headers["Content-Length"])) if self.command == "POST" else b""
            asked.append((self.command, self.path, self.headers["X-API-Key"], json.loads(body or "null")))
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b'{"hello": 1}')
        do_POST = do_GET

        def log_message(self, *a):
            pass

    fake = HTTPServer(("127.0.0.1", 0), Laris)
    threading.Thread(target=fake.serve_forever, daemon=True).start()
    try:
        all_ = calls(f"http://127.0.0.1:{fake.server_port}")
        assert {a["path"] for a in all_} == set(routes)
        for a in all_:
            route = routes[a["path"]]
            assert route.methods == {a["how"]} and [q[0] for q in a.get("query", [])] == [q.name for q in route.dependant.query_params], a["id"]
            if a.get("body"):
                assert {f[0] for f in a["body"]} == set(public_api.PriceIn.model_fields) | {"items[]." + f for f in public_api.PriceItem.model_fields}
            (tmp_path / "a.mjs").write_text(a["sample"]["Node.js"], encoding="utf-8")
            (tmp_path / "a.py").write_text(a["sample"]["Python"], encoding="utf-8")
            runs = [[shutil.which("node"), "a.mjs"]] + ([[sys.executable, "a.py"]] if importlib.util.find_spec("requests") else [])
            query = "&".join(f"{k}={v}" for k, v in a.get("ask", {}).items())
            for run in runs:
                asked.clear()
                out = subprocess.run(run, cwd=tmp_path, env={**os.environ, "LARIS_API_KEY": "lar_test"}, capture_output=True, text=True, timeout=30)
                assert out.returncode == 0 and "hello" in out.stdout, out.stderr
                assert asked == [(a["how"], a["path"] + ("?" + query if query else ""), "lar_test", a.get("send"))]
            assert a["path"] in a["sample"]["curl"] and query in a["sample"]["curl"] and ("-X POST" in a["sample"]["curl"]) == (a["how"] == "POST")
    finally:
        fake.shutdown()


def test_every_text_is_in_four_languages():
    rows = re.findall(r"\bx\(((?:'(?:[^'\\]|\\.)*'(?:, )?)+)\)", TEXT)
    assert len(rows) > 220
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
    bare = lambda h: h.removeprefix("/") if h.startswith("/#") else h  # noqa: E731
    for name, there in (("const BAR", sitepage.NAV), ("const OWN_BAR", sitepage.OWN_NAV)):
        assert re.findall(r"href: '([^']+)' \}", chrome.split(name, 1)[1].split("\n]", 1)[0]) == [bare(h) for h, _ in there]
    assert len(sitepage.NAV) == 5
    for name, there in (("PRODUCTS: ", sitepage.PRODUCTS), ("COMMUNITY: ", sitepage.COMMUNITY)):  # the two panels: the same places, names and lines
        tiles = re.findall(r"to: '([^']+)', name: (?:\{ en: '([^']+)'.*?|C\.status), line: \{ en: '([^']+)'", chrome.split(name, 1)[1].split("\n]", 1)[0])
        assert tiles == [(bare(h), "" if h == "/status" else n, x) for h, n, x, _ in there], name
    assert len(sitepage.PRODUCTS) == 8 and len(sitepage.COMMUNITY) == 6
    foot = chrome.split("const FOOT", 1)[1].split("\n]\n", 1)[0]
    assert re.findall(r"\n    \['([^']+)', ", foot) == [h.removeprefix("/") if h.startswith("/#") else h for _, links in sitepage.FOOT for h, _ in links]
    assert re.findall(r"\n  \[\{ en: '([^']+)'", foot) == [t for t, _ in sitepage.FOOT] and f"SALES = '{sitepage.SALES}'" in (WEB / "ContactUs.tsx").read_text(encoding="utf-8")
    for href in ("#/developers/start", *sitepage.PAPERS):  # what left the menu has its own part on the Support page
        assert f"['{href}'," in support, href
    for page in (privacypage.privacy("x.test"), privacypage.terms("x.test"), privacypage.deletion()):
        assert '<button type="button" class="sc-link" aria-expanded="false" aria-controls="sc-Community" aria-current="true">' in page and 'href="/#/support?at=legal"' in page


def test_the_samples_walk_through_every_page_of_a_list(tmp_path):
    asked = []

    class Laris(BaseHTTPRequestHandler):
        def do_GET(self):
            asked.append((self.path, self.headers["X-API-Key"]))
            last = "cursor=two" in self.path
            self.send_response(200)
            self.end_headers()
            self.wfile.write(json.dumps({"orders": [{"order_no": "B" if last else "A", "due_on": None, "balance": "1.00"}], "next": None if last else "two"}).encode())

        def log_message(self, *a):
            pass

    fake = HTTPServer(("127.0.0.1", 0), Laris)
    threading.Thread(target=fake.serve_forever, daemon=True).start()
    lists = CODE[CODE.index("export const LISTS"):]
    code = {lang: re.search(rf"  '?{re.escape(lang)}'?: `((?:[^`\\]|\\.)*)`", lists, re.S)[1].replace("${host}", f"http://127.0.0.1:{fake.server_port}") for lang in ("Python", "Node.js")}
    (tmp_path / "a.py").write_text(code["Python"], encoding="utf-8")
    (tmp_path / "a.mjs").write_text(code["Node.js"], encoding="utf-8")
    runs = [[shutil.which("node"), "a.mjs"]] if shutil.which("node") else []
    if importlib.util.find_spec("requests"):
        runs.append([sys.executable, "a.py"])
    try:
        for run in runs:
            asked.clear()
            out = subprocess.run(run, cwd=tmp_path, env={**os.environ, "LARIS_API_KEY": "lar_test"}, capture_output=True, text=True, timeout=30)
            assert [x.split()[0] for x in out.stdout.splitlines()] == ["A", "B"], out.stderr
            assert len(asked) == 2 and all("status=todo" in p and k == "lar_test" for p, k in asked)
    finally:
        fake.shutdown()


def test_the_n8n_workflows_hold_no_secret_and_check_the_signature():
    files = sorted((WEB.parent / "public/n8n").glob("*.json"))
    assert {f.stem for f in files} == set(re.findall(r"'(laris-[a-z-]+)'\]", PAGE)) and len(files) == 3
    for f in files:
        flow = json.loads(f.read_text(encoding="utf-8"))
        nodes = {n["name"]: n for n in flow["nodes"]}
        assert not any("credentials" in n for n in nodes.values()) and "pinData" not in flow
        ends = {to["node"] for kinds in flow["connections"].values() for outs in kinds.values() for out in outs for to in out}
        assert ends | set(flow["connections"]) == set(nodes) - {"Read me first"}  # every node is joined to another
        if "LARIS records" in nodes:
            assert nodes["LARIS records"]["parameters"]["endpointUrl"].endswith("/api/mcp")
            continue
        assert nodes["LARIS"]["parameters"]["options"] == {"rawBody": True}
        signed, event = nodes["Really from LARIS, and the right event"]["parameters"]["conditions"]["conditions"]
        assert "x-laris-signature" in signed["rightValue"] and f"'{event['rightValue']}'" in outbound.EVENTS


def test_the_product_pages_show_real_looks_pictures_and_links():
    from src.shop_design import DESIGNS
    text, page = ((WEB / n).read_text(encoding="utf-8") for n in ("productText.ts", "Product.tsx"))
    looks = re.findall(r"\{ id: '(\w+)', name: x\('([^']+)'.*?bg: '(#\w+)', ink: '(#\w+)', go: '(#\w+)'", text)
    want = json.dumps(DESIGNS, ensure_ascii=False)
    assert [k[0] for k in looks] == re.findall(r'"id": "(\w+)"', want) and len(looks) == 7
    assert all(v in want for k in looks for v in k)
    pics = {*re.findall(r"pic: '([\w-]+)'", text), *re.findall(r'name="([a-z-]+)"', page.split("function Web", 1)[1]), "owner", "staff"}
    pics = {p for p in pics if not p.startswith("pr-")}  # names of choices, not of pictures
    assert len(pics) > 15 and not [p for p in pics if not (WEB.parent / f"public/shots/product-{p}.webp").exists()]
    guides = set(re.findall(r"\bart\('([\w-]+)'", (WEB / "help/support.ts").read_text(encoding="utf-8")))
    links = set(re.findall(r"#/support/([\w-]+)", text + page))
    assert links and links <= guides, links - guides
    menu = (WEB / "SiteChrome.tsx").read_text(encoding="utf-8")
    ids = re.findall(r"^  (\w+): \{\n    name:", text.replace("\r", "").split("PAGES", 1)[1], re.M)
    assert re.findall(r"#/product/(\w+)", menu) == ids and len(ids) == 7
