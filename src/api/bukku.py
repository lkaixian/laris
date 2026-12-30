"""Bukku: the selling side goes straight into the business's own Bukku company, through Bukku's official API (developers.bukku.my) and the owner's own token.

Sent: customers, invoices, money received, credit notes, money given back. Never a cost, never anything of another business, and nothing is read back into LARIS.
Nothing is sent twice: the document keeps its LARIS number in Bukku and is looked up by that number first, so an answer lost on the way is found again.
An invoice goes in as a draft and is opened only when Bukku's total equals ours to the cent. It never causes a second e-invoice (NORMAL or EXTERNAL, never VALIDATE)."""
import logging
import re
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

import httpx
from fastapi import APIRouter
from psycopg.types.json import Jsonb
from pydantic import BaseModel, Field

from .. import mailer, pipeline, tgbots
from ..error_words import say
from ..errors import ApiError
from .deps import Ctx, Depends, audit, read_ctx, reply, require_owner, require_perm, throttle, write_ctx

log = logging.getLogger(__name__)
r = APIRouter(prefix="/api")
CENT, BATCH = Decimal("0.01"), 5  # BATCH: documents in one request, each up to five calls; the page asks again until nothing is left
METHODS = ("cash", "transfer", "duitnow", "cheque", "card", "other")
PATH = {"invoice": "invoices", "payment": "payments", "credit_note": "credit_notes", "refund": "refunds"}


class NotYet(Exception):
    """What this one belongs to is not open in Bukku yet; it waits, and that is not a problem."""


class Refused(Exception):
    """Bukku did not accept one document; the text is for the owner. The others go on."""


def call(conf: dict, method: str, path: str, **kw) -> dict:
    """ApiError when Bukku as a whole does not work (stop), Refused when it is about this one thing. The reply is never logged: it can echo a customer."""
    host = "https://api.staging.bukku.dev" if conf["staging"] else "https://api.bukku.my"
    try:
        x = httpx.request(method, host + path, timeout=15, headers={"Authorization": f"Bearer {conf['token']}", "Company-Subdomain": conf["subdomain"], "Accept": "application/json"}, **kw)
    except httpx.HTTPError as e:
        log.warning("bukku failed: %s", type(e).__name__)
        raise ApiError(503, "bukku_unreachable", "Bukku could not be reached. Try again in a minute.") from None
    if x.status_code == 401:
        raise ApiError(422, "bukku_rejected", "Bukku refused the token. Check the token and the company address, and that API Access is on.")
    if x.status_code == 429:
        raise ApiError(429, "bukku_busy", "Bukku asks us to wait a minute. Then press again.")
    if x.status_code >= 500:
        raise ApiError(503, "bukku_unreachable", "Bukku could not be reached. Try again in a minute.")
    try:
        got = x.json()
    except ValueError:
        got = None
    if x.status_code >= 400 or not isinstance(got, dict):
        log.warning("bukku %s: HTTP %s", method, x.status_code)
        said = got.get("message") if isinstance(got, dict) else None
        raise Refused(f"Bukku: {said}"[:300] if isinstance(said, str) and said else f"Bukku: HTTP {x.status_code}")
    return got


def conf_of(ctx: Ctx, lock=False) -> dict:
    c = ctx.conn.execute("select * from tenant_bukku where tenant_id=%s" + (" for update" if lock else ""), (ctx.tenant_id,)).fetchone()
    if not c:
        raise ApiError(409, "bukku_off", "Connect your Bukku company first.")
    return {**c, "token": tgbots.decrypt(c["token_enc"])}


