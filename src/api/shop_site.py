"""A business's own web pages in place of the LARIS shop page: one zip with HTML, CSS, JavaScript, pictures and fonts, served at /shop/<name>/.
LARIS fills in the words of WORDS and PRODUCT and repeats the part between <!-- products --> and <!-- /products -->; a script can read the same from
laris/shop.json. Nothing of it runs on the server (no PHP), and in the browser every page is sandboxed: it shares this address with LARIS sign-ins and
with other shops, so it gets no cookies or storage of ours, loads nothing from elsewhere and cannot send a form. Guide: web/src/help/support.ts, own-shop-website."""
import html
import io
import json
import re
import secrets
import zipfile
import zlib
from pathlib import Path
from urllib.parse import quote
from uuid import UUID

from fastapi import APIRouter, File, Request, UploadFile
from fastapi.responses import RedirectResponse, Response
from pydantic import BaseModel
from psycopg.types.json import Jsonb

from .. import auth, db, homepage, license as lic
from ..errors import ApiError
from . import storage
from .customer import SHOP_ITEMS, SHOP_PHONE, SHOWN
from .deps import Ctx, Depends, audit, read_ctx, reply, require_owner, throttle, write_ctx
from .routes import read_capped

r = APIRouter()
MAX_ZIP, MAX_ALL, MAX_FILE, MAX_FILES = 10_000_000, 15_000_000, 5_000_000, 300
KINDS = {k: v for k, v in homepage.KINDS.items() if k not in ("mp4", "webm", "xml")}  # a film needs an answer in parts, and belongs on a film site anyway
STARTER = Path(__file__).parent.parent / "shop_starter"
CSP = ("sandbox allow-scripts allow-forms allow-modals allow-downloads allow-popups allow-popups-to-escape-sandbox; default-src 'none'; script-src 'self' 'unsafe-inline'; "
       "style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self' data:; connect-src 'self'; form-action 'none'; base-uri 'none'; object-src 'none'; frame-ancestors 'none'")
WORDS = ("shop.name", "shop.tagline", "shop.notice", "shop.phone", "shop.whatsapp", "shop.email", "shop.address", "shop.hours", "shop.logo", "shop.enquiry")
PRODUCT = ("product.name", "product.category", "product.sizes", "product.image", "product.enquiry")
TOKEN = re.compile(r"\{\{\s*((?:shop|product)\.[a-z]+)\s*\}\}")
# [^<>] and "or the end": a page is up to 5 MB and anybody's, so a start without its end must not be looked for from every place again
BLOCK = re.compile(r"<!--\s*products\b([^<>]*?)-->(.*?)(<!--\s*/products\s*-->|\Z)", re.S)
OPTION = re.compile(r'(category|limit)="([^"]*)"')
OUTSIDE = re.compile(r"""(?:<(?:script|img|link|iframe|source)\b[^<>]*?\b(?:src|href)=["']|url\(["']?|@import\s+["'])(?:https?:)?//([^/"')\s]+)""", re.I)
ROOTED = re.compile(r"""\b(?:src|href)=["']/(?!/|#|api/)""", re.I)
# A shop never needs these: a page under our address that has them is after somebody's account or card
STEALS = re.compile(r"""type\s*[=:]\s*\\?["']?password\b|autocomplete\s*=\s*\\?["']?(?:current-password|new-password|one-time-code|cc-)""", re.I)
NOTHING = "data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7"  # one clear dot: a product without a picture


def dress(h) -> None:
    """Called for every answer of this module's pages (src/app.py)."""
    h["Content-Security-Policy"] = CSP
    h["Access-Control-Allow-Origin"] = "*"  # to a sandboxed page its own files are another site's: its fonts, modules and shop.json need this. All of it is public


