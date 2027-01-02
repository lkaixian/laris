"""Two customers who may be one person (src/api/same_person.py)."""
from support.fixtures import env, pg_url  # noqa: F401
from test_api import make_draft
from test_rfq import other_tenant

FORM = {"title": "Order", "questions": []}


def setup(e):
    f = e.c.post("/api/forms", json={"draft": FORM}, headers=e.O).json()
    assert e.c.post(f"/api/forms/{f['id']}/publish", headers=e.O).status_code == 200
    def fill(name, phone="", email=""):
        assert e.c.post(f"/api/public/form/{f['slug']}", data={"name": name, "phone": phone, "email": email}).status_code == 200
        return e.sql("select p.* from form_answers a join enquiries q on q.id=a.enquiry_id join parties p on p.id=q.party_id order by a.at desc limit 1")[0]
    return f, fill


def test_ask_join_and_separate_again(env):
    e = env
    f, fill = setup(e)
    old = fill("Aina Tan", "012-345 6789")
    new = fill("Aina Tan", "+60123456789", "aina@shop.my")
    fill("Bala", "0199999999")
    assert old["id"] != new["id"] and "(web " in new["name"], "a form never joins on its own"
    view = lambda pid, who=e.O: e.c.get(f"/api/contacts/{pid}/same", headers=who).json()  # noqa: E731
    got = view(new["id"])
    assert [(x["id"], x["same_phone"]) for x in got["maybe"]] == [(str(old["id"]), True)] and got["done"] == []
    listed = lambda: {x["party_id"]: x["ask_same"] for x in e.c.get(f"/api/forms/{f['id']}/answers", headers=e.O).json()["answers"]}  # noqa: E731
    assert listed()[str(new["id"])] and sorted(listed().values()) == [False, True, True]
    kept = e.c.post(f"/api/contacts/{new['id']}/same", json={"other": str(old["id"]), "same": True}, headers=e.O).json()
    assert kept["id"] == str(old["id"]) and kept["name"] == "Aina Tan" and kept["maybe"] == [] and [x["joined"] for x in kept["done"]] == [True], "the made-up name goes"
    row = e.sql("select * from parties where id=%s", (old["id"],))[0]
    assert row["email"] == "aina@shop.my" and row["contact"] == old["contact"] and len(listed()) == 2 and not e.sql("select 1 from parties where id=%s", (new["id"],))
    assert fill("Aina Tan", "012 345 6789", "aina@shop.my")["id"] == old["id"], "now known with both"
    assert e.c.get(f"/api/contacts/{old['id']}/same", headers=other_tenant(e)).status_code == 404 and e.c.delete(f"/api/contacts/same/{kept['done'][0]['id']}", headers=other_tenant(e)).status_code == 404
    # and back
    assert e.c.delete(f"/api/contacts/same/{kept['done'][0]['id']}", headers=e.O).status_code == 200
    assert e.sql("select * from parties where id=%s", (new["id"],))[0] == new and e.sql("select * from parties where id=%s", (old["id"],))[0] == old
    assert [x["n"] for x in e.sql("select count(*) n from enquiries where party_id = any(%s) group by party_id order by n", ([old["id"], new["id"]],))] == [1, 2], "the one after the join stays"
    # different people: not asked again, from either side, until that is taken back
    no = e.c.post(f"/api/contacts/{old['id']}/same", json={"other": str(new["id"]), "same": False}, headers=e.O).json()
    assert no["maybe"] == [] and view(new["id"])["maybe"] == [] and [(x["joined"], x["name"]) for x in view(new["id"])["done"]] == [(False, "Aina Tan")]
    assert e.c.delete(f"/api/contacts/same/{no['done'][0]['id']}", headers=e.O).json()["maybe"]


def test_a_customer_in_use_stays_and_two_in_use_stay_apart(env):
    e = env
    _, fill = setup(e)
    doc = make_draft(e)  # a chat customer
    chat = e.sql("select party_id as id from documents where id=%s", (doc,))[0]["id"]
    e.sql("update parties set phone='0123456789' where id=%s", (chat,))
    web = fill("Aina", "0123456789")
    join = lambda a, b: e.c.post(f"/api/contacts/{a}/same", json={"other": str(b), "same": True}, headers=e.O)  # noqa: E731
    assert join(chat, web["id"]).json()["id"] == str(chat)
    more = fill("Aina", "0123456789")
    e.sql("insert into data_requests(tenant_id, party_id, kind, channel) select tenant_id, id, 'erase', 'telegram' from parties where id=%s", (more["id"],))
    assert join(chat, more["id"]).json()["error"]["code"] == "both_in_use" and e.sql("select 1 from parties where id=%s", (more["id"],))
    stranger = fill("Zul", "0177777777")
    assert join(chat, stranger["id"]).json()["error"]["code"] == "no_match" and join(chat, chat).status_code == 404
    sup = e.sql("select id from parties where role='supplier' limit 1")[0]["id"]
    assert join(chat, sup).status_code == 404 and e.c.get(f"/api/contacts/{sup}/same", headers=e.O).status_code == 404
    # erasing the kept one takes the details of the joined one too
    assert e.sql("select 1 from same_person where joined") and e.c.get(f"/api/parties/{chat}/export", headers=e.O).json()["joined_from"][0]["name"] == "Aina"
    assert e.c.post(f"/api/parties/{chat}/erase", headers=e.O).status_code == 200 and not e.sql("select 1 from same_person")
