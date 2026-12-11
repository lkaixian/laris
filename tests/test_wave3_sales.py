"""LARIS 2.0 wave 3 (enquiries and quoting) over the API, against a real (PGlite) database."""
from support.fixtures import env, pg_url  # noqa: F401
from test_chain_api import err


def test_web_form_stores_an_enquiry_only_when_on(env):
    from test_rfq import other_tenant
    e = env
    assert e.c.get("/api/settings/web-form", headers=e.O).json()["enabled"] is False
    err(e.c.get("/api/settings/web-form", headers=e.S), 403, "owner_only")
    w = e.c.put("/api/settings/web-form", json={"enabled": True}, headers=e.O).json()
    assert "<svg" in w["qr_svg"] and w["url"] in w["embed"]
    path = w["url"][w["url"].index("/api/"):]
    page = e.c.get(path)
    assert page.status_code == 200 and "<form" in page.text and "x-frame-options" not in page.headers
    assert "frame-ancestors *" in page.headers["content-security-policy"]
    body = {"name": "Aina <b>", "phone": "012-345 6789", "message": "3 banners please"}
    assert e.c.post(path, data={**body, "phone": "tg:12345"}).status_code == 422
    assert e.c.post(path, data={**body, "website": "spam"}).status_code == 200
    assert e.c.post(path, data=body).status_code == 200
    rows = e.c.get("/api/inbox", headers=e.O).json()["enquiries"]
    assert [(x["channel"], x["status"], x["text"]) for x in rows] == [("web", "new", "3 banners please")]
    assert e.c.get("/api/inbox", headers=other_tenant(e)).json()["enquiries"] == []
    assert e.c.post(path, data={**body, "message": "x" * 20000}).status_code == 413
    assert e.ai.calls == 0 and e.svc.sent == [] and e.svc.outbox == []
    for _ in range(3):
        e.c.post(path, data=body)
    assert e.c.post(path, data=body).status_code == 429
    e.c.put("/api/settings/web-form", json={"enabled": False}, headers=e.O)
    assert e.c.get(path).status_code == 404
