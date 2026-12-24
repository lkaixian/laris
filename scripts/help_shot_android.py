"""One picture of the Android app for a Support guide: the screen that is open on the emulator now, with a ring round the control the step names.
  python scripts/help_shot_android.py android-work-2-0 "Make a draft quote" [height] [top]
Walk the app there by hand first (mobile/README.md, a debug build against scripts/help_shots_server.py: sample data only). Same name rule as scripts/help_shots.mjs.
ADB = path of adb, SERIAL = which device."""
import io
import os
import re
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
WIDTH = 390                                      # the picture's width on the page; the file has twice as many pixels


def adb(*a):
    return subprocess.run([os.environ.get("ADB", "adb"), "-s", os.environ.get("SERIAL", "emulator-5554"), "exec-out", *a], capture_output=True, check=True, stdin=subprocess.DEVNULL).stdout


def main(name, words, height=520, top=None):
    screen = Image.open(io.BytesIO(adb("screencap", "-p"))).convert("RGB")
    screen = screen.crop((6, 0, screen.width - 6, screen.height))  # an emulator draws a thin line round its screen
    k = screen.width / WIDTH
    nodes = re.findall(r"<node [^>]*>", adb("uiautomator", "dump", "/dev/tty").decode("utf-8", "replace"))
    hits = [list(map(int, re.search(r'bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', n).groups())) for n in nodes if any(re.search(words, x) for x in re.findall(r'(?:text|content-desc|hint)="([^"]+)"', n))]
    if not hits:
        sys.exit(f"nothing on the screen says {words!r}")
    x0, y0, x1, y1 = min(hits, key=lambda b: ((b[2] - b[0]) * (b[3] - b[1]), b[1]))
    d, pad = ImageDraw.Draw(screen), 6 * k
    box = (max(x0 - pad, 5 * k), y0 - pad, min(x1 + pad, screen.width - 5 * k), y1 + pad)
    d.rounded_rectangle([box[0] - 2 * k, box[1] - 2 * k, box[2] + 2 * k, box[3] + 2 * k], 16 * k, outline="white", width=round(7 * k))
    d.rounded_rectangle(box, 14 * k, outline="#d9480f", width=round(3.5 * k))
    top = top * k if top is not None else max(38 * k, min((y0 + y1) / 2 - height * k / 2, screen.height - (height + 22) * k))  # without the phone's own status and gesture bars
    out = screen.crop((0, round(top), screen.width, round(top + height * k))).resize((WIDTH * 2, height * 2), Image.LANCZOS)
    out.save(ROOT / f"web/public/help/{name}.webp", quality=82, method=6)
    p = ROOT / "web/src/help/pictures.ts"
    text = p.read_bytes().decode()
    lines = {m[1]: m[0] for m in re.finditer(r"  '([^']+)': \[\d+,\d+\],", text)} | {name: f"  '{name}': [{WIDTH},{height}],"}
    nl = "\r\n" if "\r\n" in text else "\n"
    p.write_bytes((text[:text.index("{") + 1] + nl + nl.join(lines[x] for x in sorted(lines)) + nl + "}" + nl).encode())
    print(name, "ok")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], *map(int, sys.argv[3:5]))