def _lists(conf: dict) -> dict:
    """What the owner chooses from: income accounts, places money goes to, tax codes."""
    try:
        got = call(conf, "POST", "/v2/lists", json={"lists": ["accounts", "tax_codes", "payment_methods"]})
    except Refused as e:
        raise ApiError(422, "bukku_rejected", "Bukku refused the token. Check the token and the company address, and that API Access is on.") from e
    items = lambda k: [x for x in (got.get(k) or {}).get("items") or [] if not x.get("is_archived")]
    accounts = [y for x in items("accounts") for y in (x, *(x.get("children") or [])) if not y.get("is_archived")]
    name = lambda a: {"id": a["id"], "name": " ".join(str(v) for v in (a.get("code"), a.get("name")) if v)}
    return {"income": [name(a) for a in accounts if a.get("type") in ("income", "other_income")],
            "money": [name(a) for a in accounts if a.get("system_type") == "bank_cash" and a.get("currency_code") in (None, "MYR")],
            "tax": [{**name(t), "rate": str(t.get("rate") or 0)} for t in items("tax_codes")]}


# ---------------------------------------------------------------- settings (owner)
class BukkuIn(BaseModel, extra="forbid"):
    subdomain: str = Field(min_length=1, max_length=120)  # mycompany, or the whole address mycompany.bukku.my
    token: str = Field(min_length=20, max_length=2000)
    staging: bool = False


class Choices(BaseModel, extra="forbid"):
    income: int
    tax: int | None = None
    cash: int | None = None
    transfer: int | None = None
    duitnow: int | None = None
    cheque: int | None = None
    card: int | None = None
    other: int | None = None
    start_on: date


def _out(ctx: Ctx) -> dict:
    c = ctx.conn.execute("select subdomain, staging, start_on, choices from tenant_bukku where tenant_id=%s", (ctx.tenant_id,)).fetchone()
    return {"configured": bool(c), **({**c, "ready": bool(c["choices"].get("income"))} if c else {})}


@r.get("/settings/bukku")
def get_settings(ctx: Ctx = Depends(read_ctx)):
    require_perm(ctx, "record_payments")
    return reply(ctx, _out(ctx))


@r.put("/settings/bukku")
def put_settings(body: BukkuIn, ctx: Ctx = Depends(write_ctx)):
    """Save the owner's own token (encrypted, never shown again) after trying it once."""
    require_owner(ctx)
    sub = re.sub(r"^https?://", "", body.subdomain.strip().lower()).split("/")[0].split(".")[0]
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,61}", sub) or not re.fullmatch(r"[\x21-\x7e]+", body.token.strip()):
        raise ApiError(422, "bad_key", "Copy the token from Bukku: Control Panel, Integrations. The company address is the part before .bukku.my.")
    if ctx.conn.execute("select currency from tenants where id=%s", (ctx.tenant_id,)).fetchone()["currency"] != "MYR":
        raise ApiError(409, "bukku_myr", "The link to Bukku works for a business in ringgit only.")
    throttle(f"bukku-keys:{ctx.tenant_id}", 10, 3600, "Too many attempts. Wait a while.")
    _lists({"subdomain": sub, "token": body.token.strip(), "staging": body.staging})
    old = ctx.conn.execute("select subdomain, staging from tenant_bukku where tenant_id=%s", (ctx.tenant_id,)).fetchone()
    if old and (old["subdomain"], old["staging"]) != (sub, body.staging):  # another company: its ids and accounts mean nothing there
        delete_settings(ctx)
    ctx.conn.execute("""insert into tenant_bukku(tenant_id, subdomain, token_enc, staging, start_on) values (%s,%s,%s,%s,%s)
                        on conflict (tenant_id) do update set token_enc=excluded.token_enc, updated_at=now()""",
                     (ctx.tenant_id, sub, tgbots.encrypt(body.token.strip()), body.staging, pipeline.today_my().replace(day=1)))
    audit(ctx, "tenant_bukku", ctx.tenant_id, f"Bukku connected ({sub})")  # the token is never logged
    return reply(ctx, _out(ctx))


@r.get("/settings/bukku/choices")
def get_choices(ctx: Ctx = Depends(read_ctx)):
    require_owner(ctx)
    return reply(ctx, _lists(conf_of(ctx)))


