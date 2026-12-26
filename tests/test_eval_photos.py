"""The photo reader test: the same photo to each reader, tokens counted, boxes put right, and nothing a model writes runs on the page. No network."""
import importlib.util
import io
import json
from pathlib import Path

import httpx
from PIL import Image

spec = importlib.util.spec_from_file_location("eval_photos", Path(__file__).parent.parent / "scripts" / "eval_photos.py")
ep = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ep)


def test_each_reader_is_asked_metered_and_shown(monkeypatch):
    monkeypatch.setattr(ep.vision, "_verify", lambda *a: None)  # OCR has its own tests
    buf = io.BytesIO()
    Image.new("RGB", (1600, 1200), "white").save(buf, "JPEG")
    asked = []

    def answer(req):
        body = json.loads(req.content)
        asked.append((body["model"], body.get("reasoning_effort"), req.headers.get("x-ilmu-no-capture")))
        if body["model"] == "ilmu-vision-v1.3":
            return httpx.Response(401, text="bad key k-secret")
        item = {"description": "<script>x</script>", "labels": ["36码"], "sku": None, "sizes": ["36"], "price": None, "currency": None, "bbox": [100, 100, 500, 900]}
        return httpx.Response(200, json={"choices": [{"message": {"content": "```json\n" + json.dumps({"items": [item]}) + "\n```"}}], "usage": {"prompt_tokens": 4000, "completion_tokens": 1000}})

    with httpx.Client(transport=httpx.MockTransport(answer)) as http:
        rs = [ep.read(n, "k-secret", buf.getvalue(), "image/jpeg", http) for n in ep.READERS]
    mini, vis, muse = rs
    assert asked[0] == ("ilmu-mini-v3.3", None, "true") and asked[-1][:2] == ("muse-ember-1.1", "minimal")
    assert mini["items"][0]["bbox"] == [0.1, 0.1, 0.5, 0.9] and mini["grid"]  # 0 to 1000, not pixels
    assert mini["tokens"] == [4000, 1000] and round(mini["cost"], 6) == 0.002
    assert not vis["items"] and "HTTP 401" in vis["err"] and "k-secret" not in vis["err"]
    out = ep.page([("a.jpg", buf.getvalue(), rs)])
    assert "<script>x</script>" not in out and "&lt;script&gt;" in out and "k-secret" not in out and "RM 2.00" in out
