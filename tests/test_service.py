"""Serving people in time: opening hours, our own help desk's promise, outage emails, and a customer who wants a person instead of the program."""
from datetime import datetime, timedelta

import httpx
import pytest

from src import mailer, pipeline, statuspage, ticket_mail, worktime
from src.api import deps, webhooks
from src.errors import ApiError
from support.fixtures import env, pg_url  # noqa: F401
from test_api import PART
from test_license import fresh, on, verified_owner  # noqa: F401
from test_license_admin import admin  # noqa: F401
from test_telegram_bots import tg_b, tge  # noqa: F401
from test_telegram_custom import WED_NIGHT, biz, put
from test_tickets import A, send

at = lambda d, h, m=0: datetime(2026, 10, d, h, m, tzinfo=pipeline.MY)  # noqa: E731  (28 October 2026 is a Wednesday)
DAY = {"week": worktime.week_of("09:00", "18:00", [1, 2, 3, 4, 5]), "holidays": []}
NIGHT = {"week": worktime.week_of("22:00", "06:00", [3]), "holidays": []}


@pytest.fixture(autouse=True)
def quiet():
    deps.HITS.clear(), webhooks._HITS.clear(), statuspage._told.clear()


def test_open_minutes():
    assert worktime.minutes(at(28, 17), at(29, 10), DAY) == 120             # an evening and a morning
    assert worktime.minutes(at(30, 17), datetime(2026, 11, 2, 10, tzinfo=pipeline.MY), DAY) == 120  # over a weekend
    assert worktime.minutes(at(31, 9), at(31, 18), DAY) == 0 and worktime.minutes(at(28, 10), at(28, 9), DAY) == 0
    assert worktime.minutes(at(28, 20), at(29, 8), NIGHT) == 480 and worktime.minutes(at(29, 20), at(30, 8), NIGHT) == 0
    assert worktime.is_open(at(29, 5, 59), NIGHT) and not worktime.is_open(at(29, 6), NIGHT) and not worktime.is_open(at(28, 5), NIGHT)
    assert worktime.is_open(at(28, 9), DAY) and not worktime.is_open(at(28, 18), DAY) and not worktime.is_open(at(31, 12), DAY)


def test_breaks_holidays_and_always_open():
    fri = {"week": [[], [], [], [], [["14:30", "18:00"], ["09:00", "12:30"]], [], []], "holidays": []}
    assert worktime.minutes(at(30, 0), at(31, 0), fri) == 420 and not worktime.is_open(at(30, 13), fri) and worktime.is_open(at(30, 15), fri)
    off = {"week": worktime.ALWAYS, "holidays": [{"from": "2026-10-28", "to": "2026-10-29"}]}
    assert worktime.minutes(at(27, 0), at(31, 0), off) == 2 * 1440 and not worktime.is_open(at(29, 23, 59), off) and worktime.is_open(at(30, 0), off)
    over = {"week": [[], [["22:00", "06:00"]], [["05:00", "07:00"]], [], [], [], []], "holidays": []}
    assert worktime.minutes(at(27, 0), at(29, 0), over) == 9 * 60  # the night and the early morning overlap: counted once


def test_a_shop_on_holiday(tge, monkeypatch):
    e, today = tge, datetime.now(pipeline.MY).date()
    iso = lambda n: (today + timedelta(days=n)).isoformat()  # noqa: E731
    v = put(e, {"after_hours": {"holidays": [{"from": iso(3), "to": iso(4), "message": "Gone fishing"}, {"from": iso(-9), "to": iso(-8)}, {"from": iso(0), "to": iso(1)}]}}).json()["after_hours"]
    assert [h["from"] for h in v["holidays"]] == [iso(0), iso(3)] and not v["enabled"]  # old ones go; a shop that is always open can still take a holiday
    key, sec = biz(e)
    tg_b(e, key, "/person", sec, mid=1)
    assert e.svc.sent[-1][2].endswith(webhooks.T["en"]["holiday"].format(to=mailer.day(today + timedelta(days=1), "en")))
    monkeypatch.setattr(webhooks, "_now", lambda: datetime.now(pipeline.MY) + timedelta(days=3))
    tg_b(e, key, "human", sec, mid=2)
    assert e.svc.sent[-1][2].endswith("Gone fishing")
    monkeypatch.setattr(webhooks, "_now", lambda: datetime.now(pipeline.MY) + timedelta(days=6))
    tg_b(e, key, "human", sec, mid=3)
    assert e.svc.sent[-1][2] == webhooks.T["en"]["person"]
    e.sql("update tenant_bot_settings set after_hours='{\"enabled\":true,\"message\":\"\",\"open\":\"10:00\",\"close\":\"22:00\",\"days\":[6]}'")  # as saved by the old screen
    assert e.c.get("/api/settings/telegram/bot-settings", headers=e.O).json()["after_hours"]["week"] == worktime.week_of("10:00", "22:00", [6])


