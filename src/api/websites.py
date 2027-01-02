"""LARIS Websites (docs/WEBSITES.md): a business's website, made in the editor at /builder#/website or by an AI tool, and the pages its customers open.
What customers see is tenants.shop_page (src/site_doc.py); the owner works on a draft beside it (websites.draft), and nothing of it shows before Publish.
A website of their own files (src/api/shop_site.py) takes the place of these pages while it is live."""
import html
import re
import secrets
from contextlib import contextmanager
from pathlib import Path
from uuid import UUID

import psycopg
from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from psycopg.types.json import Jsonb
from pydantic import BaseModel, Field

from .. import auth, db, duitnow, license as lic, mailer, shop_design, site_doc
from ..errors import ApiError
from ..site_doc import Site
from .customer import SHOP_ITEMS, SHOWN, _shop, sweep_pictures
from .deps import JR, Ctx, Depends, audit, read_ctx, reply, require_owner, throttle, write_ctx

r = APIRouter()
WEB = lambda: mailer.base_url() or ""  # noqa: E731  a server without a set address gives addresses without it; the editor puts its own in front
MAX_VERSIONS = 50
DIST = Path(__file__).resolve().parents[2] / "web" / "dist" / "site.html"


# ---------- the draft ----------
def load(ctx: Ctx, lock: bool = False) -> dict:
    """{draft: Site, live: Site, ...}: the draft is what customers see until something is changed."""
    t = ctx.conn.execute("select shop_page, shop_banner is not null as banner, shop_token is not null as open, shop_slug, shop_token from tenants where id=%s" + (" for update" if lock else ""), (ctx.tenant_id,)).fetchone()
    w = ctx.conn.execute("select draft, preview, updated_at from websites where tenant_id=%s", (ctx.tenant_id,)).fetchone() or {"draft": None, "preview": None, "updated_at": None}
    live = site_doc.of(t["shop_page"])
    return {**t, **w, "live": live, "draft": site_doc.of(w["draft"]) if w["draft"] else live}


def put(ctx: Ctx, d: Site) -> None:
    ctx.conn.execute("""insert into websites(tenant_id, draft) values (%s,%s) on conflict (tenant_id) do update set draft=excluded.draft, updated_at=now()""",
                     (ctx.tenant_id, Jsonb(d.model_dump(mode="json"))))


def keep(ctx: Ctx, name: str = "") -> int:
    """The draft as it is now becomes a save point -> its number. The newest one is used again when nothing has changed since."""
    d = load(ctx, lock=True)["draft"].model_dump(mode="json")
    last = ctx.conn.execute("select number, name, draft from website_versions where tenant_id=%s order by number desc limit 1", (ctx.tenant_id,)).fetchone()
    if last and site_doc.of(last["draft"]).model_dump(mode="json") == d and not (name and last["name"]):
        if name:
            ctx.conn.execute("update website_versions set name=%s where tenant_id=%s and number=%s", (name, ctx.tenant_id, last["number"]))
        return last["number"]
    if ctx.conn.execute("select count(*) as n from website_versions where tenant_id=%s", (ctx.tenant_id,)).fetchone()["n"] >= MAX_VERSIONS:
        # the oldest one nobody named makes room, never a named one; publishing goes on even without room
        if not ctx.conn.execute("""delete from website_versions where tenant_id=%(t)s and number = (select min(number) from website_versions where tenant_id=%(t)s and name='') returning number""",
                                {"t": ctx.tenant_id}).fetchone() and name:
            raise ApiError(422, "too_many", f"At most {MAX_VERSIONS} save points. Delete one you no longer need.")
    n = (last["number"] if last else 0) + 1
    ctx.conn.execute("insert into website_versions(tenant_id, number, name, draft, made_by) values (%s,%s,%s,%s,%s)",
                     (ctx.tenant_id, n, name, Jsonb(d), ctx.user_id if isinstance(ctx.user_id, UUID) else None))
    return n


def most_pages(ctx: Ctx) -> int | None:
    return (lic.limits(lic.status(ctx.conn, ctx.tenant_id)) or {}).get("site_pages") if lic.configured() else None


def own_forms(ctx: Ctx) -> list[dict]:
    return ctx.conn.execute("""select id, coalesce(published, draft)->>'title' as title, published is not null and open as ready from forms where tenant_id=%s
                               order by updated_at desc""", (ctx.tenant_id,)).fetchall()