# ---------- reading the upload ----------
def unpack(data: bytes) -> tuple[dict[str, bytes], list[str]]:
    """The zip's files that a browser can use -> ({path: content}, paths left out)."""
    try:
        z = zipfile.ZipFile(io.BytesIO(data))
        infos = [i for i in z.infolist() if not i.is_dir()]
        if len(infos) > 5000:
            raise ApiError(422, "bad_site", f"at most {MAX_FILES} files")
        names = {}
        for i in infos:
            parts = i.filename.replace("\\", "/").split("/")
            if any(p.startswith(".") or p in ("", "__MACOSX") for p in parts):
                continue  # .git, .DS_Store and the like, and every way out of the folder
            names["/".join(parts)] = i
        tops = {n.split("/")[0] for n in names}
        if len(tops) == 1 and all("/" in n for n in names):  # the zip holds one folder with everything in it
            names = {n.split("/", 1)[1]: i for n, i in names.items()}
        files, left, total = {}, [], 0
        for n, i in names.items():
            if n.rsplit(".", 1)[-1].lower() not in KINDS or len(n) > 200 or n.startswith("laris/") or re.search(r"[\x00-\x1f:?#]", n):
                left.append(n[:200])
                continue
            with z.open(i) as f:
                files[n] = f.read(MAX_FILE + 1)  # not the size the zip claims
            total += len(files[n])
            if len(files[n]) > MAX_FILE:
                raise ApiError(413, "too_large", "one of the files is over 5 MB")
            if len(files) > MAX_FILES or total > MAX_ALL:
                raise ApiError(413, "too_large", f"at most {MAX_FILES} files and 15 MB together")
    except (zipfile.BadZipFile, zlib.error, RuntimeError, NotImplementedError, OSError, ValueError, EOFError):  # RuntimeError: a zip with a password
        raise ApiError(422, "bad_site", "send your website as one .zip file without a password") from None
    if bad := next((n for n, b in files.items() if n.lower().endswith((".html", ".htm", ".js", ".mjs")) and STEALS.search(b.decode("utf-8", "replace"))), None):
        raise ApiError(422, "asks_secret", f"{bad} asks for a password, one-time code or card number. A shop website may not.")
    if "index.html" not in files:
        raise ApiError(422, "bad_site", "the zip needs a page named index.html, not inside a deeper folder")
    return files, left


def notes(files: dict[str, bytes], left: list[str], enquiry: bool) -> dict:
    """What the owner should look at. Codes and file names; the page puts them in words."""
    pages, both = {}, {}
    for n, b in files.items():
        if n.endswith((".html", ".htm", ".css")):
            both[n] = b.decode("utf-8", "replace")
            if not n.endswith(".css"):
                pages[n] = both[n]
    used = {w for t in pages.values() for w in TOKEN.findall(t)}
    out = {"left_out": left[:50], "unknown": sorted(used - {*WORDS, *PRODUCT})[:50], "outside": sorted({h for t in both.values() for h in OUTSIDE.findall(t)})[:50],
           "rooted": [n for n, t in pages.items() if ROOTED.search(t)][:50], "not_utf8": [n for n, t in pages.items() if "\ufffd" in t][:50],
           "no_enquiry": not enquiry and bool(used & {"shop.enquiry", "product.enquiry"})}
    return {k: v for k, v in out.items() if v}


# ---------- filling in a page ----------
def _values(c, t: dict, base: str) -> tuple[dict, list[dict]]:
    s = c.execute("select shop_page, logo_data_url, issuer_phone, issuer_email, address from tenants where id=%s", (t["id"],)).fetchone()
    page = s["shop_page"] or {}
    said = next((b for b in page.get("blocks", []) if b["type"] == "contact"), None) or {"phone": s["issuer_phone"], "email": s["issuer_email"], "address": s["address"]}
    phone = said.get("phone") or ""
    phone = phone if re.fullmatch(SHOP_PHONE, phone) else ""
    ask = f"/api/public/enquire/{t['web_form_token']}" if t["web_form_token"] else ""
    shop = {"name": t["business"], "tagline": page.get("tagline"), "notice": page.get("notice"), "phone": phone, "email": said.get("email"), "address": said.get("address"),
            "whatsapp": phone and "https://wa.me/" + re.sub(r"^(60)?0", "60", re.sub(r"^00", "", re.sub(r"\D", "", phone))), "hours": said.get("hours"), "logo": s["logo_data_url"] or NOTHING, "enquiry": ask}
    items = [{"id": str(x["id"]), "name": x["description"], "category": x["category"] or "", "sizes": x["sizes"] or [], "image": f"{base}laris/{x['id']}" if x["picture"] else "",
              "enquiry": ask and f"{ask}?about={quote(x['description'][:200], safe='')}"} for x in c.execute(SHOP_ITEMS, (t["id"],))]
    return {k: v or "" for k, v in shop.items()}, items


def fill(text: str, shop: dict, items: list[dict]) -> str:
    def words(part: str, of: str, got: dict) -> str:
        def one(m):
            of2, key = m[1].split(".")
            return html.escape(got[key]) if of2 == of and m[1] in (WORDS if of == "shop" else PRODUCT) else m[0]
        return TOKEN.sub(one, part)

    def block(m):
        if not m[3]:
            return m[0]  # no end mark: left as it is
        opt = {k: html.unescape(v) for k, v in OPTION.findall(m[1])}
        rows = [x for x in items if not opt.get("category") or x["category"].casefold() == opt["category"].casefold()]
        rows = rows[:int(opt["limit"])] if re.fullmatch(r"\d{1,4}", opt.get("limit", "")) else rows
        return "".join(words(m[2], "product", {**x, "sizes": ", ".join(x["sizes"]), "image": x["image"] or NOTHING}) for x in rows)
    return words(BLOCK.sub(block, text), "shop", shop)