def test_the_desk_warns_before_the_promise_is_broken(env, on, admin, monkeypatch):
    e, out = env, []
    monkeypatch.setattr(mailer, "enabled", lambda: True)
    monkeypatch.setattr(mailer, "send", lambda to, subject, text, *a, **k: out.append((to, subject + text)) or True)
    t = send(e, email="shop@example.com")
    assert "within 1 working day" in " ".join(e.svc.outbox[-2][2].split()) and "Priority" not in e.svc.outbox[-1][2]
    e.sql("update ticket_messages set created_at=%s", (at(28, 9),))
    assert ticket_mail.late(at(28, 15)) == 0                               # 6 of 9 working hours
    assert ticket_mail.late(at(28, 16)) == 1 and ticket_mail.late(at(28, 17)) == 0  # told once
    assert "Waiting 7 of 9 working hours" in " ".join(out[0][1].split()) and "saw nothing" not in out[0][1]
    row = e.c.get(A, headers=admin).json()["rows"][0]
    assert row["late"] and row["waited"] > 540 and "since" not in row
    e.c.post(f"{A}/{t['no']}/reply", json={"text": "Try this."}, headers=admin)
    assert not e.c.get(A + "?status=waiting", headers=admin).json()["rows"][0]["late"]
    e.c.post(f"/api/tickets/{t['id']}/messages", json={"text": "Still broken."})
    e.sql("update ticket_messages set created_at=%s where body='Still broken.'", (at(29, 9),))
    assert ticket_mail.late(at(29, 17)) == 1                               # a new wait, a new warning
    e.sql("update tenants set license_plan='pro', license_expires_at=now() + interval '30 days' where id=(select tenant_id from users where id=%s)", (e.owner,))
    e.sql("update users set email='shop@example.com', email_verified_at=now() where id=%s", (e.owner,))
    send(e, email="shop@example.com")
    assert "within 4 working hours" in " ".join(e.svc.outbox[-2][2].split()) and "Priority support" in e.svc.outbox[-1][2] + e.svc.outbox[-1][1]


def test_did_it_help(env, on, admin):
    e = env
    t = send(e)
    p = f"/api/tickets/{t['id']}"
    assert e.c.post(p + "/helped", json={"helped": True}).json()["error"]["code"] == "not_answered"
    e.c.post(f"{A}/{t['no']}/reply", json={"text": "Try this.", "close": True}, headers=admin)
    r = e.c.post(p + "/helped", json={"helped": False}).json()
    assert r["helped"] is False and r["status"] == "open" and r["messages"][-1]["author"] == "sender"
    assert len(e.c.post(p + "/helped", json={"helped": False}).json()["messages"]) == len(r["messages"])  # pressed twice, said once
    e.c.post(f"{A}/{t['no']}/reply", json={"text": "Then this."}, headers=admin)
    assert e.c.get(p).json()["helped"] is None
    assert e.c.post(p + "/helped", json={"helped": True}).json()["status"] == "waiting"
    assert e.c.get(A, headers=admin).json()["helped"] == {"yes": 1, "no": 0}


def test_how_to_reach_us(env, on, monkeypatch):
    d = env.c.get("/api/ticket-desk").json()
    assert d["whatsapp"] is None and d["hours"]["open"] == "09:00" and (d["reply_days"], d["priority_hours"]) == (1, 4)
    monkeypatch.setenv("SUPPORT_WHATSAPP", "+60 12-345 6789")
    assert env.c.get("/api/ticket-desk").json()["whatsapp"] == "60123456789"