def what_is_missing(ctx: Ctx, d: Site, banner: bool) -> list[tuple[str, int, str]]:
    """Everything that stops publishing. Pictures are looked up too: one may have been cleared away since."""
    used = site_doc.pictures(d.model_dump(mode="json"))
    there = {str(x["id"]) for x in ctx.conn.execute("select id from shop_pictures where tenant_id=%s and id=any(%s::uuid[])", (ctx.tenant_id, list(used)))} if used else set()
    out = site_doc.problems(d, bool(d.cover) or banner, {str(f["id"]) for f in own_forms(ctx) if f["ready"]})
    if gone := used - there:
        if d.cover and str(d.cover) in gone:
            out.append(("home", -1, "cover"))
        for pid, _, blocks in d.all():
            out += [(pid, i, "picture") for i, b in enumerate(blocks) if site_doc.pictures({"blocks": [b.model_dump(mode="json")]}) & gone]
    return out


def publish(ctx: Ctx) -> None:
    now = load(ctx, lock=True)
    d = now["draft"]
    if bad := what_is_missing(ctx, d, now["banner"]):
        raise ApiError(422, "unfinished", "The website is not finished. The editor shows which part.", problems=[{"page": p, "section": i, "code": c} for p, i, c in bad[:50]])
    most = most_pages(ctx)
    if most is not None and 1 + len(d.pages) > most:
        raise ApiError(422, "plan_pages", "The Free plan takes a website of one page. Remove the other pages, or choose a bigger plan.")
    n = keep(ctx)
    ctx.conn.execute("update website_versions set published_at=now() where tenant_id=%s and number=%s", (ctx.tenant_id, n))
    ctx.conn.execute("update tenants set shop_page=%s where id=%s", (Jsonb(d.model_dump(mode="json")), ctx.tenant_id))
    ctx.conn.execute("update websites set draft=null, updated_at=now() where tenant_id=%s", (ctx.tenant_id,))
    sweep_pictures(ctx)
    audit(ctx, "tenants", ctx.tenant_id, "website published")


def set_preview(ctx: Ctx, on: bool) -> None:
    """An address that shows the draft to whoever has it. Switching it off and on again makes a new one."""
    if on:
        lic.gate("/api/website/publish", ctx)  # a limited account shows nothing new to anybody, this way neither
    ctx.conn.execute("""insert into websites(tenant_id, preview) values (%(t)s, %(p)s) on conflict (tenant_id)
                        do update set preview = case when %(on)s then coalesce(websites.preview, excluded.preview) end""",
                     {"t": ctx.tenant_id, "p": "p-" + secrets.token_urlsafe(24) if on else None, "on": on})
    audit(ctx, "tenants", ctx.tenant_id, f"website draft {'shared by a link' if on else 'no longer shared'}")


def where(now: dict) -> dict:
    """The addresses, as they are now."""
    name = now["shop_slug"] or now["shop_token"]
    return {"open": now["open"], "address": f"{WEB()}/shop/{name}/" if now["open"] else None, "preview": f"{WEB()}/shop/{now['preview']}/" if now["preview"] else None}


def state(ctx: Ctx) -> dict:
    now = load(ctx)
    at = where(now)
    own = ctx.conn.execute("select live from shop_sites where tenant_id=%s", (ctx.tenant_id,)).fetchone()
    return {"draft": now["draft"].model_dump(mode="json"), "changed": now["draft"] != now["live"], "published": now["shop_page"] is not None, "updated_at": now["updated_at"], **at,
            "qr": duitnow.svg(at["address"]) if at["address"] and mailer.base_url() else None, "most_pages": most_pages(ctx), "own_site": bool(own and own["live"])}


class DraftIn(BaseModel, extra="forbid"):
    draft: Site


class On(BaseModel, extra="forbid"):
    on: bool


class AddressIn(BaseModel, extra="forbid"):
    slug: str | None = Field(pattern=r"^[a-z0-9][a-z0-9-]{1,38}[a-z0-9]$")


class PointIn(BaseModel, extra="forbid"):
    name: str = Field(min_length=1, max_length=80)


@r.get("/api/website")
def website(ctx: Ctx = Depends(read_ctx)):
    """Everything the editor needs: the draft, what it can choose from, and the addresses."""
    require_owner(ctx)
    shop = {k: v for k, v in _shop(ctx).items() if k not in ("page", "path", "qr", "enabled", "items")}
    return reply(ctx, {**shop, **state(ctx), "forms": own_forms(ctx), "websites": shop_design.websites(shop["contact"])})


@r.put("/api/website")
def save(body: DraftIn, ctx: Ctx = Depends(write_ctx)):
    require_owner(ctx)
    load(ctx, lock=True)
    put(ctx, body.draft)
    return reply(ctx, state(ctx))


