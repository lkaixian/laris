"""The badge colours are written three times (server, website, desktop): the same names and values, and readable text along every gradient."""
import re
from itertools import product
from pathlib import Path

from src import license as lic

ROOT = Path(__file__).parent.parent
WEB = dict((k, (bg, ink)) for k, bg, ink in re.findall(r"(\w+): \['(#\w{6})', '(#\w+)', \{ en", (ROOT / "web/src/PlanBadge.tsx").read_text(encoding="utf-8")))


def _rgb(h):
    h = h[1:] if len(h) == 7 else "".join(c * 2 for c in h[1:])
    return [int(h[i:i + 2], 16) for i in (0, 2, 4)]


def _lum(rgb):
    return sum(w * (c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4) for w, c in zip((0.2126, 0.7152, 0.0722), (x / 255 for x in rgb)))


def _contrast(a, b):
    hi, lo = sorted((_lum(a), _lum(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def test_the_three_copies_are_the_same():
    assert set(WEB) == set(lic.COLORS) - {"none"}
    rust = {k: "#" + re.sub(r"0x|, ", "", v) for k, v in re.findall(r'"(\w+)" => \[(0x\w\w, 0x\w\w, 0x\w\w)\]', (ROOT / "desktop/src/style.rs").read_text(encoding="utf-8"))}
    assert rust == {k: bg for k, (bg, _) in WEB.items()}
    assert {k for k, (_, ink) in WEB.items() if ink != "#fff"} == lic.LIGHT


def test_text_is_readable_along_every_allowed_colour():
    pairs = [(a, b) for a, b in product(WEB, WEB) if a == b or lic.color_ok(f"{a}-{b}")]
    assert len(pairs) == 8 * 8 + 2 * 2  # the eight with white text among themselves, the two with dark text among themselves
    for a, b in pairs:
        (x, ink), (y, _) = WEB[a], WEB[b]
        assert all(_contrast([p + (q - p) * i / 20 for p, q in zip(_rgb(x), _rgb(y))], _rgb(ink)) >= 4.5 for i in range(21)), (a, b)


def test_what_is_not_a_colour():
    for bad in ("", "-", "blue-", "-blue", "blue-blue", "blue-none", "none-blue", "blue-yellow", "blue-red-pink", "#fff", None, ["blue"], 1):
        assert not lic.color_ok(bad), bad
