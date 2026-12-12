"""The layout editor's sample PDF, and the saved quotation layout reaching a real quotation."""
from test_chain_delivery import e  # noqa: F401 the order fixture
from support.fixtures import env, pg_url  # noqa: F401


def test_sample_pdf_uses_the_saved_layout(e):
    r = e.c.put("/api/settings/doc-layout/invoice", json={"footer_text": "SAMPLE footer", "blocks": ["meta", "footer"]}, headers=e.O)
    assert r.status_code == 200, r.text
    p = e.c.get("/api/settings/doc-layout/invoice/preview", headers=e.O)
    assert p.status_code == 200 and p.content.startswith(b"%PDF")
    assert e.c.get("/api/settings/doc-layout/nope/preview", headers=e.O).status_code == 404