@r.post("/api/website/publish")
def publish_it(ctx: Ctx = Depends(write_ctx)):
    require_owner(ctx)
    publish(ctx)
    return reply(ctx, state(ctx))


@r.post("/api/website/preview")
def preview(body: On, ctx: Ctx = Depends(write_ctx)):
    require_owner(ctx)
    set_preview(ctx, body.on)
    return reply(ctx, state(ctx))


@r.put("/api/website/address")
def address(body: AddressIn, ctx: Ctx = Depends(write_ctx)):
    """Counts at once: an old address stops working."""
    require_owner(ctx)
    try:
        ctx.conn.execute("update tenants set shop_slug=%s where id=%s", (body.slug, ctx.tenant_id))
    except psycopg.errors.UniqueViolation:
        raise ApiError(409, "slug_taken", "That address is already taken. Choose another.")
    audit(ctx, "tenants", ctx.tenant_id, "website address changed")
    return reply(ctx, state(ctx))


# ---------- save points: the same answers as a form's (src/api/forms.py), so the editor shows both alike ----------
def _differs(old: dict | None, new: dict) -> dict:
    """What a save point changed, in the names of its pages ('' is the front page)."""
    of = lambda d: {"home": {"name": "", "blocks": d["blocks"]}, **{p["id"]: p for p in d["pages"]}} if d else {}  # noqa: E731
    was, now = of(old), of(new)
    return {"added": [p["name"] for i, p in now.items() if i not in was and old], "removed": [p["name"] for i, p in was.items() if i not in now], "changed": [p["name"] for i, p in now.items() if i in was and was[i] != p],
            "moved": [i for i in was if i in now] != [i for i in now if i in was], "other": bool(old) and any(new.get(k) != v for k, v in old.items() if k not in ("blocks", "pages"))}


def _versions(ctx: Ctx):
    rows = ctx.conn.execute("""select v.number, v.name, v.draft, v.at, v.published_at, coalesce(u.name, '') as by from website_versions v left join users u on u.id = v.made_by and u.tenant_id = v.tenant_id
                               where v.tenant_id=%s order by v.number""", (ctx.tenant_id,)).fetchall()
    now = load(ctx)
    for x in rows:
        x["draft"] = site_doc.of(x["draft"]).model_dump(mode="json")
    draft, live = now["draft"].model_dump(mode="json"), now["live"].model_dump(mode="json")
    newest = lambda d: next((x["number"] for x in reversed(rows) if x["draft"] == d), None)  # noqa: E731
    seen = newest(live) if now["shop_page"] is not None else None
    return reply(ctx, {"versions": [{**{k: x[k] for k in ("number", "name", "at", "by", "published_at")}, "live": x["number"] == seen, **_differs(old and old["draft"], x["draft"])}
                                    for old, x in zip([None, *rows], rows)][::-1], "current": newest(draft)})


@r.get("/api/website/versions")
def versions(ctx: Ctx = Depends(read_ctx)):
    require_owner(ctx)
    return _versions(ctx)


@r.post("/api/website/versions")
def save_point(body: PointIn, ctx: Ctx = Depends(write_ctx)):
    require_owner(ctx)
    n = keep(ctx, " ".join(body.name.split()))
    audit(ctx, "tenants", ctx.tenant_id, f"website save point {n} made")
    return _versions(ctx)


@r.get("/api/website/versions/{number}")
def version(number: int, ctx: Ctx = Depends(read_ctx)):
    """To go back to: the editor takes it as its next change, so that too can be undone."""
    require_owner(ctx)
    x = ctx.conn.execute("select draft from website_versions where number=%s and tenant_id=%s", (number, ctx.tenant_id)).fetchone()
    if not x:
        raise ApiError(404, "not_found", "save point not found")
    return reply(ctx, {"draft": site_doc.of(x["draft"]).model_dump(mode="json")})


@r.delete("/api/website/versions/{number}")
def drop_version(number: int, ctx: Ctx = Depends(write_ctx)):
    """What customers see is kept apart from the save points, so any of them may go."""
    require_owner(ctx)
    if not ctx.conn.execute("delete from website_versions where number=%s and tenant_id=%s returning number", (number, ctx.tenant_id)).fetchone():
        raise ApiError(404, "not_found", "save point not found")
    audit(ctx, "tenants", ctx.tenant_id, f"website save point {number} deleted")
    return _versions(ctx)


# ---------- for everybody ----------
def _gone() -> ApiError:
    return ApiError(404, "not_found", "This page is not available.")