@r.put("/settings/bukku/choices")
def put_choices(body: Choices, ctx: Ctx = Depends(write_ctx)):
    require_owner(ctx)
    conf, picked = conf_of(ctx), body.model_dump(exclude={"start_on"}, exclude_none=True)
    lists = _lists(conf)
    for k, v in picked.items():
        if v not in {x["id"] for x in lists[k if k in ("income", "tax") else "money"]}:
            raise ApiError(422, "bad_choice", "That account is no longer in Bukku. Choose again.")
    if body.tax:
        picked["tax_rate"] = next(x["rate"] for x in lists["tax"] if x["id"] == body.tax)
    ctx.conn.execute("update tenant_bukku set choices=%s, start_on=%s, updated_at=now() where tenant_id=%s", (Jsonb(picked), body.start_on, ctx.tenant_id))
    audit(ctx, "tenant_bukku", ctx.tenant_id, f"Bukku accounts chosen, sending from {body.start_on}")
    return reply(ctx, _out(ctx))


@r.delete("/settings/bukku")
def delete_settings(ctx: Ctx = Depends(write_ctx)):
    """Forget the token and what was sent. What is in Bukku stays there; connected again, it is found by its number."""
    require_owner(ctx)
    ctx.conn.execute("delete from bukku_sent where tenant_id=%s", (ctx.tenant_id,))
    ctx.conn.execute("delete from tenant_bukku where tenant_id=%s", (ctx.tenant_id,))
    audit(ctx, "tenant_bukku", ctx.tenant_id, "Bukku disconnected")
    return reply(ctx, {"configured": False})


# ---------------------------------------------------------------- what is still to go
# In this order: an invoice before its payment, a credit note before the money given back. A document made and taken back before it was sent never goes.
DUE = """
with me as (select %(t)s::uuid as t, %(from)s::date as start_on),
d as (select x.*, (x.issued_at at time zone current_setting('TimeZone'))::date as on_day from deal_docs x, me where x.tenant_id = me.t and x.kind in ('invoice','credit_note')),
due as (
  select 1 as step, 'invoice' as kind, d.id as ref_id, d.doc_no, d.on_day, d.status = 'void' as undone, d.id as invoice_id, d.issued_at as made from d where d.kind = 'invoice'
  union all
  select 2, 'payment', p.id, coalesce((select r.doc_no from deal_docs r where r.payment_id = p.id and r.tenant_id = p.tenant_id limit 1), 'PAY-' || left(p.id::text, 8)), p.paid_on,
         exists (select 1 from payments u where u.reverses_payment_id = p.id and not u.is_refund),
         (select i.id from d i where i.job_id = p.job_id and i.kind = 'invoice' and i.status <> 'void' limit 1), p.created_at
  from payments p, me where p.tenant_id = me.t and p.reverses_payment_id is null
  union all
  select 3, 'credit_note', d.id, d.doc_no, d.on_day, d.status = 'void', (d.extra->>'invoice_id')::uuid, d.issued_at from d where d.kind = 'credit_note'
  union all
  select 4, 'refund', d.id, d.doc_no || '-R', (d.extra->'refund'->>'paid_on')::date, d.status = 'void', (d.extra->>'invoice_id')::uuid, d.issued_at from d where d.kind = 'credit_note' and d.extra ? 'refund'
)
select due.*, s.bukku_id, s.state, s.note, i.state as invoice_state, iv.on_day < me.start_on as invoice_old, iv.doc_no as invoice_no, iv.total as invoice_total
from due cross join me left join bukku_sent s on s.tenant_id = me.t and s.kind = due.kind and s.ref_id = due.ref_id
left join bukku_sent i on i.tenant_id = me.t and i.kind = 'invoice' and i.ref_id = due.invoice_id left join d iv on iv.id = due.invoice_id
where (due.on_day >= me.start_on or due.kind <> 'invoice' and iv.on_day >= me.start_on) and case when due.undone then s.state in ('ready','draft') else s.state is null or s.state = 'problem' end
order by s.tried_at nulls first, due.step, due.made
"""


