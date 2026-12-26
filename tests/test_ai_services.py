"""The owner's own list of AI services: the order, the next one when one fails, limits, warnings, and the command that edits the list (scripts/ai.py)."""
import base64
import importlib.util
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest
from support.fixtures import env, pg_url  # noqa: F401

from src import ai_services as ai, ilmu, vision

spec = importlib.util.spec_from_file_location("ai_cli", Path(__file__).parent.parent / "scripts" / "ai.py")
cli = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cli)


@pytest.fixture
def shop(monkeypatch):
    """Two AI services on this computer; what each says can be changed, what each was asked is kept."""
    said = {"a": 200, "b": 200}
    asked = []

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def reply(self, code, body):
            out = json.dumps(body).encode()
            self.send_response(code)
            self.send_header("Content-Length", str(len(out)))
            self.end_headers()
            self.wfile.write(out)

        def do_GET(self):
            self.reply(200, {"data": [{"id": "small"}, {"id": "eyes"}]})

        def do_POST(self):
            who, raw = self.path.split("/")[1], self.rfile.read(int(self.headers["Content-Length"]))
            voice = self.path.endswith("transcriptions")
            body = {} if voice else json.loads(raw)
            asked.append((who, "voice" if voice else body["model"], self.headers.get("Authorization")))
            if said[who] != 200:
                return self.reply(said[who], {"error": "the question was: SECRET"})
            if "response_format" in body and said.get("plain"):
                return self.reply(400, {"error": "response_format"})
            if voice:
                return self.reply(200, {"text": f"heard by {who}"})
            photo = isinstance(body["messages"][-1]["content"], list)
            self.reply(200, {"choices": [{"message": {"content": json.dumps({"items": []} if photo else {"from": who})}}]})

    s = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{s.server_port}"
    one = lambda i, **k: {"id": i, "name": i.upper(), "url": f"{base}/{i}", "key": f"key-{i}", "text": "small", "photo": "", "voice": "", "on": True, "limit": 0, "warn": 0, **k}  # noqa: E731
    ai._seen.clear()
    monkeypatch.setattr(ai, "_save", lambda *a: None)
    monkeypatch.delenv("LARIS_VALUE", raising=False)
    use = lambda *x: monkeypatch.setenv("AI_SERVICES_KEYS", ai.pack(list(x)))  # noqa: E731
    use(one("a"), one("b"))
    yield type("Shop", (), {"said": said, "asked": asked, "base": base, "one": staticmethod(one), "env": staticmethod(use), "who": staticmethod(lambda: [x[0] for x in asked])})
    s.shutdown()
    s.server_close()
    ai._seen.clear()


def ask():
    return ilmu.extract_json("two banners", {"type": "object"})["from"]


def test_the_next_one_is_asked_and_the_broken_one_waits(shop):
    assert ask() == "a" and shop.asked == [("a", "small", "Bearer key-a")]
    shop.said["a"] = 500
    assert ask() == "b" and shop.who() == ["a", "a", "b"]
    assert ask() == "b" and shop.who() == ["a", "a", "b", "b"]  # for some minutes nobody waits for it
    assert [(x["used"], x["failed"], x["error"]) for x in ai.report()] == [(2, 1, "it answered with error 500"), (2, 0, None)]
    assert ai.warnings() == ["A did not work the last time: it answered with error 500."]
    shop.said["b"] = 401  # both are out: the one that failed is tried all the same
    with pytest.raises(ilmu.IlmuError):
        ask()
    assert shop.who()[-2:] == ["b", "a"] and "refused the key" in ai.warnings()[-1] and "SECRET" not in str(ai.report())
    shop.said["a"] = 200
    assert ask() in "ab" and not [x for x in ai.report() if x["id"] == "a" and x["error"]]