@contextmanager
def visit(request: Request, key: str, what: str = "site", most: int = 600):
    """(connection, business, its website): what customers see at its own address while the shop is open, or the draft at the preview address."""
    throttle(f"{what}:{auth.caller(request)}", most, 600, "Too many requests. Try again later.")
    if not re.fullmatch(r"[A-Za-z0-9_-]{3,64}", key):
        raise _gone()
    with db.tx("staff", "public:web", tenant=db.ALL_TENANTS) as c:
        t = c.execute("""select t.id, coalesce(t.display_name, t.name) as business, t.web_form_token, t.shop_page, t.shop_banner, t.logo_data_url, w.draft, w.preview is not distinct from %(k)s as preview
                         from tenants t left join websites w on w.tenant_id = t.id
                         where w.preview = %(k)s or (t.shop_token is not null and (t.shop_token = %(k)s or t.shop_slug = %(k)s)) order by 8 desc limit 1""", {"k": key}).fetchone()
        if not t:
            raise _gone()
        db.enter(c, t["id"])
        if lic.shut(c, t["id"]):
            raise _gone()
        yield c, t, site_doc.of(t["preview"] and t["draft"] or t["shop_page"])


def find(d: Site, path: str):
    """The page at this address -> itself, None for the front page, or 404."""
    path = path.strip("/")
    if not path:
        return None
    p = next((p for p in d.pages if p.address == path), None)
    if not p:
        raise _gone()
    return p


@r.get("/api/public/shop/{key}")
def public_shop(key: str, request: Request, page: str = ""):
    """One page of the website, with what every page of it has."""
    with visit(request, key) as (c, t, d):
        if not t["preview"] and c.execute("select 1 from shop_sites where tenant_id=%s and live", (t["id"],)).fetchone():
            return JR({"site": f"/shop/{key}/"})  # its own website is shown instead; printed QR codes keep the old address
        p = find(d, page)
        blocks = [b.model_dump(mode="json") for b in (p.blocks if p else d.blocks)]
        forms = {str(x["id"]): x["slug"] for x in c.execute("select id, slug from forms where tenant_id=%s and open and published is not null", (t["id"],))} if any(b["type"] == "form" for b in blocks) else {}
        blocks = [{**b, "form": f"/f/{forms[b['form']]}"} if b["type"] == "form" else b for b in blocks if b["type"] != "form" or b["form"] in forms]
        for b in blocks:
            if b["type"] == "links":
                b["links"] = [{"url": x, "name": site_doc.link_name(x)} for x in b["links"] if site_doc.link_name(x)]
        items = [{k: x[k] for k in ("id", "description", "sizes", "category", "picture")} for x in c.execute(SHOP_ITEMS, (t["id"],))] if not p or any(b["type"] == "products" for b in blocks) else []
        contact = next((b for _, _, bs in d.all() for b in bs if b.type == "contact" and b.phone), None)
    cover = f"/api/public/shop/{key}/picture/{d.cover}" if d.cover else t["shop_banner"]
    return JR({"business": t["business"], "items": items, "colors": d.colors and d.colors.model_dump(), "blocks": blocks, "look": d.look.model_dump(), "tagline": d.tagline, "notice": d.notice, "search": d.search,
               "footer": d.footer, "phone": contact.phone if contact else "", "page": p and {"id": p.id, "name": p.name, "address": p.address}, "draft": t["preview"],
               "pages": [{"id": x.id, "name": x.name, "address": x.address, "place": x.place} for x in d.pages if x.address and x.name],
               "logo_url": t["logo_data_url"] if d.show_logo else None,
               "banner": cover if d.look.header == "cover" or any(b["type"] == "banner" for b in blocks) else None,
               "enquiry_url": f"/api/public/enquire/{t['web_form_token']}" if t["web_form_token"] else None})


@r.get("/api/public/shop/{key}/picture/{pic_id}")
def public_picture(key: str, pic_id: UUID, request: Request):
    """Only a picture the website uses, and only while it can be opened."""
    with visit(request, key, "shopimg") as (c, t, d):
        x = c.execute("select data from shop_pictures where id=%s and tenant_id=%s", (pic_id, t["id"])).fetchone() if str(pic_id) in site_doc.pictures(d.model_dump(mode="json")) else None
    if not x:
        raise ApiError(404, "not_found", "no picture")
    return Response(bytes(x["data"]), media_type="image/webp", headers={"Cache-Control": "public, max-age=3600"})


@r.get("/api/public/shop/{key}/image/{item_id}")
def public_image(key: str, item_id: UUID, request: Request):
    with visit(request, key, "shopimg") as (c, t, _):
        x = c.execute(f"select i.cutout, i.crop, i.crop_mime from listing_items i where i.tenant_id=%s and i.id=%s and {SHOWN}", (t["id"], item_id)).fetchone()
    if not x or not (x["cutout"] or x["crop"]):
        raise ApiError(404, "not_found", "no picture")
    return Response(bytes(x["cutout"] or x["crop"]), media_type="image/png" if x["cutout"] else x["crop_mime"])