def _due(ctx: Ctx, conf: dict) -> tuple[list[dict], list[dict]]:
    """-> (can go now, waits). A payment waits until its order has an invoice that is open in Bukku; so does what follows an invoice left as a draft there."""
    rows = ctx.conn.execute(DUE, {"t": ctx.tenant_id, "from": conf["start_on"]}).fetchall()
    here = {x["ref_id"] for x in rows if x["kind"] == "invoice" and not x["undone"] and x["state"] is None}
    go = lambda x: x["kind"] == "invoice" or x["undone"] or x["invoice_state"] == "ready" or x["invoice_id"] in here or (x["invoice_old"] and x["invoice_state"] is None)
    return [x for x in rows if go(x)], [x for x in rows if not go(x)]


@r.get("/bukku")
def waiting(ctx: Ctx = Depends(read_ctx)):
    """What is still to go to Bukku, what waits for its invoice, what Bukku did not take, and what lies there as a draft because its total differs."""
    require_perm(ctx, "record_payments")
    (due, held), lang = _due(ctx, conf_of(ctx)), mailer.LANG.get()
    done = ctx.conn.execute("select count(*) filter (where state <> 'problem') n, max(tried_at) filter (where state <> 'problem') as last_at from bukku_sent where tenant_id=%s and kind <> 'contact'", (ctx.tenant_id,)).fetchone()
    drafts = ctx.conn.execute("select d.doc_no, s.note from bukku_sent s join deal_docs d on d.id = s.ref_id and d.tenant_id = s.tenant_id where s.tenant_id=%s and s.state='draft' order by s.tried_at desc limit 50", (ctx.tenant_id,)).fetchall()
    return reply(ctx, {"waiting": {k: sum(x["kind"] == k for x in due) for k in PATH}, "left": len(due), "held": len(held), "sent": done["n"], "last_at": done["last_at"],
                       "problems": [{"kind": x["kind"], "doc_no": x["doc_no"], "note": say(x["note"], lang)} for x in due if x["note"]][:50], "drafts": [{**x, "note": say(x["note"], lang)} for x in drafts]})


# ---------------------------------------------------------------- sending
def _money(x) -> Decimal:
    return Decimal(str(x or 0)).quantize(CENT, ROUND_HALF_UP)


def _find(conf: dict, kind: str, no: str) -> dict | None:
    """The document that already carries this number in Bukku, if any."""
    got = call(conf, "GET", f"/sales/{PATH[kind]}", params={"search": no, "page_size": 30})
    return next((x for x in got.get("transactions") or [] if x.get("number") == no and x.get("status") != "void"), None)