def test_limits_and_warnings_are_the_owners(shop):
    shop.env(shop.one("a", limit=2), shop.one("b", warn=1, limit=3))
    assert [ask() for _ in range(5)] == ["a", "a", "b", "b", "b"]
    assert ai.warnings() == ["A has reached its limit of 2 calls this month.", "B has reached its limit of 3 calls this month.", "No AI service is left for messages."]
    with pytest.raises(ilmu.IlmuError, match="monthly limit"):
        ask()
    shop.env(shop.one("a", on=False), shop.one("b", warn=1))
    assert ask() == "b" and ai.warnings() == ["B was asked 4 times this month; you wanted to know from 1."]


def test_each_kind_has_its_own_model_and_service(shop):
    shop.env(shop.one("a", text="", photo="eyes"), shop.one("b", voice="ears", key=""))
    assert ask() == "b" and vision.describe_listing(cli.picture(), "image/jpeg") == [] and ilmu.transcribe(b"x") == "heard by b"
    assert shop.asked == [("b", "small", None), ("a", "eyes", "Bearer key-a"), ("b", "voice", None)]
    shop.said["plain"] = True  # a local service that does not know response_format
    assert ask() == "b"
    shop.env(shop.one("a"))
    with pytest.raises(vision.VisionError, match="not configured"):
        vision.describe_listing(cli.picture(), "image/jpeg")
    assert vision.missing_env()


def test_the_older_settings_still_work(monkeypatch):
    for n in ("AI_SERVICES_KEYS", "ILMU_BASE_URL", "ILMU_API_KEY", "ILMU_MODEL", "RUNPOD_VISION_URL", "RUNPOD_API_KEY", "ILMU_VISION_MODEL"):
        monkeypatch.delenv(n, raising=False)
    assert ai.listed() == [] and vision.missing_env()
    monkeypatch.setenv("ILMU_API_KEY", "k")
    [x] = ai.listed()
    assert (x["url"], x["text"], x["photo"], x["voice"]) == (ai.ILMU, "ilmu-mini-v3.3", "ilmu-vision-v1.3", "ilmu-asr-v4.2") and not vision.missing_env()
    monkeypatch.setenv("RUNPOD_VISION_URL", "https://gpu.test/v1")
    monkeypatch.setenv("RUNPOD_API_KEY", "r")
    a, b = ai.listed()
    assert not a["photo"] and (b["url"], b["key"], b["photo"]) == ("https://gpu.test/v1", "r", vision.DEFAULT_MODEL)


def run(capsys, monkeypatch, *words, key="", good=True):
    """The command as the tools run it: its words, and the list it wants saved, which is then in use."""
    monkeypatch.setenv("LARIS_VALUE", key)
    count, was = ai.count, ai.os.environ.get("AI_SERVICES_KEYS", "")
    code = cli.main(list(words))
    ai.count = count
    monkeypatch.setenv("AI_SERVICES_KEYS", was)
    out = capsys.readouterr().out
    assert (code == 0) == good, out
    lines = out.strip().splitlines()
    if lines and lines[-1].startswith("SAVE="):
        monkeypatch.setenv("AI_SERVICES_KEYS", lines[-1][5:])
        assert key not in "\n".join(lines[:-1]) or not key
        return "\n".join(lines[:-1])
    assert not key or key not in out
    return out


