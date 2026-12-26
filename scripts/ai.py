"""The AI services of an own server: which ones, for what, in which order (src/ai_services.py). Run by `ai` of laris.cmd, laris.sh and laris.ps1, never by hand.
A key comes in LARIS_VALUE, never in the arguments. When the list changed, the last line is SAVE=<the new AI_SERVICES_KEYS>; the tool puts it into the settings
and starts LARIS again with it."""
import argparse
import io
import json
import os
import re
import sys
import wave
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src import ai_services as ai, ilmu, vision  # noqa: E402

MODELS = {ai.ILMU: {"text": ai.LLM_MODEL, "photo": ai.VISION_MODEL, "voice": ai.ASR_MODEL}}
USED_FOR = {"text": "messages", "photo": "photos", "voice": "voice"}


class Problem(Exception):
    pass


def picture() -> bytes:
    from PIL import Image, ImageDraw
    im, out = Image.new("RGB", (320, 120), "white"), io.BytesIO()
    ImageDraw.Draw(im).text((20, 40), "PLA filament  SKU 4711  RM 59.00", fill="black")
    im.save(out, "JPEG")
    return out.getvalue()


def silence() -> bytes:
    out = io.BytesIO()
    with wave.open(out, "wb") as w:
        w.setnchannels(1), w.setsampwidth(2), w.setframerate(16000), w.writeframes(bytes(32000))
    return out.getvalue()


def test(x: dict) -> list[str]:
    """What this service cannot do although it is meant to. Small real questions with made-up content."""
    wrong = []
    os.environ["AI_SERVICES_KEYS"] = ai.pack([{**x, "on": True, "limit": 0}])
    ai.count = lambda *a, **k: None  # a try-out is not work
    for kind, go in (("text", lambda: ilmu.extract_json("Two banners, please.", {"type": "object", "properties": {"quantity": {"type": "integer"}}, "required": ["quantity"]})),
                     ("photo", lambda: vision.describe_listing(picture(), "image/jpeg")), ("voice", lambda: ilmu.transcribe(silence(), "audio/wav"))):
        if x.get(kind):
            try:
                go()
                print(f"   {USED_FOR[kind]}: works ({x[kind]})")
            except (ilmu.IlmuError, vision.VisionError) as e:
                wrong.append(f"{USED_FOR[kind]} with {x[kind]}: {ai.reason(e)}")
                print(f"   {wrong[-1]}")
    return wrong


def find(services: list[dict], name: str) -> dict:
    got = [x for x in services if name.casefold() in (x["name"].casefold(), x["id"])]
    if not got:
        raise Problem(f"There is no AI service called {name}. The services here: {', '.join(x['name'] for x in services) or 'none'}.")
    return got[0]


def number(text: str) -> int:
    if not re.fullmatch(r"\d{1,7}", text):
        raise Problem("A number of calls a month is a whole number; 0 is none.")
    return int(text)


def fill(x: dict, a, services: list[dict]) -> None:
    if a.url is not None:
        url = {"ilmu": ai.ILMU}.get(a.url.lower(), a.url).strip().rstrip("/").removesuffix("/chat/completions")
        if why := ai.wrong_address(url):
            raise Problem(why)
        x["url"] = url
    for k in ai.KINDS:
        if (v := getattr(a, k)) is not None:
            x[k] = "" if v.strip() in ("-", "none") else v.strip()[:200]
    for k in ("limit", "warn"):
        if (v := getattr(a, k)) is not None:
            x[k] = number(v)
    if key := os.environ.get("LARIS_VALUE", "").strip():
        if re.search(r"\s", key) or not key.isascii():
            raise Problem("That key contains a space or a letter no key has. Copy it again.")
        x["key"] = key
    name = getattr(a, "new", None)
    if name:
        clean(name, [y for y in services if y is not x])
        x["name"] = name.strip()


def clean(name: str, others: list[dict]) -> None:
    if not 1 <= len(name.strip()) <= 60 or re.search(r"[\x00-\x1f\"']", name):
        raise Problem("Give the service a name of at most 60 letters, without quotes.")
    if any(y["name"].casefold() == name.strip().casefold() for y in others):
        raise Problem(f"There is an AI service called {name} already.")


def new_id(name: str, services: list[dict]) -> str:
    base, n = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:40] or "ai", 1
    while (i := base if n == 1 else f"{base}-{n}") in {x["id"] for x in services}:
        n += 1
    return i


def add(a, services: list[dict]) -> None:
    clean(a.name, services)
    x = {"id": new_id(a.name, services), "name": a.name.strip(), "url": "", "key": "", "on": True, "limit": 0, "warn": 0, "text": "", "photo": "", "voice": ""}
    fill(x, a, services)
    if not x["url"]:
        raise Problem("Give the address of the service: --url https://api.example.com/v1, or --url ilmu")
    if not any(x[k] for k in ai.KINDS):
        x |= MODELS.get(x["url"], {})
    if not any(x[k] for k in ai.KINDS):
        has = ai.models(x["url"], x["key"])
        raise Problem("Say what it is for: --text MODEL, --photo MODEL, --voice MODEL." + (f" This service has: {', '.join(has[:40])}." if has else ""))
    checked(x, a.anyway)
    services.append(x)
    print(f"{x['name']} is number {len(services)} in the list.")


