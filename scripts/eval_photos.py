"""Which AI reads catalog photos best? Sends the same photos to each reader, through the very code LARIS uses (src/vision.py), and writes one page
where a person ticks what each got wrong.

    python scripts/eval_photos.py <folder with 5 to 10 photos> [--muse]

It asks for the ILMU key (and with --muse the Meta key) without showing it; nothing is saved but the page. The photos leave this computer: use shop photos,
not people or private papers. The page goes to pitch/photo-test/, which git ignores. ILMU is asked not to keep the photos."""
import argparse
import base64
import getpass
import html
import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from src import vision  # noqa: E402

ILMU = "https://api.ilmu.ai/v1"
# name -> address, model, currency, price of 1 million tokens in and out (as published in December 2026: check them before deciding), extra settings
READERS = {
    "ILMU mini": (ILMU, "ilmu-mini-v3.3", "RM", 0.20, 1.20, {}),
    "ILMU vision": (ILMU, "ilmu-vision-v1.3", "RM", 1.60, 4.80, {}),
    "Muse Ember": ("https://api.meta.ai/v1", "muse-ember-1.1", "USD", 0.07, 0.35, {"reasoning_effort": "minimal"}),
}
PHOTOS = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}


class Meter:
    """Stands between src/vision.py and the internet: counts tokens and keeps the provider's reason for a refusal."""

    def __init__(self, http, extra, size):
        self.http, self.extra, self.size, self.tokens, self.why, self.grid = http, extra, size, [0, 0], "", False

    def post(self, url, json=None, headers=None):
        r = self.http.post(url, json={**json, **self.extra}, headers=headers)
        if r.status_code >= 400:
            self.why = f"HTTP {r.status_code}: {r.text[:200]}".replace(headers["Authorization"].split()[-1], "(key)")
            return r
        try:
            j = r.json()
            u = j.get("usage") or {}
            self.tokens = [self.tokens[0] + (u.get("prompt_tokens") or 0), self.tokens[1] + (u.get("completion_tokens") or 0)]
            j["choices"][0]["message"]["content"] = self.unit(j["choices"][0]["message"]["content"])
            return httpx.Response(200, json=j)
        except (KeyError, IndexError, TypeError, ValueError, AttributeError):
            return r  # vision.py says what is wrong with it

    def unit(self, text):
        """Some models give boxes on a 0 to 1000 grid. LARIS would read those as pixels, so on a big photo turn them into fractions, and say so."""
        s = text.strip().strip("`").removeprefix("json").strip()
        j = json.loads(s)
        items = j["items"] if isinstance(j, dict) else j
        top = max((max(i["bbox"]) for i in items), default=0)
        if 2 < top <= 1000 and max(self.size) > 1300:
            self.grid = True
            for i in items:
                i["bbox"] = [v / 1000 for v in i["bbox"]]
        return json.dumps(j)


def read(name, key, photo: bytes, mime, http) -> dict:
    base, model, cur, p_in, p_out, extra = READERS[name]
    m, t = Meter(http, extra, vision._prep(photo).size), time.time()
    try:
        items, err = vision.describe_listing(photo, mime, client=m, base_url=base, api_key=key, model=model), ""
    except vision.VisionError as e:
        items, err = [], f"{e} {m.why}".strip()
    return {"name": name, "items": items, "err": err, "secs": time.time() - t, "tokens": m.tokens, "grid": m.grid, "cur": cur,
            "cost": (m.tokens[0] * p_in + m.tokens[1] * p_out) / 1e6}


def _uri(jpeg: bytes) -> str:
    return "data:image/jpeg;base64," + base64.b64encode(jpeg).decode()