def test_the_command_edits_the_list(shop, monkeypatch, capsys):
    monkeypatch.setenv("AI_SERVICES_KEYS", "")
    monkeypatch.delenv("ILMU_API_KEY", raising=False)
    monkeypatch.delenv("RUNPOD_API_KEY", raising=False)
    go = lambda *w, **k: run(capsys, monkeypatch, *w, **k)  # noqa: E731
    assert "No AI service is set up" in go()
    assert "This service has: eyes, small." in go("add", "Mine", "--url", shop.base + "/a", good=False)
    assert "small" in go("models", shop.base + "/a")
    assert "number 1" in go("add", "Mine", "--url", shop.base + "/a/chat/completions", "--text", "small", "--limit", "9", key="secret-1")
    assert shop.asked[-1] == ("a", "small", "Bearer secret-1")
    shop.said["b"] = 401
    assert "it refused the key" in go("add", "Two", "--url", shop.base + "/b", "--text", "small", "--photo", "eyes", key="bad", good=False)
    assert len(ai.listed()) == 1
    shop.said["b"] = 200
    go("add", "Two", "--url", shop.base + "/b", "--text", "small", "--photo", "eyes", key="secret-2")
    go("change", "two", "--move", "up", "--warn", "5", "--name", "Kedai AI 明")
    go("change", "Mine", "--off")
    r = json.loads(go("--json"))["services"]
    assert [(x["name"], x["on"], x["limit"], x["warn"], x["photo"]) for x in r] == [("Kedai AI 明", True, 0, 5, "eyes"), ("Mine", False, 9, 0, "")] and "secret" not in str(r)
    n = len(shop.asked)
    go("change", "Mine", "--on", "--limit", "0")
    assert len(shop.asked) == n  # nothing about the connection changed: not asked again
    go("change", "Kedai AI 明", "--photo", "-")
    assert not ai.listed()[0]["photo"] and ai.listed()[0]["key"] == "secret-2"
    assert "messages: works (small)" in go("test")
    for wrong in (("add", "mine", "--url", shop.base, "--text", "x"), ("add", "A'b", "--url", shop.base), ("add", "X", "--url", "http://api.example.com/v1", "--text", "x"),
                  ("add", "X", "--url", "ftp://x", "--text", "x"), ("change", "Nobody", "--off"), ("change", "Mine", "--limit", "-1x"), ("cloud",)):
        before = ai.listed()
        monkeypatch.delenv("LARIS_CLOUD_URL", raising=False)
        assert "ERROR:" in go(*wrong, good=False) and ai.listed() == before
    go("remove", "Mine")
    assert [x["name"] for x in ai.listed()] == ["Kedai AI 明"]
    assert "'" not in ai.os.environ["AI_SERVICES_KEYS"] and base64.b64decode(ai.os.environ["AI_SERVICES_KEYS"])


def test_addresses():
    for good in ("https://api.openai.com/v1", "http://localhost:11434/v1", "http://192.168.1.20:1234/v1", "http://ai-pc:8000/v1", "http://127.0.0.1/v1"):
        assert ai.wrong_address(good) is None, good
    for bad in ("http://api.openai.com/v1", "http://8.8.8.8/v1", "localhost:11434", "https://u:p@x.test/v1", "https://x.test/v1?key=1", "https://x.test/v 1", "https://x.test:99999/v1", ""):
        assert ai.wrong_address(bad), bad


def test_the_counts_survive_a_restart(env, monkeypatch):  # noqa: F811
    monkeypatch.setenv("AI_SERVICES_KEYS", ai.pack([{"id": "mine", "name": "Mine", "url": "http://localhost:1/v1", "key": ai.LICENCE, "text": "m", "limit": 3}]))
    ai._seen.clear()
    ai._save("mine", "text", "")
    ai._save("mine", "text", "it refused the key")
    ai.refresh()
    assert ai.report()[0] | {"used": 2, "failed": 1, "error": "it refused the key"} == ai.report()[0]
    ai.refresh()
    assert ai.used("mine") == 2  # reading twice counts nothing twice
    ai.set_licence("LARIS1.x")
    assert ai.headers(ai.listed()[0])["Authorization"] == "Bearer LARIS1.x"
    ai._seen.clear()
    ai.set_licence("")


def test_the_notice_names_the_services_really_asked(shop):
    from src.api import ai_guide
    assert "A, B" in ai_guide._notice(ai_guide.AI_DISCLOSURE)["text"] and "hosted ILMU" not in ai_guide._notice(ai_guide.RAG_DISCLOSURE)["text"]
    shop.env()
    assert "now: none" in ai_guide._notice(ai_guide.AI_DISCLOSURE)["text"]