def cloud(services: list[dict]) -> None:
    base = os.environ.get("LARIS_CLOUD_URL", "").rstrip("/")
    if not base:
        raise Problem("AI through LARIS Cloud needs the licence service: config set LARIS_CLOUD_URL https://larisniaga.com")
    try:
        ai.refresh()
    except Exception:  # noqa: BLE001
        raise Problem("Start LARIS first, then do this again.") from None
    if not ai._licence:
        raise Problem("Activate your licence key in LARIS first (Licence page), then do this again.")
    services[:] = [x for x in services if not x["url"].endswith("/api/cloud/v1")]
    services.insert(0, {"id": "laris-cloud", "name": "LARIS Cloud", "url": f"{base}/api/cloud/v1", "key": ai.LICENCE, "on": True, "limit": 0, "warn": 0,
                        "text": "chosen by LARIS", "photo": "chosen by LARIS", "voice": "chosen by LARIS"})
    print("AI now asks LARIS Cloud first, counted against your plan's monthly numbers.")


def checked(x: dict, anyway: bool) -> None:
    print(f"Trying {x['name']}:")
    if (wrong := [w for w in test(x) if not w.startswith("voice")]) and not anyway:  # a second of silence is an odd thing to be asked about
        raise Problem(f"Nothing was changed: {'; '.join(wrong)}. Save it all the same with --anyway.")


def move(services: list[dict], x: dict, to: str) -> None:
    i = services.index(x)
    services.remove(x)
    services.insert({"up": max(i - 1, 0), "down": i + 1, "first": 0, "last": len(services)}[to], x)


def show() -> None:
    r = ai.report()
    if not r:
        print("No AI service is set up. Add one: ai add NAME --url https://api.example.com/v1 --text MODEL")
    for n, x in enumerate(r, 1):
        print(f"{n}. {x['name']}, {x['url']}" + ("" if x["on"] else " (paused)"))
        print("   " + ("; ".join(f"{USED_FOR[k]}: {x[k]}" for k in ai.KINDS if x[k]) or "not used for anything"))
        print(f"   {x['used']} calls this month" + (f" of at most {x['limit']}" if x["limit"] else "") + (f", {x['failed']} failed" if x["failed"] else "")
              + (f"; you want to know from {x['warn']}" if x["warn"] else ""))
    for w in ai.warnings():
        print(f"LOOK: {w}")


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="ai", description="The AI services LARIS asks, from the first to the last; the next one is asked when one fails or its limit is reached.")
    p.add_argument("--json", action="store_true")
    s = p.add_subparsers(dest="do")
    for do, what in (("add", "one more service"), ("change", "a service in the list")):
        c = s.add_parser(do, help=what)
        c.add_argument("name")
        c.add_argument("--url", help="its address, for example https://api.openai.com/v1 or http://localhost:11434/v1; ilmu for ILMU")
        for k, w in ai.KINDS.items():
            c.add_argument(f"--{k}", metavar="MODEL", help=f"the model for {w}" + ("; none when it is not for them" if do == "change" else ""))
        c.add_argument("--limit", metavar="CALLS", help="at most this many calls a month, then the next service is asked; 0: no limit")
        c.add_argument("--warn", metavar="CALLS", help="tell me from this many calls a month; 0: never")
        c.add_argument("--anyway", action="store_true", help="save it although it did not answer")
        if do == "change":
            c.add_argument("--name", dest="new", metavar="NEW")
            c.add_argument("--move", choices=["up", "down", "first", "last"])
            c.add_argument("--on", action="store_true")
            c.add_argument("--off", action="store_true")
    for do, what in (("remove", "take a service out of the list"), ("test", "ask it something small")):
        s.add_parser(do, help=what).add_argument("name", nargs="?" if do == "test" else None)
    s.add_parser("models", help="the models a service has").add_argument("url")
    s.add_parser("cloud", help="ask LARIS Cloud first, counted against your plan")
    s.add_parser("own", help="your own ILMU key, for messages, photos and voice")
    return p


def main(argv: list[str]) -> int:
    a = parser().parse_args(argv)
    services = ai.listed()
    before = json.dumps(services)
    try:
        if a.do in ("test", None) or a.json:
            try:
                ai.refresh()
            except Exception:  # noqa: BLE001  LARIS or its database is off: the list is still worth showing
                pass
        if a.do == "add":
            add(a, services)
        elif a.do == "cloud":
            cloud(services)
        elif a.do == "own":
            if not os.environ.get("LARIS_VALUE", "").strip():
                raise Problem("usage: ai own <your ILMU API key>")
            services[:] = [x for x in services if x["url"] != ai.ILMU]
            add(argparse.Namespace(name="ILMU", url="ilmu", text=None, photo=None, voice=None, limit=None, warn=None, anyway=False), services)
            move(services, services[-1], "first")
        elif a.do == "models":
            if why := ai.wrong_address(a.url):
                raise Problem(why)
            has = ai.models(a.url, os.environ.get("LARIS_VALUE", "").strip())
            if not has:
                raise Problem("This service did not say which models it has. Is the address right, and the key?")
            print(json.dumps(has) if a.json else "\n".join(has))
        elif a.do == "change":
            x = find(services, a.name)
            was = {k: x.get(k) for k in ("url", "key", *ai.KINDS)}
            fill(x, a, services)
            if a.on or a.off:
                x["on"] = a.on
            if a.move:
                move(services, x, a.move)
            if was != {k: x.get(k) for k in was}:
                ai.refresh() if x["key"] == ai.LICENCE else None
                checked(x, a.anyway)
            print(f"{x['name']} is saved.")
        elif a.do == "remove":
            x = find(services, a.name)
            services.remove(x)
            print(f"{x['name']} is out of the list, and its key is gone from this server.")
        elif a.do == "test":
            bad = 0
            for x in [find(services, a.name)] if a.name else services:
                print(f"{x['name']}:")
                bad += bool(test(x))
            return bool(bad)
        else:
            if a.json:
                print(json.dumps({"services": ai.report(), "warnings": ai.warnings()}))
            else:
                show()
    except Problem as e:
        print(f"ERROR: {e}")
        return 1
    if json.dumps(services) != before:
        print("SAVE=" + ai.pack(services))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