def _contact(ctx: Ctx, conf: dict, invoice_id) -> tuple[int, dict]:
    """The customer in Bukku: the one sent before, else one there with the same registration number or name, else a new one."""
    p = ctx.conn.execute("""select p.id, p.name, p.email, p.address, p.city, p.postcode, p.ssm_no, p.sst_no, p.tin from deal_docs d join jobs j on j.id = d.job_id and j.tenant_id = d.tenant_id
                            left join documents q on q.id = j.quote_id left join parties p on p.id = coalesce(q.party_id, j.party_id)
                            where d.id=%s and d.tenant_id=%s""", (invoice_id, ctx.tenant_id)).fetchone()
    if not p["id"]:
        p = {**p, "id": ctx.tenant_id, "name": "Walk-in customer"}
    old = ctx.conn.execute("select bukku_id from bukku_sent where tenant_id=%s and kind='contact' and ref_id=%s", (ctx.tenant_id, p["id"])).fetchone()
    if old:
        return old["bukku_id"], p
    same = lambda a, b: bool(a and b) and re.sub(r"\W+", "", str(a)).casefold() == re.sub(r"\W+", "", str(b)).casefold()
    code = "L-" + str(p["id"]).replace("-", "")[:12].upper()
    found = call(conf, "GET", "/contacts", params={"search": p["name"][:100], "page_size": 30}).get("contacts") or []
    hit = next((x for x in found if x.get("contact_code") == code), None) or next((x for x in found if same(x.get("reg_no"), p["ssm_no"])), None) \
        or next((x for x in found if same(x.get("legal_name"), p["name"]) and not (x.get("reg_no") and p["ssm_no"])), None)
    if not hit:
        new = {"entity_type": "MALAYSIAN_COMPANY" if p["ssm_no"] else "MALAYSIAN_INDIVIDUAL", "legal_name": p["name"][:100], "contact_code": code, "types": ["customer"]}
        if p["ssm_no"]:
            new |= {"reg_no_type": "BRN", "reg_no": p["ssm_no"]}
        new |= {k: v for k, v in (("tax_id_no", p["tin"]), ("sst_reg_no", p["sst_no"])) if v}
        if p["email"] and re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", p["email"]):
            new["emails"] = [p["email"]]
        if p["address"]:
            new["addresses"] = [{k: v for k, v in (("name", "Main"), ("street", p["address"][:255]), ("city", p["city"]), ("postcode", p["postcode"]), ("country_code", "MY"),
                                                   ("is_default_billing", True), ("is_default_shipping", True)) if v}]
        hit = call(conf, "POST", "/contacts", json=new)["contact"]
    _mark(ctx, "contact", p["id"], hit["id"], "ready")
    return hit["id"], p


def items(doc: dict, choices: dict) -> list[dict]:
    """Our frozen lines as Bukku's. Each line comes to the same cents there; where quantity times price would not, the line goes as one lot with its amount."""
    tax, rate, out, theirs = _money(doc["tax_total"]), Decimal(choices.get("tax_rate") or 0), [], Decimal(0)
    if tax and not choices.get("tax"):
        raise Refused("This document has SST. Choose your SST code for Bukku first.")
    for l in doc["lines"]:
        if l.get("is_header"):
            out.append({"type": "subtitle", "description": l["description"]})
            continue
        amount, qty, price, off = _money(l["amount"]), Decimal(l["qty"] or 0), Decimal(l["unit_price"] or 0), Decimal(l.get("discount_pct") or 0)
        four = lambda d: d == d.quantize(Decimal("0.0001"))
        x = {"type": None, "account_id": choices["income"], "description": l["description"], "quantity": float(qty), "unit_price": float(price)}
        if off:
            x["discount"] = f"{off.normalize():f}%"
        if not (qty > 0 and four(qty) and four(price) and _money(qty * price * (1 - off / 100)) == amount):
            x = {**x, "description": f"{l['description']} ({qty.normalize():f} {l.get('uom') or ''} x {price.normalize():f})", "quantity": 1, "unit_price": float(amount)}
            x.pop("discount", None)
        if tax:
            x["tax_code_id"] = choices["tax"]
            theirs += _money(amount * rate / 100)
        out.append(x)
    gap = doc["total"] - sum((_money(l["amount"]) for l in doc["lines"] if not l.get("is_header")), Decimal(0)) - theirs
    if abs(gap) > Decimal("0.10"):  # ponytail: an invoice with SST on some lines only ends here, since the frozen lines keep only the total SST
        raise Refused(f"The SST here ({tax}) is not what your Bukku SST code gives ({theirs}). Enter this one by hand.")
    return out + ([{"type": None, "account_id": choices["income"], "description": "Rounding", "quantity": 1, "unit_price": float(gap)}] if gap else [])


def _paid_into(choices: dict, method: str) -> int:
    if not choices.get(method):
        raise Refused(f"Choose which Bukku account gets money paid by {method}.")
    return choices[method]


