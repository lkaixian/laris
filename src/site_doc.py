"""A business's website as data (LARIS Websites, docs/WEBSITES.md): what may be in it, and what must be there before customers may see it.
Text is shown as text; kinds of sections and colours are fixed; no section takes an address except Links, and only of the sites in LINK_SITES.
The same model serves the editor, AI tools (src/api/mcp.py) and the older page editor of LARIS Desktop, so a draft may be unfinished: problems() says how."""
import re
from typing import Annotated, Literal
from urllib.parse import urlsplit
from uuid import UUID

from pydantic import BaseModel, Field, field_validator, model_validator

from . import shop_design
from .email_layout import contrast

MOST_SECTIONS, MOST_PAGES = 20, 20
SHOP_PHONE = r"^(\+?[0-9 ()-]{6,30})?$"
Colour = Annotated[str, Field(pattern=r"^#[0-9a-fA-F]{6}$")]
LINK_SITES = {"facebook.com": "Facebook", "instagram.com": "Instagram", "tiktok.com": "TikTok", "youtube.com": "YouTube", "youtu.be": "YouTube", "x.com": "X", "threads.net": "Threads",
              "threads.com": "Threads", "linkedin.com": "LinkedIn", "t.me": "Telegram", "xiaohongshu.com": "Xiaohongshu", "shopee.com.my": "Shopee", "shopee.sg": "Shopee", "lazada.com.my": "Lazada",
              "lazada.sg": "Lazada", "carousell.com.my": "Carousell", "carousell.sg": "Carousell", "mudah.my": "Mudah", "maps.app.goo.gl": "Google Maps", "g.page": "Google", "waze.com": "Waze"}


def link_name(url: str) -> str | None:
    """The name of the site an address leads to, or None when a page may not link there."""
    if len(url) > 300 or not re.fullmatch(r"https://[!-~]+", url):
        return None
    try:
        u = urlsplit(url)
        if u.username is not None or u.port:
            return None
    except ValueError:
        return None
    host = (u.hostname or "").rstrip(".")
    return next((name for site, name in LINK_SITES.items() if host == site or host.endswith("." + site)), None)


class Colours(BaseModel, extra="forbid"):
    background: Colour
    text: Colour
    accent: Colour  # buttons: this colour behind background-coloured words


class Heading(BaseModel, extra="forbid"):
    type: Literal["heading"]
    text: str = Field("", max_length=120)


class Para(BaseModel, extra="forbid"):
    type: Literal["text"]
    text: str = Field("", max_length=2000)


class BannerBlock(BaseModel, extra="forbid"):
    """The cover picture, here instead of at the top."""
    type: Literal["banner"]


class Products(BaseModel, extra="forbid"):
    type: Literal["products"]
    title: str = Field("", max_length=120)
    category: str | None = Field(None, max_length=200)  # null = every product shown in the shop
    items: list[UUID] = Field(default_factory=list, max_length=24)  # hand-picked, in this order; empty = by category


class Picture(BaseModel, extra="forbid"):
    """One picture, alone or beside a text."""
    type: Literal["image"]
    picture: UUID | Literal[""] = ""
    title: str = Field("", max_length=120)
    text: str = Field("", max_length=1000)
    side: Literal["left", "right", "full"] = "left"


class Gallery(BaseModel, extra="forbid"):
    type: Literal["gallery"]
    title: str = Field("", max_length=120)
    pictures: list[UUID] = Field(default_factory=list, max_length=12)


class Question(BaseModel, extra="forbid"):
    q: str = Field("", max_length=200)
    a: str = Field("", max_length=1000)


class Faq(BaseModel, extra="forbid"):
    type: Literal["faq"]
    title: str = Field("", max_length=120)
    items: list[Question] = Field(default_factory=list, max_length=12)


class Button(BaseModel, extra="forbid"):
    """Where it goes is picked from a list; the page makes the link itself. An owner cannot type an address here."""
    type: Literal["button"]
    text: str = Field("", max_length=60)
    action: Literal["enquire", "whatsapp", "products", "page"]
    page: str | None = Field(None, max_length=12)  # the id of a page, or "home"; only with action "page"


