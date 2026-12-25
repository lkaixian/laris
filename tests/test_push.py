"""Web push: subscribing, the role rule, dead devices, and one business never reaching another's devices. No real push service is called."""
import time

import pytest

from support.fixtures import env, pg_url  # noqa: F401
from src import push, webpush

EP = "https://fcm.googleapis.com/fcm/send/abc123def456ghi789"
UA = "BCVxsr7N_eNgVRqvHtD0zTZsEc6-VV-JvLexhqUzORcxaOzi6-AYWXvTBHm4bjyPjs7Vd8pZGH6SRpkNtoIAiw4"
AUTH = "BTBZMqHH6r4Tts7J_aSIgg"


@pytest.fixture
def pe(env, monkeypatch):
    pub, priv = webpush.generate_keys()
    for k, v in (("VAPID_PUBLIC_KEY", pub), ("VAPID_PRIVATE_KEY", priv), ("VAPID_SUBJECT", "mailto:ops@example.com")):
        monkeypatch.setenv(k, v)
    env.sent = []

    def fake(sub, payload, ttl=3600):
        env.sent.append((sub["endpoint"], payload))
        return env.status.get(sub["endpoint"], 201)
    env.status = {}
    monkeypatch.setattr(webpush, "send", fake)
    monkeypatch.setattr(push.stores, "thread", lambda target, *args: target(*args))  # run the send now, in this thread
    return env


def sub(e, headers, ep=EP):
    return e.c.post("/api/push/subscribe", json={"endpoint": ep, "p256dh": UA, "auth": AUTH}, headers=headers)


def rows(e):
    return e.sql("select endpoint, user_id, user_agent from push_subscriptions order by endpoint")


def test_off_until_the_operator_sets_the_keys(env, monkeypatch):
    for k in ("VAPID_PUBLIC_KEY", "VAPID_PRIVATE_KEY", "VAPID_SUBJECT"):
        monkeypatch.delenv(k, raising=False)
    assert env.c.get("/api/push/key", headers=env.O).status_code == 404
    assert sub(env, env.O).status_code == 404
    push.notify(env.sql("select id from tenants")[0]["id"], "enquiry", name="Aisyah")  # silently nothing


def test_subscribe_replace_and_remove(pe):
    assert pe.c.get("/api/push/key", headers=pe.O).json()["devices"] == 0
    assert sub(pe, pe.O).status_code == 201 and sub(pe, pe.O).status_code == 201  # the same device twice is one row
    assert len(rows(pe)) == 1 and rows(pe)[0]["user_agent"] == "Browser on device"  # testclient sends no real browser name: the label never echoes the header
    assert pe.c.get("/api/push/key", headers=pe.O).json()["devices"] == 1
    assert pe.c.post("/api/push/unsubscribe", json={"endpoint": EP}, headers=pe.S).json()["ok"]  # staff cannot remove the owner's device
    assert len(rows(pe)) == 1
    pe.c.post("/api/push/unsubscribe", json={"endpoint": EP}, headers=pe.O)
    assert rows(pe) == []


def test_only_real_push_addresses_are_accepted(pe):
    for ep in ("https://169.254.169.254/x", "http://fcm.googleapis.com/x", "https://evil.test/x"):
        assert sub(pe, pe.O, ep.ljust(30, "a")).status_code == 422
    assert rows(pe) == []


def test_ten_devices_per_person(pe):
    for i in range(10):
        assert sub(pe, pe.O, f"{EP}{i}").status_code == 201
    assert sub(pe, pe.O, f"{EP}x").status_code == 409


def test_the_test_button_sends_to_my_devices_only(pe):
    sub(pe, pe.O, EP + "own")
    sub(pe, pe.S, EP + "staff")
    got = pe.c.post("/api/push/test", headers=pe.O).json()
    assert got == {"devices": 1, "sent": 1, "removed": 0}
    assert [s[0] for s in pe.sent] == [EP + "own"]


def test_a_dead_device_is_deleted_and_a_live_one_is_stamped(pe):
    sub(pe, pe.O, EP + "dead")
    sub(pe, pe.O, EP + "live")
    pe.status[EP + "dead"] = 410
    tid = pe.sql("select id from tenants")[0]["id"]
    push.notify(tid, "enquiry", name="Aisyah Binti Ali")
    assert [r["endpoint"] for r in rows(pe)] == [EP + "live"]
    assert pe.sql("select last_ok_at from push_subscriptions")[0]["last_ok_at"] is not None


def test_alert_text_has_no_money_and_no_phone(pe):
    sub(pe, pe.O)
    tid = pe.sql("select id from tenants")[0]["id"]
    push.notify(tid, "enquiry", name="Aisyah Binti Ali")
    push.notify(tid, "payment")
    p = {m["title"]: m for _, m in pe.sent}
    assert p["New enquiry"]["body"] == "From Aisyah" and p["New enquiry"]["url"] == "/#/inbox"
    assert p["Payment received"]["body"] == "" and p["Payment received"]["url"] == "/#/receivables"