def _build(ctx: Ctx, conf: dict, x: dict) -> dict:
    """What to send for one document that is not there yet."""
    ch, base = conf["choices"], {"number": x["doc_no"], "date": x["on_day"].isoformat(), "currency_code": "MYR", "exchange_rate": 1}
    base["contact_id"], p = _contact(ctx, conf, x["invoice_id"])
    balance = lambda: _money(call(conf, "GET", f"/sales/invoices/{x['invoice_bukku']}")["transaction"].get("balance"))
    if x["kind"] == "payment":
        pay = ctx.conn.execute("select amount, method, reference from payments where id=%s and tenant_id=%s", (x["ref_id"], ctx.tenant_id)).fetchone()
        due = min(pay["amount"], balance())
        return {**base, "amount": float(pay["amount"]), "status": "ready", **({"link_items": [{"target_transaction_id": x["invoice_bukku"], "apply_amount": float(due)}]} if due > 0 else {}),
                "deposit_items": [{"account_id": _paid_into(ch, pay["method"]), "amount": float(pay["amount"]), **({"number": pay["reference"]} if pay["reference"] else {})}]}
    d = ctx.conn.execute("""select d.lines, d.tax_total, d.total, d.extra, exists (select 1 from einvoice_submissions e where e.deal_doc_id = d.id and e.tenant_id = d.tenant_id and e.production
                            and e.status in ('submitted','valid')) as lhdn from deal_docs d where d.id=%s and d.tenant_id=%s""", (x["ref_id"], ctx.tenant_id)).fetchone()
    if x["kind"] == "refund":
        note = ctx.conn.execute("select bukku_id from bukku_sent where tenant_id=%s and kind='credit_note' and ref_id=%s and state='ready'", (ctx.tenant_id, x["ref_id"])).fetchone()
        if not note:
            raise NotYet
        back, amount = d["extra"]["refund"], float(d["extra"]["refund"]["amount"])
        return {**base, "status": "ready", "link_items": [{"target_transaction_id": note["bukku_id"], "apply_amount": amount}],
                "deposit_items": [{"account_id": _paid_into(ch, back["method"]), "amount": amount, **({"number": back["reference"]} if back.get("reference") else {})}]}
    base |= {"tax_mode": "exclusive", "status": "draft", "billing_party": "\n".join(v for v in (p["name"], p["address"]) if v), "form_items": items(d, ch),
             "myinvois_action": "EXTERNAL" if d["lhdn"] else "NORMAL"}
    if x["kind"] == "invoice":
        return {**base, "payment_mode": "credit", "term_items": [{"date": d["extra"].get("due_on") or base["date"], "payment_due": "100%"}]}
    due = min(d["total"], balance())
    return {**base, "description": f"{d['extra'].get('invoice_no') or ''}: {d['extra'].get('reason') or ''}"[:250], **({"link_items": [{"target_transaction_id": x["invoice_bukku"], "apply_amount": float(due)}]} if due > 0 else {})}


def _mark(ctx: Ctx, kind: str, ref_id, bukku_id, state: str, note: str | None = None):
    ctx.conn.execute("""insert into bukku_sent(tenant_id, kind, ref_id, bukku_id, state, note, tried_at) values (%s,%s,%s,%s,%s,%s,clock_timestamp())
                        on conflict (tenant_id, kind, ref_id) do update set bukku_id=excluded.bukku_id, state=excluded.state, note=excluded.note, tried_at=excluded.tried_at""",
                     (ctx.tenant_id, kind, ref_id, bukku_id, state, note and note[:300]))


