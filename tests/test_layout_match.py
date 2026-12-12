"""Match my paper: only allowed names get from the model into a layout."""
import json

import httpx
import pytest

from src import doc_layout, vision

ALLOWED = dict(blocks=doc_layout.BLOCKS, columns=doc_layout.COLS, styles=doc_layout.STYLES)


def _client(answer):
    return httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200, json={"choices": [{"message": {"content": answer}}]})))


def _photo():
    import io
    from PIL import Image
    b = io.BytesIO()
    Image.new("RGB", (40, 60), "white").save(b, "PNG")
    return b.getvalue()


def test_only_known_names_survive(monkeypatch):
    monkeypatch.setenv("RUNPOD_VISION_URL", "http://vision.test")
    monkeypatch.setenv("RUNPOD_API_KEY", "k")
    answer = json.dumps({"blocks": ["header", "lines", "evil", "lines"], "columns": ["description", "amount", "cost"], "style": "neon",
                         "show_prices": "yes", "footer_text": "Thank you", "kind": "invoice"})
    out = vision.describe_layout(_photo(), client=_client(answer), **ALLOWED)
    assert out == {"blocks": ["header", "lines"], "columns": ["description", "amount"], "footer_text": "Thank you"}
    doc_layout.merge(doc_layout.default_spec("quotation"), out)  # the saved form accepts it
    with pytest.raises(vision.VisionError):
        vision.describe_layout(_photo(), client=_client("not json"), **ALLOWED)
