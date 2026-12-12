"""The letterhead and company chop reach the PDF."""
import base64
import io
from datetime import date
from decimal import Decimal

from PIL import Image

from src import doc_layout, quote_doc, quote_pdf


def _png(w, h):
    b = io.BytesIO()
    Image.new("RGB", (w, h), (200, 30, 30)).save(b, "PNG")
    return "data:image/png;base64," + base64.b64encode(b.getvalue()).decode()


def _pdf(**org_extra):
    org = {"name": "SAMPLE Co", "address": None, "ssm_no": None, "bank_details": None, "sst_registered": False, "sst_no": None, **org_extra}
    line = {"line_no": 1, "description": "Sign", "qty": Decimal(1), "uom": "pc", "unit_price": Decimal(10), "discount_pct": None, "tax_rate": None, "is_header": False}
    m = quote_doc.compose(org, {"doc_no": "DO-1", "issued_on": date(2026, 1, 1), "valid_until": None, "currency": "RM"}, "Customer", [line])
    return quote_pdf.render("delivery_order", m, doc_layout.default_spec("delivery_order"))


def test_no_pictures_no_images_in_the_pdf():
    assert b"/Subtype /Image" not in _pdf()


def test_chop_and_letterhead_are_drawn():
    assert b"/Subtype /Image" in _pdf(chop_data_url=_png(60, 40))
    assert b"/Subtype /Image" in _pdf(letterhead_data_url=_png(210, 297))


def test_a_broken_picture_still_prints():
    assert _pdf(chop_data_url="data:image/png;base64,AAAA", letterhead_data_url="nonsense").startswith(b"%PDF")


def test_awkward_layouts_still_print():
    org = {"name": "SAMPLE Co", "address": None, "ssm_no": "123", "bank_details": None, "sst_registered": True, "sst_no": "W10-1", "letterhead_data_url": _png(210, 297)}
    line = {"line_no": 1, "description": "a\n" * 120, "qty": Decimal(1), "uom": "pc", "unit_price": Decimal(10), "discount_pct": None, "tax_rate": None, "is_header": False}
    m = quote_doc.compose(org, {"doc_no": "SO-1", "issued_on": date(2026, 1, 1), "valid_until": None, "currency": "RM"}, "Customer", [line])
    m.update(discount=Decimal(1), rounding=Decimal("0.02"))
    assert quote_pdf.render("invoice", m, {}).startswith(b"%PDF")  # a row taller than a page, inside a letterhead
    empty = quote_pdf.render("invoice", m, {"blocks": []})
    assert b"/Count 1" in empty  # never a PDF with no pages