class Contact(BaseModel, extra="forbid"):
    """How to reach the business. Only these fields; the page builds tel:, WhatsApp and mail links from them itself."""
    type: Literal["contact"]
    phone: str = Field("", max_length=30, pattern=SHOP_PHONE)
    email: str = Field("", max_length=120, pattern=r"^([^@\s?&]+@[^@\s?&]+\.[^@\s?&]+)?$")
    address: str = Field("", max_length=300)
    hours: str = Field("", max_length=120)


class Column(BaseModel, extra="forbid"):
    picture: UUID | Literal[""] = ""
    title: str = Field("", max_length=80)
    text: str = Field("", max_length=400)


class Columns(BaseModel, extra="forbid"):
    """Two to four short texts side by side: services, steps, reasons."""
    type: Literal["columns"]
    title: str = Field("", max_length=120)
    items: list[Column] = Field(default_factory=list, max_length=4)


class Hours(BaseModel, extra="forbid"):
    days: str = Field("", max_length=60)
    time: str = Field("", max_length=60)


class OpeningHours(BaseModel, extra="forbid"):
    type: Literal["hours"]
    title: str = Field("", max_length=120)
    items: list[Hours] = Field(default_factory=list, max_length=10)
    note: str = Field("", max_length=300)


class Said(BaseModel, extra="forbid"):
    text: str = Field("", max_length=500)
    name: str = Field("", max_length=80)


class Reviews(BaseModel, extra="forbid"):
    """What customers said, typed by the owner, who answers for it."""
    type: Literal["reviews"]
    title: str = Field("", max_length=120)
    items: list[Said] = Field(default_factory=list, max_length=9)


class FormBlock(BaseModel, extra="forbid"):
    """One of the business's own LARIS Forms, inside the page."""
    type: Literal["form"]
    title: str = Field("", max_length=120)
    form: UUID | Literal[""] = ""


class Links(BaseModel, extra="forbid"):
    type: Literal["links"]
    title: str = Field("", max_length=120)
    links: list[Annotated[str, Field(max_length=300)]] = Field(default_factory=list, max_length=8)


class Look(BaseModel, extra="forbid"):
    font: Literal["modern", "classic"] = "modern"
    corners: Literal["square", "soft", "round"] = "soft"
    products: Literal["grid", "list", "large"] = "grid"
    header: Literal["left", "centre", "cover"] = "left"


Blocks = Annotated[list[Annotated[Heading | Para | BannerBlock | Products | Contact | Picture | Gallery | Faq | Button | Columns | OpeningHours | Reviews | FormBlock | Links,
                                  Field(discriminator="type")]], Field(max_length=MOST_SECTIONS)]
TAKEN = {"laris", "index", "home", "picture", "image"}


class Page(BaseModel, extra="forbid"):
    """A page beside the front page, at /shop/<name>/<address>."""
    id: str = Field(pattern=r"^[a-z0-9]{4,12}$")
    name: str = Field("", max_length=60)
    address: str = Field("", max_length=40, pattern=r"^([a-z0-9]([a-z0-9-]*[a-z0-9])?)?$")
    place: Literal["menu", "foot", "none"] = "menu"  # where the website links to it; none: only who has the address finds it, and search engines are told to leave it out
    description: str = Field("", max_length=200)  # for search engines and shared links
    blocks: Blocks = Field(default_factory=list)

    @field_validator("address")
    @classmethod
    def _free(cls, v: str) -> str:
        if v in TAKEN:
            raise ValueError("this address is used by LARIS: choose another")
        return v


class Site(BaseModel, extra="forbid"):
    show_logo: bool = False
    colors: Colours | None = None
    look: Look = Field(default_factory=Look)
    tagline: str = Field("", max_length=160)
    notice: str = Field("", max_length=200)
    search: bool = True
    cover: UUID | None = None  # a picture of POST /api/shop/pictures; null: the cover picture from the older editor, if there is one
    description: str = Field("", max_length=200)
    footer: str = Field("", max_length=300)
    blocks: Blocks = Field(default_factory=list)  # the front page
    pages: list[Page] = Field(default_factory=list, max_length=MOST_PAGES - 1)

    @model_validator(mode="after")
    def _own(self):
        for what in ("id", "address"):
            got = [v for p in self.pages if (v := getattr(p, what))]
            if len(got) != len(set(got)):
                raise ValueError(f"two pages have the same {what}")
        return self

    def all(self) -> list[tuple[str, str, list]]:
        """(id, name, sections) of every page, the front page first."""
        return [("home", "", self.blocks), *((p.id, p.name, p.blocks) for p in self.pages)]