# ---------- the pages, for everybody ----------
@r.get("/shop", include_in_schema=False)
@r.get("/shop/", include_in_schema=False)
def no_name():
    return RedirectResponse("/#/shop/")


@r.get("/shop/{key}", include_in_schema=False)
def slash(key: str):
    return RedirectResponse(f"/shop/{quote(key, safe='')}/")  # without the slash, addresses inside the page would point one folder up


@r.api_route("/shop/{key}/{path:path}", methods=["GET", "HEAD"], include_in_schema=False)
def page(key: str, path: str, request: Request):
    throttle(f"shopsite:{auth.caller(request)}", 1500, 600, "Too many requests. Try again later.")
    if not re.fullmatch(r"[A-Za-z0-9_-]{3,64}", key):
        return RedirectResponse("/#/shop/")
    with db.tx("staff", "public:web", tenant=db.ALL_TENANTS) as c:
        t = c.execute("""select t.id, coalesce(t.display_name, t.name) as business, t.web_form_token, s.preview = %(k)s as preview from shop_sites s join tenants t on t.id = s.tenant_id
                         where s.preview = %(k)s or (s.live and t.shop_token is not null and (t.shop_token = %(k)s or t.shop_slug = %(k)s))""", {"k": key}).fetchone()
        if not t:
            from . import websites
            return websites.shell(key, path, request)  # the pages made in LARIS, or the words for a shop that is not there
        db.enter(c, t["id"])
        if lic.shut(c, t["id"]):
            return RedirectResponse(f"/#/shop/{key}")
        request.state.shop_site = True
        base, keep = f"/shop/{key}/", {"Cache-Control": "no-store" if t["preview"] else "no-cache"}
        if path == "laris/shop.json":
            shop, items = _values(c, t, base)
            return Response(json.dumps({"shop": shop, "products": items}, ensure_ascii=False), media_type="application/json", headers=keep)
        if path.startswith("laris/"):
            return _picture(c, t, path[6:])
        read = lambda p: (c.execute("select content from shop_site_files where tenant_id=%s and path=%s", (t["id"], p)).fetchone() or {}).get("content")  # noqa: E731
        name, status = path if path and not path.endswith("/") else path + "index.html", 200
        data = read(name)
        if data is None and not path.endswith("/") and read(path + "/index.html") is not None:
            return RedirectResponse(f"{base}{quote(path)}/")
        if data is None and "." not in path.rsplit("/", 1)[-1]:  # /about for about.html
            name, data = path + ".html", read(path + ".html")
        if data is None:
            name, status, data = "404.html", 404, read("404.html") or b"This page is not here."
        kind = name.rsplit(".", 1)[-1].lower()
        data = bytes(data)
        if kind in ("html", "htm"):
            data = fill(data.decode("utf-8", "replace"), *_values(c, t, base)).encode("utf-8")
        elif not t["preview"]:
            keep = {"Cache-Control": "public, max-age=300"}
        return Response(data, status, media_type=KINDS[kind], headers=keep)


def _picture(c, t: dict, item: str) -> Response:
    try:
        x = c.execute(f"select i.cutout, i.crop, i.crop_mime from listing_items i where i.tenant_id=%s and i.id=%s and {SHOWN}", (t["id"], UUID(item))).fetchone()
    except ValueError:
        x = None
    if not x or not (x["cutout"] or x["crop"]):
        return Response("No picture.", 404, media_type="text/plain")
    return Response(bytes(x["cutout"] or x["crop"]), media_type="image/png" if x["cutout"] else x["crop_mime"], headers={"Cache-Control": "public, max-age=300"})


# ---------- the owner's side ----------
def _most_pages(ctx: Ctx) -> int | None:
    """How many pages this plan takes in one upload; None = no limit. A bigger website that is already here stays when the plan becomes Free."""
    return (lic.limits(lic.status(ctx.conn, ctx.tenant_id)) or {}).get("site_pages") if lic.configured() else None


