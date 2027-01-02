"""LARIS Cloud keeps encrypted backup copies of own servers (src/api/cloud.py, src/bucket.py, enterprise/backups.py). The storage is a small S3 on this computer that checks sizes."""
import gzip
import importlib.util
import io
import threading
import urllib.error
import urllib.request
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest

from src import bucket, license as lic
from support.fixtures import env, pg_url  # noqa: F401
from test_license import on, token  # noqa: F401

spec = importlib.util.spec_from_file_location("wb_cloud", Path(__file__).parent.parent / "enterprise/backups.py")
wb = importlib.util.module_from_spec(spec)
spec.loader.exec_module(wb)
A, B = "a" * 12, "b" * 12


def test_the_links_are_signed_as_amazon_describes_it():
    """The worked example in "Authenticating Requests: Using Query Parameters" of the Amazon S3 documentation."""
    url = bucket.sign("GET", "https://examplebucket.s3.amazonaws.com/test.txt", "AKIAIOSFODNN7EXAMPLE", "wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY", "us-east-1", datetime(2013, 5, 24, tzinfo=timezone.utc), 86400)
    assert url.endswith("X-Amz-Signature=aeeed9bbccd4d02ee5c0109b86d86835f995330da4c265957d157751f604d404")


@pytest.fixture
def s3(monkeypatch):
    kept = {}

    class S3(BaseHTTPRequestHandler):
        def _go(self, code, body=b""):
            self.send_response(code)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _ok(self):
            """The same signature again, for what really arrived."""
            u, q = urlsplit(self.path), {k: v[0] for k, v in parse_qs(urlsplit(self.path).query).items()}
            extra = {k: self.headers[k] for k in q["X-Amz-SignedHeaders"].split(";") if k != "host"}
            mine = bucket.sign(self.command, f"http://{self.headers['Host']}{u.path}", "id", "secret", "auto", datetime.strptime(q["X-Amz-Date"], "%Y%m%dT%H%M%SZ"), int(q["X-Amz-Expires"]),
                               {k: v for k, v in q.items() if not k.startswith("X-Amz-")}, extra)
            return mine.rsplit("=", 1)[1] == q["X-Amz-Signature"]

        def do_PUT(self):
            data = self.rfile.read(int(self.headers["Content-Length"]))
            if not self._ok():
                return self._go(403)
            kept[urlsplit(self.path).path.removeprefix("/shop/")] = data
            self._go(200)

        def do_GET(self):
            u = urlsplit(self.path)
            if not self._ok():
                return self._go(403)
            if u.path == "/shop":
                q = parse_qs(u.query)
                names = sorted(n for n in kept if n.startswith(q["prefix"][0]) and n > q.get("continuation-token", [""])[0])
                more = f"<NextContinuationToken>{names[1]}</NextContinuationToken>" if len(names) > 2 else ""  # two a page
                return self._go(200, ('<ListBucketResult xmlns="http://s3.amazonaws.com/doc/2006-03-01/">' + more + "".join(f"<Contents><Key>{n}</Key><Size>{len(kept[n])}</Size></Contents>" for n in names[:2])
                                      + "</ListBucketResult>").encode())
            self._go(200, kept[u.path.removeprefix("/shop/")])

        def do_DELETE(self):
            self._go(204 if self._ok() and kept.pop(urlsplit(self.path).path.removeprefix("/shop/"), None) is not None else 403)

        def log_message(self, *a):
            pass

    srv = ThreadingHTTPServer(("127.0.0.1", 0), S3)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    for k, v in {"ENDPOINT": f"http://127.0.0.1:{srv.server_port}", "BUCKET": "shop", "KEY_ID": "id", "SECRET": "secret", "GB": str(1000 / 1024 ** 3)}.items():
        monkeypatch.setenv(f"CLOUD_BACKUP_{k}", v)
    monkeypatch.setenv("LARIS_CLOUD", "1")
    yield kept
    srv.shutdown()


def ask(e, tok, method, path="", **kw):
    return e.c.request(method, "/api/cloud/backups" + path, headers={"Authorization": f"Bearer {tok}"}, **kw)


def put(url, data):
    try:
        return urllib.request.urlopen(urllib.request.Request(url, data, method="PUT")).status
    except urllib.error.HTTPError as e:
        return e.code


