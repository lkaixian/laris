"""Text made to keep the server busy: a pattern that starts to match everywhere and never ends. One such file from any shop, or one email, would hold up every business."""
import re
import time
from pathlib import Path

from src import doc_template, ticket_mail
from src.api import shop_site, webhooks

K = 400_000


def quick(fn):
    t = time.perf_counter()
    fn()
    assert time.perf_counter() - t < 3


def test_a_shop_page_a_template_and_an_email_cannot_hold_up_the_server():
    for x in ("<!--products-->", "<!--products ", "<!-- ", "<script ", "<img src=", "{{ ", "@import "):
        text = x * (K // len(x))
        quick(lambda: shop_site.fill(text, {}, []))
        quick(lambda: shop_site.OUTSIDE.findall(text))
    for x in ("<w:p ", "<w:p>", "<w:tr ", "<w:t ", "<w:t>", "<w:instrText>", "<w:instrText ", '<w:p><w:drawing><wp:docPr name="Company logo"', "{{"):
        text = x * (K // len(x))
        for f in (doc_template._fields, doc_template._slot, doc_template._para_text, doc_template.ROW.findall, lambda s: doc_template._fill_paragraphs(s, {})):
            quick(lambda: f(text))
    for x in ("<style>", "<head ", "<", "<table ", "<a", "> ", "\n"):
        quick(lambda: ticket_mail.words({"html_body": x * (K // len(x))}))
    quick(lambda: webhooks.PERSON.match("human" + " " * 4000 + "x"))


def test_ordinary_text_reads_as_before():
    shop, items = {"name": "A & B"}, [{"name": "Mug", "category": "Cups", "sizes": ["S", "L"], "image": ""}]
    assert shop_site.fill('<h1>{{shop.name}}</h1><!-- products category="Cups" --><b>{{product.name}}</b><!-- /products -->!', shop, items) == "<h1>A &amp; B</h1><b>Mug</b>!"
    assert shop_site.fill("<p>1</p><!-- products --><b>2</b>", shop, items) == "<p>1</p><!-- products --><b>2</b>"  # no end mark: left alone
    assert ticket_mail.words({"html_body": "<head><style>p{}</style><body><p>Hi <b>there</b></p><p>1 &lt; 2</p>"}) == "Hi there\n\n1 < 2".replace("\n\n", "\n")
    assert webhooks.PERSON.match(" human please? ") is None and webhooks.PERSON.match("Talk to a human please ?! ")
    old = re.compile(r"<w:p[ >](?:(?!</w:p>).)*?<w:drawing>(?:(?!</w:drawing>).)*?<wp:docPr[^>]*name=\"Company logo\"(?:(?!</w:drawing>).)*?r:embed=\"([^\"]+)\".*?</w:p>", re.S)
    found = 0
    for f in Path(doc_template.STARTERS).rglob("*.docx"):
        xml = doc_template.body(f.read_bytes())
        m = old.search(xml)
        assert doc_template._slot(xml) == (m and (m.start(), m.end(), m[1]))
        found += m is not None
    assert found


def test_a_picture_of_thousands_of_passes_is_refused():
    import io

    import pytest
    from PIL import Image

    from src import ocr
    out = io.BytesIO()
    Image.effect_noise((400, 300), 60).convert("RGB").save(out, "JPEG", progressive=True)
    good = out.getvalue()
    assert ocr.open_picture(good).size == ocr._open_image(good).size == (400, 300)
    i = good.rindex(b"\xff\xda")
    bad = good[:i] + good[i:-2] * 200 + good[-2:]  # the last pass again and again
    for f, e in ((ocr.open_picture, OSError), (ocr._open_image, ocr.OcrError)):
        with pytest.raises(e):
            f(bad)