def _one(ctx: Ctx, conf: dict, x: dict) -> str:
    """Send, or take back, one document. -> its state in Bukku."""
    path = f"/sales/{PATH[x['kind']]}"
    if x["undone"]:
        call(conf, "PATCH", f"{path}/{x['bukku_id']}", json={"status": "void", "void_reason": "Cancelled in LARIS"})
        _mark(ctx, x["kind"], x["ref_id"], x["bukku_id"], "void")
        return "void"
    if x["kind"] != "invoice":  # the invoice may have gone in a moment ago
        i = ctx.conn.execute("select bukku_id, state from bukku_sent where tenant_id=%s and kind='invoice' and ref_id=%s", (ctx.tenant_id, x["invoice_id"])).fetchone()
        if not i and x["invoice_old"]:  # older than the start date: the owner's own books have it, if it carries our number
            old = _find(conf, "invoice", x["invoice_no"])
            if not old or _money(old.get("amount")) != x["invoice_total"] or old.get("status") != "ready":
                raise Refused(f"Invoice {x['invoice_no']} is older than your start date and is not in Bukku with this number. Choose an earlier start date, or enter this one by hand.")
            _mark(ctx, "invoice", x["invoice_id"], old["id"], "ready")
            i = {"bukku_id": old["id"], "state": "ready"}
        if not i or i["state"] != "ready":
            raise NotYet
        x = {**x, "invoice_bukku": i["bukku_id"]}
    total = ctx.conn.execute({"payment": "select amount as n from payments where id=%s and tenant_id=%s", "refund": "select (extra->'refund'->>'amount')::numeric as n from deal_docs where id=%s and tenant_id=%s"}
                             .get(x["kind"], "select total as n from deal_docs where id=%s and tenant_id=%s"), (x["ref_id"], ctx.tenant_id)).fetchone()["n"]
    there = _find(conf, x["kind"], x["doc_no"])
    if there and _money(there.get("amount")) != total:
        raise Refused(f"Bukku already has another document with the number {x['doc_no']}.")
    made = there or call(conf, "POST", path, json=_build(ctx, conf, x))["transaction"]
    if x["kind"] in ("payment", "refund"):
        state, note = "ready", None
    elif _money(made.get("amount")) != total:
        state, note = "draft", f"Bukku's total is {_money(made.get('amount'))}, ours is {total}. It is a draft there: check it and open it by hand."
    else:
        if made.get("status") != "ready":
            call(conf, "PATCH", f"{path}/{made['id']}", json={"status": "ready"})
        state, note = "ready", None
    _mark(ctx, x["kind"], x["ref_id"], made["id"], state, note)
    return state


@r.post("/bukku/send")
def send(ctx: Ctx = Depends(write_ctx)):
    """Send the next few documents. -> {sent, failed, left, stopped}. The page asks again while something was sent and something is left."""
    require_perm(ctx, "record_payments")
    conf = conf_of(ctx, lock=True)  # two presses at once: the second waits, then finds the work done
    if not conf["choices"].get("income"):
        raise ApiError(409, "bukku_choices", "Choose the Bukku accounts first.")
    throttle(f"bukku-send:{ctx.tenant_id}", 60, 60, "Too many attempts. Wait a while.")
    sent = failed = 0
    stopped = None
    for d in ctx.conn.execute("select kind, ref_id, bukku_id from bukku_sent where tenant_id=%s and state='draft' order by tried_at limit 3", (ctx.tenant_id,)).fetchall():
        try:  # opened there by hand since?
            if call(conf, "GET", f"/sales/{PATH[d['kind']]}/{d['bukku_id']}")["transaction"].get("status") == "ready":
                _mark(ctx, d["kind"], d["ref_id"], d["bukku_id"], "ready")
        except (Refused, ApiError, KeyError):
            break
    for x in _due(ctx, conf)[0][:BATCH]:
        try:
            with ctx.conn.transaction():
                _one(ctx, conf, x)
            sent += 1
        except NotYet:
            continue
        except (Refused, KeyError, TypeError, AttributeError) as e:  # the last three: an answer that is not what their documents say
            _mark(ctx, x["kind"], x["ref_id"], x["bukku_id"], x["state"] if x["undone"] else "problem", str(e) if isinstance(e, Refused) else "Bukku gave an answer LARIS does not know.")
            failed += 1
        except ApiError as e:  # Bukku itself: what went in so far is kept
            stopped = str(e)
            break
    if sent:
        audit(ctx, "tenant_bukku", ctx.tenant_id, f"{sent} document{'' if sent == 1 else 's'} sent to Bukku")
    return reply(ctx, {"sent": sent, "failed": failed, "left": len(_due(ctx, conf)[0]), "stopped": stopped})