def test_staff_without_revenue_are_not_told_about_payments(pe):
    sub(pe, pe.O, EP + "own")
    sub(pe, pe.S, EP + "staff")
    tid = pe.sql("select id from tenants")[0]["id"]
    push.notify(tid, "payment")
    assert [s[0] for s in pe.sent] == [EP + "own"]
    pe.sent.clear()
    push.notify(tid, "enquiry", name="Aisyah")
    assert sorted(s[0] for s in pe.sent) == [EP + "own", EP + "staff"]


def test_a_deactivated_person_gets_nothing(pe):
    sub(pe, pe.S, EP + "staff")
    pe.sql("update users set active=false where id=%s", (pe.staff,))
    push.notify(pe.sql("select id from tenants")[0]["id"], "enquiry", name="Aisyah")
    assert pe.sent == []


def test_the_public_web_form_triggers_an_alert_with_no_phone_or_message_text(pe):
    sub(pe, pe.O)
    path = pe.c.put("/api/settings/web-form", json={"enabled": True}, headers=pe.O).json()["url"].split("/api/", 1)[1]
    r = pe.c.post("/api/" + path, data={"name": "Aisyah Binti Ali", "phone": "0123456789", "email": "", "message": "10 mugs please", "website": ""})
    assert r.status_code == 200
    assert [m["title"] for _, m in pe.sent] == ["New enquiry"] and pe.sent[0][1]["body"] == "From Aisyah"
    assert "0123456789" not in str(pe.sent) and "mugs" not in str(pe.sent)


def test_one_business_never_reaches_another_businesss_devices(pe):
    sub(pe, pe.O, EP + "mine")
    other = pe.sql("insert into tenants(name, trade_template, min_margin_pct) values ('ZZ Other Shop','made_to_order',20) returning id")[0]["id"]
    pe.sql("insert into users(tenant_id, name, role) values (%s,'Other Owner','owner')", (other,))
    ou = pe.sql("select id from users where tenant_id=%s", (other,))[0]["id"]
    pe.sql("insert into push_subscriptions(tenant_id,user_id,endpoint,p256dh,auth) values (%s,%s,%s,%s,%s)", (other, ou, EP + "theirs", UA, AUTH))
    push.notify(pe.sql("select id from tenants where id<>%s limit 1", (other,))[0]["id"], "enquiry", name="Aisyah")
    assert [s[0] for s in pe.sent] == [EP + "mine"]
    # my sign-in can neither see, steal nor delete their device
    assert pe.c.get("/api/push/key", headers=pe.O).json()["devices"] == 1
    assert sub(pe, pe.O, EP + "theirs").status_code == 201  # the conflict clause is guarded by the tenant, so their row is unchanged
    assert pe.sql("select tenant_id, user_id from push_subscriptions where endpoint=%s", (EP + "theirs",))[0] == {"tenant_id": other, "user_id": ou}
    pe.c.post("/api/push/unsubscribe", json={"endpoint": EP + "theirs"}, headers=pe.O)
    assert len(pe.sql("select 1 from push_subscriptions where endpoint=%s", (EP + "theirs",))) == 1


def test_phones_hear_about_work_without_names_and_only_when_allowed(pe, monkeypatch):
    sent = []
    monkeypatch.setattr(push.fcm, "enabled", lambda: True)
    monkeypatch.setattr(push.fcm, "send", lambda token, title, body, data=None, work=False: sent.append((token[:5], title + body, work)) or ("gone" if token.startswith("staff") else "sent"))
    t = pe.sql("select id from tenants")[0]["id"]
    who = {u["role"]: u["id"] for u in pe.sql("select id, role from users where active")}
    for role, tok, signs in (("owner", "owner", True), ("staff", "staff", True), ("owner", "guard", False)):  # the third phone only approves sign-ins
        pe.sql("insert into app_devices (tenant_id, user_id, name, public_key, push_token, signs_in) values (%s, %s, 'P', %s, %s, %s) returning id", (t, who[role], tok.encode().ljust(91, b"k"), tok.ljust(30, "x"), signs))
    push.notify(t, "payment")  # staff may not see takings unless the owner allows it
    assert [x[0] for x in sent] == ["owner"]
    push.notify(t, "enquiry", name="Aisyah Rahman")
    assert [x[0] for x in sent[1:]] == ["owner", "staff"] and all(x[2] for x in sent)
    assert "Aisyah" not in str(sent)
    push.notify(t, "enquiry", name="Aisyah Rahman")  # the staff phone was gone: not asked again
    assert [x[0] for x in sent[3:]] == ["owner"]
    pe.sql("update app_devices set push_token = %s where push_token is null returning id", ("owner".ljust(30, "x"),))  # both people use one phone: it rings once
    push.notify(t, "enquiry", name="Aisyah Rahman")
    assert [x[0] for x in sent[4:]] == ["owner"]