BARE = {"show_logo": False, "colors": None, "blocks": [], "tagline": "", "notice": "", "search": True, "look": shop_design.LOOK}


def of(saved: dict | None) -> Site:
    """What the database holds, also from before LARIS Websites."""
    return Site.model_validate({**BARE, **(saved or {})})


def pictures(page: dict | None) -> set[str]:
    """The ids of the uploaded pictures a website uses (as saved)."""
    page = page or {}
    out = {page.get("cover")}
    for blocks in (page.get("blocks") or [], *(p["blocks"] for p in page.get("pages") or [])):
        for b in blocks:
            out |= {b.get("picture"), *(b.get("pictures") or []), *(x.get("picture") for x in (b.get("items") or []) if isinstance(x, dict))}
    return {str(x) for x in out if x}


SAYS = {  # what problems() found, for an AI tool; the editor has its own words (web/src/builder/SiteParts.tsx)
    "contrast": "the text and button colours must each stand out from the background (contrast at least 4.5 to 1)", "name": "the page needs a name", "address": "the page needs an address",
    "text": "write the text", "picture": "choose a picture", "pictures": "add at least one picture", "cover": "add a cover picture first, and place it only once on a page",
    "answers": "write every question and its answer", "phone": "a WhatsApp button needs a contact section with a phone number somewhere on the website", "page": "say which page the button opens",
    "form": "choose one of the business's forms that is published and open", "rows": "fill in or remove the empty rows", "links": "each link must be a full https address of: " + ", ".join(dict.fromkeys(LINK_SITES.values()))}


def problems(d: Site, cover: bool, forms: set[str]) -> list[tuple[str, int, str]]:
    """[(page id, which section counted from 0 or -1 for the page itself, code of SAYS)]: what stops this website from being published. `forms`: the ids customers can open now."""
    out = []
    if d.colors and min(contrast(d.colors.text, d.colors.background), contrast(d.colors.accent, d.colors.background)) < 4.5:
        out.append(("home", -1, "contrast"))
    phone = any(b.type == "contact" and b.phone.strip() for _, _, bs in d.all() for b in bs)
    ids = {i for i, _, _ in d.all()}
    for p in d.pages:
        out += [(p.id, -1, k) for k in ("name", "address") if not getattr(p, k).strip()]
    full = lambda *v: all(x.strip() for x in v)  # noqa: E731
    for pid, _, blocks in d.all():
        covers = 0
        for i, b in enumerate(blocks):
            covers += b.type == "banner"
            bad = {
                "heading": lambda: not full(b.text) and "text", "text": lambda: not full(b.text) and "text",
                "banner": lambda: (not cover or covers > 1) and "cover", "image": lambda: not b.picture and "picture", "gallery": lambda: not b.pictures and "pictures",
                "faq": lambda: not (b.items and all(full(x.q, x.a) for x in b.items)) and "answers",
                "button": lambda: "text" if not full(b.text) else "phone" if b.action == "whatsapp" and not phone else "page" if b.action == "page" and b.page not in ids else None,
                "columns": lambda: not (b.items and all(x.picture or full(x.title) or full(x.text) for x in b.items)) and "rows",
                "hours": lambda: not (b.items and all(full(x.days, x.time) for x in b.items)) and "rows", "reviews": lambda: not (b.items and all(full(x.text) for x in b.items)) and "rows",
                "form": lambda: str(b.form) not in forms and "form", "links": lambda: not (b.links and all(link_name(x) for x in b.links)) and "links",
            }.get(b.type, lambda: None)()
            if bad:
                out.append((pid, i, bad))
    return out
