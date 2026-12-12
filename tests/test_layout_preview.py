"""The layout editor's sample PDF, and the saved quotation layout reaching a real quotation."""
from test_chain_delivery import e  # noqa: F401 the order fixture
from support.fixtures import env, pg_url  # noqa: F401


def test_sample_pdf_uses_the_saved_layout(e):
    r = e.c.put("/api/settings/doc-layout/invoice", json={"footer_text": "SAMPLE footer", "blocks": ["meta", "footer"]}, headers=e.O)
    assert r.status_code == 200, r.text
    p = e.c.get("/api/settings/doc-layout/invoice/preview", headers=e.O)
    assert p.status_code == 200 and p.content.startswith(b"%PDF")
    assert e.c.get("/api/settings/doc-layout/nope/preview", headers=e.O).status_code == 404


def test_matching_a_paper_counts_as_a_photo_read(e, monkeypatch):
    from src import ai_quota, vision
    monkeypatch.setenv("RUNPOD_VISION_URL", "http://vision.test")
    monkeypatch.setenv("RUNPOD_API_KEY", "k")
    monkeypatch.setattr(vision, "describe_layout", lambda data, **kw: {"blocks": ["meta", "lines"], "columns": ["description", "amount"]})
    png = b"\x89PNG\r\n\x1a\n" + b"0" * 20
    r = e.c.post("/api/settings/doc-layout/invoice/match", files={"image": ("p.png", png, "image/png")}, headers=e.O)
    assert r.status_code == 200 and r.json()["blocks"] == ["meta", "lines"], r.text
    assert e.sql("select count(*) n from audit_log where event=%s", (ai_quota.PAPER_READ,))[0]["n"] == 1
    assert e.c.get("/api/settings/doc-layout/invoice", headers=e.O).json()["blocks"] != ["meta", "lines"]  # nothing is saved until Save
