"""The mail builders render through email_layout: one code, no cost words, escaped tables, no U+2014, logo only with APP_PUBLIC_URL."""
import re
from datetime import date
from decimal import Decimal

from src import mailer
from src.invite_mail import invite_mail

M = {"doc_no": "Q-1", "customer": {"name": "Acme", "attention": None}, "issuer": {"name": "Shop Sdn Bhd"}, "valid_until": date(2026, 12, 1),
     "currency": "MYR", "total": Decimal("12.5")}


def _all(monkeypatch, url):
    (monkeypatch.setenv if url else monkeypatch.delenv)("APP_PUBLIC_URL", *([url] if url else []), **({} if url else {"raising": False}))
    return [mailer.verification_mail("123456"), mailer.reset_mail("123456"), mailer.quote_mail(M, "Thanks"),
            mailer.job_reminder_mail("Ann", [{"doc_no": "Q-1", "customer": "Acme", "days_overdue": 2}], "https://a.test/#/jobs"),
            invite_mail("Shop", "staff", "Bo", "https://a.test/#/invite?token=t"), mailer.license_mail("standard", 5, "KEY.abc")]


def test_no_em_dash_and_logo_only_with_base_url(monkeypatch):
    for s, t, h in _all(monkeypatch, "https://a.test/"):
        assert "\u2014" not in s + t + h and ('<img src="https://a.test/brand/laris-mark.png"' in h) == ("Quotation" not in s)  # a quotation wears the shop's look
    for s, t, h in _all(monkeypatch, None):
        assert "<img" not in h


def test_code_once_and_quote_has_no_cost_words(monkeypatch):
    v, r, q, j, i, lc = _all(monkeypatch, "https://a.test")
    assert v[2].count("123456") == 1 and "Expires in 10 minutes" in v[2] and r[2].count("123456") == 1
    low = (q[1] + re.sub(r"<style>.*?</style>|<[^>]+>", " ", q[2])).lower()  # visible words, not CSS
    assert not any(w in low for w in ("cost", "margin", "supplier")) and "Q-1" in q[1] and "MYR 12.50" in q[1] and "attached as a PDF" in q[1]
    assert "Shop Sdn Bhd" in q[2] and "Thanks" in q[1]
    assert "Accept the invitation" in i[2] and "token=t" in i[1]
    assert 'href="https://a.test/#/licence"' in lc[2] and "KEY.abc" in lc[1] and lc[2].count("KEY.abc") == 1


def test_jobs_table_escapes_names(monkeypatch):
    _, text, html = mailer.job_reminder_mail("Ann", [{"doc_no": "Q-1", "customer": "<script>x</script>", "days_overdue": 0}])
    assert "<script>" not in html and "&lt;script&gt;" in html and "due today" in html


def test_quotation_in_the_shops_look_and_language():
    from src.email_layout import _look, contrast
    line = {"description": "Bunting <b>", "qty": Decimal("2"), "uom": "pcs", "amount": Decimal("1234.5"), "is_header": False}
    m = {**M, "lines": [line] * 11, "issuer": {"name": "Shop Sdn Bhd", "email": "me@shop.test", "phone": "07-000", "brand_color": "#ffd400"}}
    for lang in mailer.Q:
        assert mailer.Q[lang].keys() == mailer.Q["en"].keys()
        s, t, h = mailer.quote_mail(m, lang=lang)
        assert "Shop Sdn Bhd" in s and f'lang="{lang}"' in h and "{" not in s + t and "&lt;b&gt;" in h and "\u2014" not in t
        assert "1,234.50" in t and t.count("Bunting") == mailer.SHOWN and "#ffd400" in h and "#0f5c47" not in h and "SPARK SURGE" not in h
    assert "Reply to this email" in mailer.quote_mail(m)[1]
    m["issuer"]["email"] = None
    assert "07-000" in mailer.quote_mail(m)[1] and "do not reach" in mailer.quote_mail(m)[1]
    m["issuer"]["phone"] = None
    assert "do not reach" in mailer.quote_mail(m)[1]
    assert "LARIS" not in "".join(mailer.quote_mail(m, white_label=True)[:2])
    for c in ("#ffd400", "#ffffff", "#000000", "#777777", "#c8102e", "#1f6f4a"):
        assert contrast(*_look(c)[:2]) >= 4.5, c


def test_answers_go_to_a_person(monkeypatch):
    """reply_to, the sender's name and a picture inside the email, as Mailtrap wants them."""
    seen = []
    monkeypatch.setattr(mailer.httpx, "post", lambda url, json, **k: seen.append(json) or type("R", (), {"is_success": True})())
    monkeypatch.setenv("MAILTRAP_API_TOKEN", "test")
    monkeypatch.delenv("PRIVACY_EMAIL", raising=False)
    pic = {"filename": "logo.png", "content": b"x", "mime": "image/png", "cid": "logo", "size": (1, 1)}
    assert mailer.send("a@b.test", "s", "t", attachments=[pic, {"filename": "q.pdf", "content": b"y", "mime": "application/pdf"}], reply_to="me@shop.test", from_name=mailer.from_shop('Shop\r\n"X" <evil@x>', False))
    j = seen[-1]
    assert j["reply_to"] == {"email": "me@shop.test"} and j["from"]["name"] == "Shop X evil@x (LARIS)"
    assert [a["disposition"] for a in j["attachments"]] == ["inline", "attachment"] and j["attachments"][0]["content_id"] == "logo" and "content_id" not in j["attachments"][1]
    mailer.send("a@b.test", "s", "t")
    assert "reply_to" not in seen[-1]
    monkeypatch.setenv("PRIVACY_EMAIL", "team@x.test")
    mailer.send("a@b.test", "s", "t")
    assert seen[-1]["reply_to"] == {"email": "team@x.test"}


def test_shop_logo():
    import base64
    import io
    from PIL import Image
    b = io.BytesIO()
    Image.new("RGB", (1000, 100), "#c8102e").save(b, "WEBP")
    pic = mailer.shop_logo("data:image/webp;base64," + base64.b64encode(b.getvalue()).decode())
    assert pic["content"][:8] == b"\x89PNG\r\n\x1a\n" and pic["size"] == (160, 16)
    assert mailer.shop_logo(None) is None and mailer.shop_logo("data:image/png;base64,AAAA") is None
