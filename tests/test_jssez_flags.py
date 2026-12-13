"""JS-SEZ 2.0 switches: off answers 404 and the web app is told. CHATCHECK, VERIFY and COHORT are on unless =0; OPPORTUNITIES and FINPACK are off unless =1."""
from support.fixtures import env, pg_url  # noqa: F401
from test_chain_api import err
from src import flags
from src.api import chat_check


def test_defaults_and_the_flags_endpoint(env, monkeypatch):
    e = env
    for n in flags.OLD + flags.NEW:
        monkeypatch.delenv(f"JSSEZ_{n}", raising=False)
    assert e.c.get("/api/jssez/flags").json() == {"chatcheck": True, "verify": True, "cohort": True, "opportunities": False, "finpack": False, "crossborder_guide": False, "crossborder_shipping": False}
    monkeypatch.setenv("JSSEZ_COHORT", "0")
    monkeypatch.setenv("JSSEZ_FINPACK", "1")
    got = e.c.get("/api/jssez/flags").json()
    assert got["cohort"] is False and got["finpack"] is True and got["verify"] is True


def test_a_module_that_is_off_is_a_404_and_on_again_works(env, monkeypatch):
    e = env
    for name, calls in {"VERIFY": [("get", "/api/einvoice/verify/self"), ("post", "/api/einvoice/verify/self")],
                        "COHORT": [("get", "/api/settings/cohort"), ("get", "/api/admin/cohorts")],
                        "CHATCHECK": [("get", "/api/jssez/chat-checks/summary")]}.items():
        monkeypatch.setenv(f"JSSEZ_{name}", "0")
        for verb, path in calls:
            err(getattr(e.c, verb)(path, headers=e.O), 404, "not_found")
        monkeypatch.delenv(f"JSSEZ_{name}")
        assert getattr(e.c, calls[0][0])(calls[0][1], headers=e.O).status_code != 404


def test_the_chat_check_ignores_messages_while_off(monkeypatch):
    class M: text, media_kind, external_id = "/ready", None, "1"
    monkeypatch.setenv("JSSEZ_CHATCHECK", "0")
    assert chat_check.wants("t", M()) is False and chat_check.step(None, "t", M()) is None