def test_outage_emails(env, monkeypatch):
    e, out = env, []
    monkeypatch.setenv("LICENSE_ISSUER_EMAIL", "team@laris.example")
    monkeypatch.setattr(mailer, "enabled", lambda: False)
    assert e.c.get("/status/notify").status_code == 404 and "/status/notify" not in e.c.get("/status").text
    monkeypatch.setattr(mailer, "enabled", lambda: True)
    monkeypatch.setenv("APP_PUBLIC_URL", "https://laris.test")
    monkeypatch.setattr(mailer, "send", lambda to, subject, text, *a, **k: out.append((to, subject, text)) or True)
    assert "/status/notify" in e.c.get("/status").text
    assert e.c.post("/status/notify", data={"email": "<b>"}).status_code == 422
    assert e.c.post("/status/notify", data={"email": "Shop@x.example"}, follow_redirects=False).status_code == 303
    link = f"/download/notify/{e.sql('select id from download_notify')[0]['id']}"
    assert link in e.svc.outbox[-1][2] and "outage" in e.c.get(link).text
    now = datetime.now(pipeline.MY)
    down = lambda service, mins, ended=None: e.sql("insert into status_incidents(service, started_at, resolved_at) values (%s,%s,%s)", (service, now - timedelta(minutes=mins), ended))  # noqa: E731
    down("database", 4)
    assert statuspage.tell(now) == 0                                       # too short to write about
    assert statuspage.tell(now + timedelta(minutes=2)) == 1 and [x[0] for x in out] == ["team@laris.example"]  # not confirmed: only our own team
    e.c.post(link, follow_redirects=False)
    e.sql("update status_incidents set resolved_at=%s", (now + timedelta(minutes=9),))
    assert statuspage.tell(now + timedelta(minutes=9)) == 1 and statuspage.tell(now + timedelta(minutes=10)) == 0
    assert [x[0] for x in out[1:]] == ["shop@x.example", "team@laris.example"] and out[1][1].startswith("Resolved: ") and link in out[1][2] and link not in out[2][2]
    e.c.post("/status/notify/stop", data={"email": "other@x.example"}, follow_redirects=False)  # not on it: same answer, no email
    n = len(e.svc.outbox)
    r = e.c.post("/status/notify/stop", data={"email": " SHOP@x.example"}, follow_redirects=False)
    assert r.status_code == 303 and "deleted" in e.c.get(r.headers["location"]).text and e.sql("select count(*) n from download_notify where topic='status'")[0]["n"] == 0
    assert len(e.svc.outbox) == n + 1 and "Join the list again" in e.svc.outbox[-1][2] + e.svc.outbox[-1][3]
    e.sql("insert into download_notify(email, topic, confirmed_at) values ('shop@x.example', 'status', now())")
    link = f"/download/notify/{e.sql('select id from download_notify')[0]['id']}"
    out.clear()
    down("backups", 30)                                                    # nobody's work stops: only our team hears it
    assert statuspage.tell(now) == 1 and [x[0] for x in out] == ["team@laris.example"]
    e.c.post(link + "/remove")
    assert e.c.get(link).status_code == 404 and e.sql("select count(*) n from download_notify")[0]["n"] == 0


def test_a_customer_who_wants_a_person(tge, monkeypatch):
    e = tge
    put(e, {"after_hours": {"enabled": True, "message": webhooks.T["en"]["after"]}})
    monkeypatch.setattr(webhooks, "_now", lambda: WED_NIGHT)
    key, sec = biz(e)
    calls = e.ai.calls
    tg_b(e, key, "Nak cakap dengan orang", sec, mid=1)
    assert e.svc.sent[-1][2] == webhooks.T["ms"]["person"] + "\n\n" + webhooks.T["ms"]["after"]  # our default follows the customer's language
    n = len(e.svc.sent)
    tg_b(e, key, "It is about my order", sec, mid=2)
    tg_b(e, key, "Hello?", sec, mid=3)
    assert [x[2] for x in e.svc.sent[n:]] == [webhooks.T["en"]["after"]] and e.ai.calls == calls  # the away note once, then silence; no model reads it
    x, = [q for q in e.c.get("/api/inbox", headers=e.O).json()["enquiries"] if q["with_person"]]
    assert x["text"] == "Nak cakap dengan orang" and [m["text"] for m in x["thread"]] == ["It is about my order", "Hello?"] and x["can_reply"] and "contact" not in x
    url = f"/api/inbox/{x['id']}/reply"
    assert e.c.post(url, json={"text": " "}, headers=e.O).status_code == 422
    assert e.c.post(url, json={"text": "Hi, Ali here."}, headers=e.AO).status_code == 404
    assert e.c.post(url, json={"text": "Hi, Ali here."}, headers=e.O).status_code == 200
    assert e.svc.sent[-1] == ("telegram", "777", "Hi, Ali here.") and "Ali here" not in str(e.sql("select before, after from audit_log"))
    box = lambda: next(q for q in e.c.get("/api/inbox", headers=e.O).json()["enquiries"] if q["id"] == x["id"])  # noqa: E731
    assert box()["responded_at"] and box()["thread"][-1]["direction"] == "out"
    tg_b(e, key, "Thanks, when?", sec, mid=4)
    assert box()["responded_at"] is None and e.ai.calls == calls           # it waits for us again
    tg_b(e, key, "/start", sec, mid=5)
    assert not box()["with_person"]                                        # back to the program
    e.stock_costs()
    e.ai.payload = {"items": [PART]}
    tg_b(e, key, "10 small parts", sec, mid=6)
    assert e.ai.calls > calls