def _state(ctx: Ctx) -> dict:
    s = ctx.conn.execute("""select s.live, s.preview, s.notes, s.uploaded_at, t.shop_token is not null as shop_open, coalesce(t.shop_slug, t.shop_token) as name,
                            (select count(*) from shop_site_files f where f.tenant_id = s.tenant_id) as files, (select coalesce(sum(octet_length(content)), 0)::bigint from shop_site_files f where f.tenant_id = s.tenant_id) as bytes
                            from shop_sites s join tenants t on t.id = s.tenant_id where s.tenant_id=%s""", (ctx.tenant_id,)).fetchone()
    return {"site": s and {**{k: s[k] for k in ("live", "shop_open", "notes", "uploaded_at", "files", "bytes")}, "preview": f"/shop/{s['preview']}/", "address": f"/shop/{s['name']}/" if s["name"] else None}, "pages": _most_pages(ctx)}


@r.get("/api/shop/site")
def get_site(ctx: Ctx = Depends(read_ctx)):
    require_owner(ctx)
    return reply(ctx, _state(ctx))


@r.get("/api/shop/site/starter")
def starter(ctx: Ctx = Depends(read_ctx)):
    """A small working website to begin with."""
    require_owner(ctx)
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(STARTER.iterdir()):
            z.writestr(f.name, f.read_bytes())
    return Response(out.getvalue(), media_type="application/zip", headers={"Content-Disposition": 'attachment; filename="shop-website.zip"'})


@r.put("/api/shop/site")
def upload_site(file: UploadFile = File(...), ctx: Ctx = Depends(write_ctx)):
    """Owner only. The whole website, in place of the one before. The first one waits until the owner shows it to customers."""
    require_owner(ctx)
    store(ctx, *unpack(read_capped(file, MAX_ZIP, "the zip is over 10 MB")))
    return reply(ctx, _state(ctx), 201)


def store(ctx: Ctx, files: dict[str, bytes], left: list[str]) -> None:
    """What unpack() let through becomes the website. The plan's pages and storage are checked here."""
    pages, most = sum(n.lower().endswith((".html", ".htm")) for n in files), _most_pages(ctx)
    if most is not None and pages > most:
        raise ApiError(422, "plan_pages", f"The Free plan takes a website of one page, and this one has {pages}. Put everything on index.html, or choose a bigger plan.")
    size = sum(map(len, files.values()))
    room = storage.limit(lic.status(ctx.conn, ctx.tenant_id)) if lic.configured() else None
    if room is not None:
        old = (_state(ctx)["site"] or {"bytes": 0})["bytes"]
        if sum(storage.measure(ctx.conn, ctx.tenant_id)["parts"].values()) - old + size > room:
            raise ApiError(413, "storage_full", "This website does not fit in the storage your plan has left.")
    form = ctx.conn.execute("select web_form_token is not null as y from tenants where id=%s", (ctx.tenant_id,)).fetchone()["y"]
    ctx.conn.execute("""insert into shop_sites(tenant_id, preview, notes) values (%s,%s,%s)
                        on conflict (tenant_id) do update set notes=excluded.notes, uploaded_at=now()""", (ctx.tenant_id, "p-" + secrets.token_urlsafe(24), Jsonb(notes(files, left, form))))
    ctx.conn.execute("delete from shop_site_files where tenant_id=%s", (ctx.tenant_id,))
    with ctx.conn.cursor() as cur:
        cur.executemany("insert into shop_site_files(tenant_id, path, content) values (%s,%s,%s)", [(ctx.tenant_id, n, b) for n, b in files.items()])
    storage.forget(ctx.tenant_id)
    audit(ctx, "tenants", ctx.tenant_id, f"shop website uploaded: {len(files)} files, {size:,} bytes")


class Live(BaseModel, extra="forbid"):
    live: bool


@r.post("/api/shop/site/live")
def set_live(body: Live, ctx: Ctx = Depends(write_ctx)):
    """Owner only. Customers see this website (true) or the LARIS shop page (false)."""
    require_owner(ctx)
    show(ctx, body.live)
    return reply(ctx, _state(ctx))


def show(ctx: Ctx, live: bool) -> None:
    if not ctx.conn.execute("update shop_sites set live=%s where tenant_id=%s returning live", (live, ctx.tenant_id)).fetchone():
        raise ApiError(404, "not_found", "upload your website first")
    audit(ctx, "tenants", ctx.tenant_id, f"own shop website {'shown to customers' if live else 'hidden, the LARIS shop page is back'}")


@r.delete("/api/shop/site")
def remove_site(ctx: Ctx = Depends(write_ctx)):
    require_owner(ctx)
    if not ctx.conn.execute("delete from shop_sites where tenant_id=%s returning tenant_id", (ctx.tenant_id,)).fetchone():
        raise ApiError(404, "not_found", "upload your website first")
    storage.forget(ctx.tenant_id)
    audit(ctx, "tenants", ctx.tenant_id, "shop website removed")
    return reply(ctx, _state(ctx))
