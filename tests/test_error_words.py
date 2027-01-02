"""Every error message a person can meet has Malay, Chinese and Tamil, and the server answers in the language that asked."""
import ast
import re
from pathlib import Path

from fastapi.testclient import TestClient

from src import error_words
from src.error_words import say

SRC = Path(__file__).parent.parent / "src"
# For the programmer who calls the API, or the person who sets up the server. They stay in English on purpose.
TECHNICAL = re.compile(r"X-User|X-Role|P-256|public key|Ed25519|STORE_DOMAIN|SECRET_KEY first|does not match the request \(|whsec_|or 'me'|at most 5 webhooks|not JSON|\{x, y, r\}|ISO 3166|variant is|must be one of"
                       r"|comma-separated|secret token|invalid signature|two-letter codes|messages is required|bearer token|invalid API key|cannot be null|party_id is not one|role_id or role|idempotency_key|one of \{\}"
                       r"|recipe_key|unparseable|recommended or community|vision not configured|base64|push address|does not verify|^\{\} \(\{\}\)$|^\{\}: \{\}$|Content-Length|^too many ")


def _texts(n):
    if isinstance(n, ast.IfExp):
        return _texts(n.body) + _texts(n.orelse)
    if isinstance(n, ast.Constant) and isinstance(n.value, str):
        return [n.value]
    if isinstance(n, ast.JoinedStr):
        return ["".join(v.value if isinstance(v, ast.Constant) else "{}" for v in n.values)]
    return []


def _raised():
    for f in SRC.rglob("*.py"):
        for n in ast.walk(ast.parse(f.read_text(encoding="utf-8"))):
            if isinstance(n, ast.Call):
                name = getattr(n.func, "id", getattr(n.func, "attr", ""))
                at = {"ApiError": 2, "_err": 2, "throttle": 3}.get(name)
                if at is not None and len(n.args) > at:
                    yield from ((f"{f.name}:{n.lineno}", t) for t in _texts(n.args[at]))


def test_every_message_has_the_other_languages():
    whole, _ = error_words._table()
    missing = [(at, t) for at, t in _raised() if t and not TECHNICAL.search(t) and t not in whole and say(t.replace("{}", "7"), "ms") == t.replace("{}", "7")]
    assert not missing, missing


def test_the_list_is_whole():
    lines = (SRC / "error_words.tsv").read_text(encoding="utf-8").splitlines()
    assert lines[0] == "en\tms\tzh\tta"
    assert all(len(x.split("\t")) == 4 and all(x.split("\t")) for x in lines), "four filled columns"
    assert len({x.split("\t")[0] for x in lines}) == len(lines), "each message once"
    for x in lines[1:]:
        en, ms, zh, ta = x.split("\t")
        some = [f"v{i}" for i in range(en.count("{}"))]
        for t in (ms, zh, ta):
            t.format(*some)  # no value asked for that the English does not have
        assert re.search(r"[一-鿿]", zh) or "{}" in en, zh
        assert re.search(r"[\u0b80-\u0bff]", ta) or "{}" in en, ta


def test_values_and_inner_reasons():
    assert say("customer not found", "ms") == "pelanggan tidak ditemui"
    assert say("customer not found", "en") == "customer not found"
    assert say("customer not found", "ta") == "வாடிக்கையாளர் கிடைக்கவில்லை"
    assert say("quote is sent; approve it first", "ms") == "sebut harga itu dihantar; luluskannya dahulu"
    assert say("line 2: only 5 still to come, not 9", "zh") == "第 2 行：只剩 5 未到，不是 9"
    assert say("Your business: postcode is missing; The customer: city is missing", "ms") == "Perniagaan anda: poskod belum diisi; Pelanggan: bandar belum diisi"
    assert say("body: Field required", "zh") == "body: 必填"
    assert say("something nobody translated", "ms") == "something nobody translated"
    assert say("could not read {odd} braces", "zh") == "could not read {odd} braces"


def test_the_server_answers_in_the_language_that_asked():
    from src.app import app
    c = TestClient(app)
    for lang, want in (("ms", "Tidak ditemui"), ("zh", "未找到"), ("ta", "கிடைக்கவில்லை"), ("en", "Not Found"), ("", "Not Found")):
        r = c.get("/api/nothing-here", headers={"Accept-Language": lang})
        assert r.json()["error"]["message"] == want and r.json()["error"]["code"] == "not_found"


def test_a_comparison_of_supplier_quotes_is_explained_in_the_reader_s_language():
    from src import buyside
    q = lambda n, total, days, rel=0: {"supplier": n, "total": total, "lead_days": days, "on_time_pct": rel}  # noqa: E731
    out = buyside.compare_quotes([q("A", "10", 5, 92), q("B", "10", 5), q("C", "12", 4), q("D", "13", 9)])
    bits = [b for x in out["quotes"] for b in x["why"].split(", ")] + [out["note"]]
    assert len(bits) == 9 and all(say(b, lang) != b for b in bits for lang in ("ms", "zh", "ta")), bits


def test_another_service_down_is_a_503():
    """A 502 or 504 of ours never reaches anybody: Cloudflare shows its own page, and the apps say that LARIS is not there."""
    import pathlib
    import re
    bad = [str(f) for f in pathlib.Path("src").rglob("*.py") if re.search(r"(ApiError|HTTPException|status_code=)\(?\s*50[24]\b", f.read_text(encoding="utf-8"))]
    assert not bad