def page(results: list[tuple[str, bytes, list[dict]]]) -> str:
    """results: (file name, photo, one answer per reader). -> the whole page. Everything a model wrote is escaped."""
    e, names, out = lambda s: html.escape(str(s)), [r["name"] for r in results[0][2]], []
    rows = ""
    for n, name in enumerate(names):
        a = [rs[n] for _, _, rs in results]
        items = [i for r in a for i in r["items"]]
        doubt = sum(any(x.startswith("unverified") for x in i["reasons"]) for i in items)
        rows += (f"<tr><th scope=row>{e(name)}</th><td>{len(items)}</td><td>{sum(bool(r['err']) for r in a)}</td><td>{doubt}</td>"
                 f"<td id=w{n}>0</td><td id=m{n}>0</td><td>{sum(r['secs'] for r in a) / len(a):.0f} s</td>"
                 f"<td>{a[0]['cur']} {sum(r['cost'] for r in a) / len(a) * 1000:.2f}</td><td>{'0 to 1000' if any(r['grid'] for r in a) else 'as asked'}</td></tr>")
    for file, photo, rs in results:
        cols = ""
        for n, r in enumerate(rs):
            cards = ""
            for it, pic in zip(r["items"], vision.crops(photo, r["items"]) if r["items"] else []):
                facts = [("Code", it["sku"]), ("Sizes", ", ".join(it["sizes"])), ("Price", it["price"] and f"{it['currency'] or ''} {it['price']:f}"),
                         ("Printed", " | ".join(it["labels"])), ("Not found by the second check", ", ".join(x.removeprefix("unverified_") for x in it["reasons"]))]
                cards += (f"<li><img src='{_uri(pic)}' alt=''><div><b>{e(it['description'])}</b>" + "".join(f"<br>{k}: {e(v)}" for k, v in facts if v)
                          + f"<br><label><input type=checkbox data-w={n}> Something here is wrong</label></div></li>")
            cols += (f"<section><h3>{e(r['name'])}</h3>" + (f"<p class=bad>{e(r['err'])}</p>" if r["err"] else f"<p>{len(r['items'])} products, {r['secs']:.0f} s</p>")
                     + f"<ul>{cards}</ul><label>Products it missed <input type=number min=0 value=0 data-m={n}></label></section>")
        out.append(f"<h2>{e(file)}</h2><img class=photo src='{_uri(vision._jpeg(vision._prep(photo), 80))}' alt='The photo that was sent'><div class=cols>{cols}</div>")
    return f"""<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>Photo reader test</title>
<style>body{{font:16px/1.5 system-ui,sans-serif;margin:24px;color:#1b1f1d;background:#fff}}table{{border-collapse:collapse}}th,td{{border:1px solid #767676;padding:6px 10px;text-align:left}}
.photo{{max-width:min(100%,900px)}}.cols{{display:grid;gap:24px;grid-template-columns:repeat(auto-fit,minmax(300px,1fr))}}ul{{padding:0;list-style:none}}li{{display:flex;gap:12px;padding:10px 0;border-top:1px solid #bbb}}
li img{{width:120px;height:120px;object-fit:contain;flex:none}}label{{display:inline-block;padding:8px 0}}input[type=number]{{width:5em;font:inherit}}.bad{{color:#a40000}}.wrap{{overflow-x:auto}}</style>
<h1>Photo reader test</h1><p>Tick every product with a wrong name, code, size, price or picture, and type how many products each reader missed. The table counts for you. Ticks are not saved: note the table before you close the page.</p>
<div class=wrap><table><tr><th>Reader<th>Products read<th>Photos it failed<th>Code or price dropped by the second check<th>Wrong (your ticks)<th>Missed (your count)<th>Time a photo<th>Cost of 1,000 photos<th>Boxes</tr>{rows}</table></div>
{''.join(out)}<script>const add=()=>{{for(let n=0;n<{len(names)};n++){{document.getElementById('w'+n).textContent=document.querySelectorAll(`[data-w="${{n}}"]:checked`).length;
document.getElementById('m'+n).textContent=[...document.querySelectorAll(`[data-m="${{n}}"]`)].reduce((a,x)=>a+(+x.value||0),0)}}}};document.addEventListener('input',add);add()</script></html>"""


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folder", type=Path)
    ap.add_argument("--muse", action="store_true", help="also try Meta's Muse Ember (outside Malaysia)")
    a = ap.parse_args()
    files = sorted(f for f in a.folder.glob("*") if f.suffix.lower() in PHOTOS)[:20] if a.folder.is_dir() else []
    if not files:
        sys.exit("No JPEG, PNG or WebP photos in that folder.")
    names = [n for n in READERS if a.muse or n != "Muse Ember"]
    print(f"{len(files)} photos will be sent to ILMU" + (" and to Meta" if a.muse else "") + ". Type yes to go on: ", end="", flush=True)
    if input().strip().lower() != "yes":
        sys.exit("Nothing was sent.")
    keys = {"ILMU": os.environ.get("ILMU_API_KEY") or getpass.getpass("ILMU key (it stays hidden): ").strip()}
    if a.muse:
        keys["Muse"] = os.environ.get("META_API_KEY") or getpass.getpass("Meta key (it stays hidden): ").strip()
    if not all(keys.values()):
        sys.exit("A key is missing. Nothing was sent.")
    results = []
    with httpx.Client(timeout=httpx.Timeout(150, connect=15)) as http, ThreadPoolExecutor(len(names)) as pool:
        for f in files:
            photo = f.read_bytes()
            try:
                vision._prep(photo)
            except vision.VisionError as e:
                print(f"{f.name}: skipped, {e}")
                continue
            rs = list(pool.map(lambda n: read(n, keys[n.split()[0]], photo, PHOTOS[f.suffix.lower()], http), names))
            print(f.name + ": " + ", ".join(f"{r['name']} {r['err'] or str(len(r['items'])) + ' products'}" for r in rs), flush=True)
            results.append((f.name, photo, rs))
    if not results:
        sys.exit("No photo could be read.")
    to = ROOT / "pitch" / "photo-test" / f"result-{time.strftime('%Y%m%d-%H%M%S')}.html"
    to.parent.mkdir(parents=True, exist_ok=True)
    to.write_text(page(results), encoding="utf-8")
    print(f"Open this page and tick what is wrong: {to}")


if __name__ == "__main__":
    main()