def test_out_of_ai_messages_still_reaches_a_person(tge, monkeypatch):
    e = tge
    key, sec = biz(e)

    def full(*a, **k):
        raise ApiError(429, "ai_limit", "used up")
    monkeypatch.setattr(pipeline, "handle_enquiry", full)
    monkeypatch.setenv("TELEGRAM_ASK_PROFILE", "0")
    tg_b(e, key, "10 small parts", sec)
    assert e.svc.sent[-1][2] == webhooks.T["en"]["limit"]
    x = e.c.get("/api/inbox", headers=e.O).json()["enquiries"][0]
    assert x["text"] == "10 small parts" and x["with_person"] and x["status"] == "new"


def test_late_counts_open_hours_and_whatsapp_has_its_24_hours(env, monkeypatch):
    e = env
    t = e.sql("select tenant_id from users where id=%s", (e.owner,))[0]["tenant_id"]
    pid = e.sql("insert into parties(tenant_id, role, name, contact) values (%s,'customer','Aina','60123456789') returning id", (t,))[0]["id"]
    eid = e.sql("insert into enquiries(tenant_id, party_id, channel, status, created_at) values (%s,%s,'whatsapp','new', now() - interval '5 hours') returning id", (t, pid))[0]["id"]
    row = lambda: next(x for x in e.c.get("/api/inbox", headers=e.O).json()["enquiries"] if x["id"] == str(eid))  # noqa: E731
    assert row()["late"]
    never = (datetime.now(pipeline.MY) + timedelta(days=3)).isoweekday()   # open only on a day that is not yesterday, today or tomorrow
    put(e, {"after_hours": {"enabled": True, "week": worktime.week_of("09:00", "18:00", [never])}})
    assert not row()["late"] and row()["waiting_minutes"] >= 300

    def closed(*a, **k):
        raise httpx.HTTPStatusError("x", request=httpx.Request("POST", "https://g"), response=httpx.Response(400, text='{"error":{"code":131047}}'))
    monkeypatch.setattr(e.svc, "send", closed)
    assert e.c.post(f"/api/inbox/{eid}/reply", json={"text": "Hi"}, headers=e.O).json()["error"]["code"] == "window_closed"
    e.sql("update enquiries set channel='web' where id=%s", (eid,))
    assert e.c.post(f"/api/inbox/{eid}/reply", json={"text": "Hi"}, headers=e.O).json()["error"]["code"] == "no_chat"


def test_no_page_reuses_the_names_of_the_menu_and_the_footer():
    """A page's own styles come after the shared ones (src/sitepage.py): one shared name turned the lines of /status into dark boxes (2027-01-02)."""
    import re
    from src import downloadpage, sitepage, statuspage
    shared = {n for n in re.findall(r"\.([a-z][\w-]*)", sitepage.CSS) if n.startswith(("foot", "sc-"))}
    assert "foot" in shared
    for css in (statuspage.CSS, downloadpage.CSS, downloadpage.ANDROID_CSS):
        assert not shared & set(re.findall(r"\.([a-z][\w-]*)", css))
    assert [statuspage._lasted(m) for m in (1, 59, 1373, 4000)] == ["1 min", "59 min", "22 h 53 min", "2 days 18 h"]