# ---------- /shop/<name>/...: the page a browser, a search engine and a shared link get (called by src/api/shop_site.py when no own website is live)
BARE = '<!doctype html><html lang="en"><head><meta charset="utf-8"><title>LARIS</title></head><body><div id="root"></div></body></html>'  # a server whose website was not built (tests)


def _words(blocks: list) -> str:
    """The page's own words, for who reads it without a script."""
    e, out = html.escape, []
    for b in blocks:
        title = getattr(b, "title", "")
        out += [f"<h2>{e(title)}</h2>"] if title else []
        if b.type in ("heading", "text", "image"):
            out.append(f"<{'h2' if b.type == 'heading' else 'p'}>{e(b.text)}</{'h2' if b.type == 'heading' else 'p'}>" if b.text else "")
        elif b.type == "faq":
            out += [f"<h3>{e(x.q)}</h3><p>{e(x.a)}</p>" for x in b.items]
        elif b.type == "columns":
            out += [f"<h3>{e(x.title)}</h3><p>{e(x.text)}</p>" for x in b.items]
        elif b.type == "hours":
            out += [f"<p>{e(x.days)}: {e(x.time)}</p>" for x in b.items]
        elif b.type == "contact":
            out += [f"<p>{e(x)}</p>" for x in (b.phone, b.email, b.address, b.hours) if x]
    return "".join(out)


def shell(key: str, path: str, request: Request):
    try:
        with visit(request, key) as (c, t, d):
            try:
                p, status = find(d, path), 200
            except ApiError:
                p, status = None, 404
            item, asked = None, request.query_params.get("item", "")
            if re.fullmatch(r"[0-9a-f-]{36}", asked):
                item = c.execute(f"select i.id, i.description, i.category, (i.cutout is not null or length(i.crop) > 0) as picture from listing_items i where i.tenant_id=%s and i.id::text=%s and {SHOWN}", (t["id"], asked)).fetchone()
            names = [x["description"] for x in c.execute(SHOP_ITEMS, (t["id"],))] if not p and not item else []
    except ApiError as gone:  # not e: that name is html.escape below, and the Enterprise compiler cannot delete a name a generator uses
        if gone.status == 404:
            return RedirectResponse(f"/#/shop/{key}")  # its words for a shop that is not there, in the visitor's language
        raise
    e, base = html.escape, f"{WEB()}/shop/{key}/"
    title = f"{item['description']} · {t['business']}" if item else f"{p.name} · {t['business']}" if p else t["business"]
    says = (item["category"] or d.tagline or "") if item else (p.description if p else d.description) or d.tagline
    picture = f"{WEB()}/api/public/shop/{key}/image/{item['id']}" if item and item["picture"] else f"{WEB()}/api/public/shop/{key}/picture/{d.cover}" if d.cover else ""
    head = [f"<title>{e(title)}</title>", f'<meta property="og:title" content="{e(title)}">', '<meta property="og:type" content="website">', f'<meta property="og:site_name" content="{e(t["business"])}">',
            *([f'<meta name="description" content="{e(says)}">', f'<meta property="og:description" content="{e(says)}">'] if says else []),
            *([f'<meta property="og:image" content="{e(picture)}">', '<meta name="twitter:card" content="summary_large_image">'] if picture else []),
            '<meta name="robots" content="noindex">' if t["preview"] or status == 404 or (p and p.place == "none")
            else f'<link rel="canonical" href="{e(base + (p.address if p else ""))}">']
    menu = "".join(f'<li><a href="/shop/{e(key)}/{x.address}">{e(x.name)}</a></li>' for x in d.pages if x.place != "none" and x.address and x.name)
    body = f"<noscript><h1>{e(title)}</h1><p>{e(says)}</p>{_words(p.blocks if p else d.blocks)}<ul>{''.join(f'<li>{e(n)}</li>' for n in names)}</ul><ul>{menu}</ul></noscript>"
    try:
        page = DIST.read_text(encoding="utf-8")
    except OSError:
        page = BARE
    page = re.sub(r"<title>.*?</title>", lambda _: "".join(head), page, count=1, flags=re.S).replace('<div id="root"></div>', f'<div id="root"></div>{body}', 1)
    return HTMLResponse(page, status, headers={"Cache-Control": "no-store" if t["preview"] else "no-cache"})