def test_a_licence_keeps_its_own_copies_up_to_the_limit(env, on, s3, monkeypatch):
    e, tok, n = env, token("ali@shop.test", plan="enterprise"), "laris-20261226-030000.sql.gz.enc"
    assert e.c.get("/api/cloud/backups").status_code == 401
    r = ask(e, tok, "POST", json={"box": A, "name": n, "size": 600})
    assert put(r.json()["url"], b"x" * 601) == 403 and put(r.json()["url"], b"x" * 600) == 200  # one file of one size
    j = ask(e, tok, "GET").json()
    assert (j["limit"], j["used"], j["files"]) == (1000, 600, [{"box": A, "name": n, "size": 600}])
    assert "ali" not in "".join(s3) and "shop.test" not in "".join(s3)
    assert ask(e, tok, "POST", json={"box": A, "name": n.replace("03", "04"), "size": 500}).json()["error"]["code"] == "cloud_full"
    assert ask(e, tok, "POST", json={"box": A, "name": n, "size": 900}).status_code == 200  # the same copy again takes the place of the first
    for bad in ({"box": "../x", "name": n}, {"box": A, "name": "../../etc"}, {"box": A, "name": n, "size": 0}):
        assert ask(e, tok, "POST", json={"size": 5, **bad}).status_code == 422
    again = token("ali@shop.test", plan="enterprise")  # a renewal: another number, the same address
    assert ask(e, again, "GET").json()["used"] == 600
    e.sql("update users set email='ali@new.test', email_verified_at=now(), past_emails='{ali@shop.test,ali@two.test}' where id=%s", (e.owner,))
    for mail in ("ali@new.test", "ali@two.test", "ali@shop.test"):  # the owner changed address: keys for the new one, and one in between, open the same copies
        assert ask(e, token(mail, plan="enterprise"), "GET").json()["used"] == 600
    other = token("siti@shop.test", plan="enterprise")
    assert ask(e, other, "GET").json()["files"] == [] and urllib.request.urlopen(ask(e, tok, "GET", f"/{A}/{n}").json()["url"]).read() == b"x" * 600
    with pytest.raises(Exception):
        urllib.request.urlopen(ask(e, other, "GET", f"/{A}/{n}").json()["url"])
    old = token("ali@shop.test", plan="enterprise", days=1, now=1000)  # ended: nothing new, but what is there stays reachable
    assert ask(e, old, "POST", json={"box": A, "name": n, "size": 5}).status_code == 402 and ask(e, old, "GET", f"/{A}/{n}").status_code == 200
    assert ask(e, token("ali@shop.test"), "POST", json={"box": A, "name": n, "size": 5}).json()["error"]["code"] == "not_own_server"
    assert ask(e, tok, "DELETE", f"/{A}/{n}").status_code == 200 and not s3
    monkeypatch.delenv("CLOUD_BACKUP_SECRET")
    assert ask(e, tok, "GET").json()["error"]["code"] == "backups_off"


def test_an_own_server_sends_makes_room_and_gets_its_copy_back(env, on, s3, monkeypatch, tmp_path, capsys):
    e, real, tok, size = env, urllib.request.urlopen, token("ali@shop.test", plan="enterprise"), [300]

    class Pg:
        def sql(self, q, database=""):
            return tok if "license_token" in q else ""

    def through(q, timeout=None):  # the calls to the gateway go to the app of this test, the files to the storage above
        if isinstance(q, str) or "/api/cloud/" not in q.full_url:
            return real(q, timeout=timeout)
        assert q.full_url.startswith("https://gate.test/")
        r = e.c.request(q.get_method(), q.full_url.removeprefix("https://gate.test"), content=q.data, headers=dict(q.header_items()))
        if r.status_code >= 400:
            raise urllib.error.HTTPError(q.full_url, r.status_code, "", {}, io.BytesIO(r.content))
        return io.BytesIO(r.content)

    def shop(name):
        (tmp_path / name / "b").mkdir(parents=True)
        (tmp_path / name / ".env").write_text("LARIS_CLOUD_URL='https://gate.test'\n")
        return wb.Places(Pg(), tmp_path / name / "b", tmp_path / name / "c", settings=tmp_path / name / ".env")
    monkeypatch.setattr(wb.urllib.request, "urlopen", through)
    made = []

    def dump(pg, out):
        made.append(gzip.compress(b"CREATE TABLE a (b text);\n"))
        out.write_bytes(made[-1] + b"\0" * (size[0] - len(made[-1])))
        return out
    monkeypatch.setattr(wb, "dump", dump)
    b = shop("one")

    class Now(datetime):
        @classmethod
        def now(cls, tz=None):
            return cls.at
    Now.at = datetime(2026, 12, 1, 3)
    monkeypatch.setattr(wb, "datetime", Now)
    assert wb.cli(b, ["add", "cloud"]) == 0 and b.find("cloud1")["name"] == "LARIS Cloud"
    with pytest.raises(wb.Problem, match="already"):
        b.add("cloud", "", "")
    for d in range(2, 7):  # 320 bytes each, 1,000 in all: the oldest go
        Now.at = datetime(2026, 12, d, 3)
        assert b.run(["cloud1"])[0][1] is None
    assert [n.split('/')[-1][:21] for n in sorted(s3)] == [f"laris-2026120{d}-030000" for d in (4, 5, 6)] and b"CREATE TABLE" not in b"".join(s3.values())
    seen = next(x for x in b.overview() if x["id"] == "cloud1")
    assert (seen["copies"], seen["limit"], seen["bytes"]) == (3, 1000, sum(map(len, s3.values())))
    size[0], Now.at = 900, datetime(2026, 12, 7, 3)  # too big beside the newest good one: that one stays, and the reason is said
    why = b.run(["cloud1"])[0][1]
    assert "no room" in why and "photos" in why and [n.split('/')[-1][:21] for n in s3] == ["laris-20261206-030000"]
    size[0] = 300
    # a new computer: with the old backup.key it finds the copy, without it it is told that there is one
    new = shop("two")
    capsys.readouterr()
    assert wb.cli(new, ["add", "cloud"]) == 0 and "also holds 1 copy made with another backup key" in capsys.readouterr().out
    third = shop("three")
    third.config.mkdir()
    third.key.write_bytes(b.key.read_bytes())
    monkeypatch.setattr(wb, "check_dump", lambda f: None)
    third.save([*third.load(), {**b.find("cloud1")}])
    got = third.get(third.find("cloud1"))
    assert got[0].name == "laris-from-cloud1-20261206-030000.sql.gz" and got[0].read_bytes().rstrip(b"\0") in [m.rstrip(b"\0") for m in made]
    tok = ""
    with pytest.raises(wb.Problem, match="Licence page"):
        b.names(b.find("cloud1"))
