"""Ready-made looks and starter pages for the storefront: data only, sent to both editors (website and desktop) so they offer the same ones.
Every look keeps text and buttons at 4.5 to 1 or more against the background (tests/test_shop.py). Starter pages invent nothing about the
business: contact details come from its own settings, and a text left empty must be written by the owner before the page can be saved."""

LOOK = {"font": "modern", "corners": "soft", "products": "grid", "header": "left"}


def _d(id, en, ms, zh, ta, background, text, accent, **look):
    return {"id": id, "name": {"en": en, "ms": ms, "zh": zh, "ta": ta},
            "colors": {"background": background, "text": text, "accent": accent}, "look": {**LOOK, **look}}


DESIGNS = [
    _d("fresh", "Fresh", "Segar", "清新", "புதுமை", "#ffffff", "#14211b", "#0b6b4a"),
    _d("harbour", "Harbour", "Pelabuhan", "海港", "துறைமுகம்", "#f5f9fc", "#12263a", "#0b5cad", header="centre"),
    _d("clay", "Clay", "Tanah liat", "陶土", "களிமண்", "#fffaf3", "#33231a", "#a3400f", corners="round", products="large"),
    _d("heritage", "Heritage", "Warisan", "传统", "பாரம்பரியம்", "#fbf8f1", "#2a2620", "#7a2e2e", font="classic", corners="square", header="centre"),
    _d("bright", "Bright", "Ceria", "明亮", "பிரகாசம்", "#ffffff", "#1f1633", "#b3246b", corners="round"),
    _d("night", "Night", "Malam", "夜色", "இரவு", "#14181b", "#f2f5f4", "#5fd0a0"),
    _d("plain", "Plain", "Ringkas", "简约", "எளிமை", "#ffffff", "#111111", "#111111", corners="square", products="list"),
]

_OURS = {"en": "Our products", "ms": "Produk kami", "zh": "我们的产品", "ta": "எங்கள் பொருட்கள்"}
_ABOUT = {"en": "About us", "ms": "Tentang kami", "zh": "关于我们", "ta": "எங்களைப் பற்றி"}
_WORK = {"en": "Our work", "ms": "Hasil kerja kami", "zh": "我们的作品", "ta": "எங்கள் வேலைகள்"}
_ASKED = {"en": "Questions customers ask", "ms": "Soalan pelanggan", "zh": "常见问题", "ta": "வாடிக்கையாளர் கேள்விகள்"}


def templates(contact: dict) -> list[dict]:
    """Starter pages. A text given in four languages is chosen by the editor; `contact` is the business's own, from its settings."""
    products = {"type": "products", "title": _OURS, "category": None, "items": []}
    about = [{"type": "heading", "text": _ABOUT}, {"type": "text", "text": ""}]
    work = {"type": "gallery", "title": _WORK, "pictures": []}
    asked = {"type": "faq", "title": _ASKED, "items": [{"q": "", "a": ""}]}
    end = {"type": "contact", **contact}
    return [
        {"id": "catalogue", "name": {"en": "Product catalogue", "ms": "Katalog produk", "zh": "产品目录", "ta": "பொருள் பட்டியல்"}, "blocks": [products, end]},
        {"id": "services", "name": {"en": "Services and past work", "ms": "Servis dan hasil kerja", "zh": "服务与作品", "ta": "சேவைகளும் வேலைகளும்"}, "blocks": [*about, work, asked, end]},
        {"id": "full", "name": {"en": "Full page", "ms": "Halaman penuh", "zh": "完整页面", "ta": "முழுப் பக்கம்"}, "blocks": [*about, products, work, asked, end]},
    ]
