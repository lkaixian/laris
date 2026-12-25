"""Draws the LARIS icon family from the owner's two brand files. Run it again after either of them changes:  python scripts/make_icons.py
One mark (the price tag and the tick) on every tile; the tile's colour and the quiet shape behind the mark say which LARIS it is.
  Cloud: brand green, a cloud. Personal: sand, one computer. Enterprise: the purple of the Enterprise badge, a server. Setup files: the same tile in grey."""
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw

ROOT = Path(__file__).parent.parent
BRAND = ROOT / "web/public/brand"
N = 2048  # drawn at twice the size, then made smaller, so that edges are smooth
AMBER, CREAM, GREEN = "#F2AE30", "#FBF5E6", "#0E5C46"
FAMILY = {  # tile, shape behind, tag, tick, which shape
    "cloud": (GREEN, "#1F7A5F", AMBER, CREAM, "cloud"),
    "personal": ("#E6CF97", CREAM, AMBER, GREEN, "computer"),
    "enterprise": ("#4C1D95", "#6B3BBF", AMBER, CREAM, "server"),
    "enterprise-setup": ("#5B636E", "#757E8A", "#C3C9D1", "#FFFFFF", "server"),
}
ICO = [(s, s) for s in (16, 20, 24, 32, 40, 48, 64, 128, 256)]


def shape(kind: str) -> Image.Image:
    m = Image.new("L", (N, N))
    d = ImageDraw.Draw(m)

    def box(x0, y0, x1, y1, r=0, fill=255):
        d.rounded_rectangle([v * N / 100 for v in (x0, y0, x1, y1)], r * N / 100, fill)

    def ball(x, y, r, fill=255):
        d.ellipse([v * N / 100 for v in (x - r, y - r, x + r, y + r)], fill)
    if kind == "cloud":
        box(10, 46, 90, 80, 17)
        ball(29, 47, 16), ball(52, 36, 22), ball(74, 49, 14)
    elif kind == "computer":
        box(11, 15, 89, 72, 6), box(43, 72, 57, 82), box(30, 80, 70, 86, 3)
    else:
        for y in (13, 38.5, 64):
            box(12, y, 88, y + 23, 5), ball(80, y + 11.5, 2.6, 0), ball(72, y + 11.5, 2.6, 0)
    return m


def draw(name: str, behind: bool = True) -> Image.Image:
    tile, back, tag, tick, kind = FAMILY[name]
    card = Image.open(BRAND / "laris-app-icon.png").convert("RGBA").getchannel("A").resize((N, N), Image.LANCZOS)
    mark = Image.open(BRAND / "laris-mark.png").convert("RGBA")
    red, _, _, alpha = mark.split()
    is_tag = red.point(lambda v: 255 if v > 130 else 0)
    side = round(N * (0.655 if behind else 0.8))
    at = ((N - side) // 2, (N - side) // 2)
    im = Image.new("RGBA", (N, N), tile)
    if behind:
        im.paste(back, mask=shape(kind))
    for colour, part in ((tag, ImageChops.multiply(alpha, is_tag)), (tick, ImageChops.multiply(alpha, ImageChops.invert(is_tag)))):
        im.paste(Image.new("RGBA", (side, side), colour), at, part.resize((side, side), Image.LANCZOS))
    im.putalpha(card)
    return im


def small(name: str, px: int) -> Image.Image:
    return draw(name, behind=px > 32).resize((px, px), Image.LANCZOS)  # at tab and tray size only the tile and the mark can be seen


def ico(name: str, path: Path) -> None:
    ims = [small(name, s[0]) for s in ICO]
    ims[-1].save(path, format="ICO", sizes=ICO, append_images=ims[:-1])


if __name__ == "__main__":
    for n in ("cloud", "personal", "enterprise"):
        draw(n).resize((512, 512), Image.LANCZOS).save(BRAND / f"laris-{n}.png", optimize=True)
    ico("enterprise", ROOT / "enterprise/windows/laris.ico")
    ico("enterprise-setup", ROOT / "enterprise/windows/laris-setup.ico")
