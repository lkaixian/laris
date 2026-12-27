"""Document pipelines. Both take an open transaction (conn) and an injectable ILMU httpx client; both create
NOTHING if ILMU/OCR fails (the owner keys lines manually). The LLM never supplies a price: enquiry prices come
from pricing.price_quote, supplier prices come from the paper and are checked by validate.validate_extraction."""
import hashlib
import json
import logging
import re
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from statistics import mean

from psycopg.types.json import Jsonb

from . import ai_log, ai_services, db, ilmu, ocr as ocr_mod, pricing, tabular, validate
from .errors import ApiError
from .templates import load_template
from .quote_send import (_record_message, _target, deliver_quote, followup_text, new_link, recipient,  # noqa: F401  re-exported
                         send_followup, send_quote)
from .rfq_reply import (RFQ_MAX_TIERS, RFQ_OPEN_DAYS, RFQ_SCHEMA, record_rfq_reply, rfq_price, rfq_send_for)  # noqa: F401
from .parse_util import BIG, PII, _date, _dec, contact_names, redact  # noqa: F401

log = logging.getLogger("laris")
KEY_RE = re.compile(r"^[a-z][a-z0-9_]{0,40}$")

SUPPLIER_SCHEMA = {
    "type": "object",
    "description": "The text may be tab-separated spreadsheet rows: the header row maps columns to qty/uom/unit_price/min_qty/sku.",
    "properties": {
        "supplier_name": {"type": ["string", "null"]}, "doc_no": {"type": ["string", "null"]},
        "issued_on": {"type": ["string", "null"], "description": "YYYY-MM-DD"},
        "valid_until": {"type": ["string", "null"], "description": "YYYY-MM-DD"},
        "currency": {"type": ["string", "null"]},
        "lines": {"type": "array", "items": {"type": "object", "properties": {
            "line_no": {"type": "integer"}, "description": {"type": "string"}, "qty": {"type": ["number", "null"]},
            "uom": {"type": ["string", "null"]}, "unit_price": {"type": ["number", "null"]},
            "amount": {"type": ["number", "null"]},
            "min_qty": {"type": ["number", "null"], "description": "minimum order quantity / price-tier break, if stated"},
            "sku": {"type": ["string", "null"], "description": "supplier's own item code"}}, "required": ["description"]}},
        "totals": {"type": "object", "properties": {"subtotal": {"type": ["number", "null"]},
                   "sst": {"type": ["number", "null"]}, "grand_total": {"type": ["number", "null"]}}},
    },
    "required": ["lines"],
}
LINE_KNOWN = {"line_no", "description", "qty", "uom", "unit_price", "amount", "ocr_confidence", "item_key_suggestion",
              "item_key_score", "confidence", "needs_review", "failed", "discount_pct", "tax_rate", "section",
              "min_qty", "sku"}


def _ilmu(fn, *a, **kw):
    try:
        return fn(*a, **kw)
    except ilmu.IlmuError as e:
        raise ApiError(502, "ilmu_unavailable", f"AI extraction failed ({e}); key the lines in manually") from e


def transcribe(audio: bytes, mime: str, ilmu_client=None) -> str:
    return _ilmu(ilmu.transcribe, audio, mime, client=ilmu_client)


MY = db.HOME  # LARIS's own clock. A business has its own: db.tz()


def today_my() -> date:
    """Today where the business is."""
    return datetime.now(db.tz()).date()


def next_quote_no(conn, tenant_id, prefix="QT") -> str:
    """<prefix>-<year>-NNNN, one counter per tenant and year whatever the prefix was (changing it mid-year carries on from the
    highest number); the advisory lock serialises concurrent creates."""
    conn.execute("select pg_advisory_xact_lock(hashtext(%s))", (f"quote-no:{tenant_id}",))
    year = today_my().year
    n = conn.execute("""select coalesce(max(substring(doc_no from '[0-9]+$')::int), 0) n from documents
                        where tenant_id=%s and direction='out' and doc_no ~ %s""", (tenant_id, f"-{year}-[0-9]+$")).fetchone()["n"]
    return f"{prefix}-{year}-{n + 1:04d}"


MAX_QTY, MAX_ITEMS, MAX_ATTRS = Decimal(1_000_000), 50, 20


def clean_items(items) -> list:
    """Bound what the LLM (and so a customer) can push into pricing: item count, qty range, flat short attrs."""
    if len(items) > MAX_ITEMS:
        raise ApiError(422, "too_many_items", f"at most {MAX_ITEMS} items per enquiry")
    out = []
    for i in items:
        q = _dec(i.get("qty"))
        if q is None or not 0 < q <= MAX_QTY:
            raise ApiError(422, "bad_qty", f"quantity must be between 0 and {MAX_QTY:,}")
        a = i.get("attrs") if isinstance(i.get("attrs"), dict) else {}
        i = {**i, "qty": q, "attrs": {str(k)[:60]: str(v)[:200] for k, v in list(a.items())[:MAX_ATTRS]
                                      if isinstance(v, (str, int, float)) and not isinstance(v, bool)}}
        out.append(i)
    return out


def party(conn, tenant_id, role, name, contact=None):
    return conn.execute(
        """insert into parties(tenant_id,role,name,contact) values (%s,%s,%s,%s)
           on conflict (tenant_id,role,name) do update set contact = coalesce(parties.contact, excluded.contact)
           returning id""", (tenant_id, role, name[:200], contact)).fetchone()["id"]


ACCEPT = {"ok", "okay", "yes", "ya", "yup", "setuju", "boleh", "confirm", "confirmed", "deal", "proceed", "accept", "accepted", "terima", "jom", "lock"}
DECLINE = {"no", "nope", "tak", "tidak", "cancel", "batal", "reject", "declined", "expensive", "mahal", "pass"}


def classify_reply(text: str) -> str | None:
    """Short answer to a quote we sent: 'accept' or 'decline' by keyword, else None (then it is a new enquiry).
    Only suggests: nothing is accepted until the owner records it."""
    words = re.findall(r"[a-z]+", text.lower())
    if not words or len(words) > 8 or any(w.isdigit() for w in text.split()):  # a number means it is probably a new order
        return None
    a, d = any(w in ACCEPT for w in words), any(w in DECLINE for w in words)
    if "tak" in words and "boleh" in words:  # "tak boleh" = cannot
        return "decline"
    return "accept" if a and not d else "decline" if d and not a else None


def record_reply(conn, party_id, channel, text, external_id):
    """Attach a customer's reply to their latest open quote. -> {doc_id, doc_no} or None when they have none."""
    d = conn.execute("""select id, doc_no from documents where party_id=%s and direction='out' and status in ('sent','read')
                        order by sent_at desc nulls last, created_at desc limit 1""", (party_id,)).fetchone()
    if not d:
        return None
    _record_message(conn, None, d["id"], "in", channel, text[:2000], external_id)
    return {"doc_id": d["id"], "doc_no": d["doc_no"]}


def route_attrs(conn, tenant_id, direction, extras: dict):
    """-> (attrs for approved tenant_fields, attrs_unmapped for everything else). Keys normalised to the field-key regex."""
    approved = {r["key"] for r in conn.execute(
        "select key from tenant_fields where tenant_id=%s and %s::doc_direction = any(applies_to)", (tenant_id, direction))}
    attrs, unmapped = {}, {}
    for k, v in (extras or {}).items():
        key = re.sub(r"[^a-z0-9_]+", "_", str(k).lower()).strip("_")
        if KEY_RE.match(key):
            (attrs if key in approved else unmapped)[key] = v
    return attrs, unmapped


def propose(conn, tenant_id, unmapped: dict, line_id):
    for k, v in unmapped.items():
        conn.execute(
            """insert into field_proposals(tenant_id,key,sample_values,source_line_id) values (%s,%s,%s,%s)
               on conflict (tenant_id,key) do update set sample_values = case
                 when field_proposals.status='pending' and jsonb_array_length(field_proposals.sample_values) < 5
                 then field_proposals.sample_values || excluded.sample_values else field_proposals.sample_values end""",
            (tenant_id, k, Jsonb([v]), line_id))


def _log_ai(conn, tenant_id, action, input_ref, payload, confidence=None):
    """Every model call that fed a document is recorded (suggestions only; the DB rejects price keys in payload)."""
    conn.execute("insert into ai_actions(tenant_id,action,input_ref,payload,model,confidence) values (%s,%s,%s,%s,%s,%s)",
                 (tenant_id, action, input_ref, Jsonb(payload), ai_services.answered.get(), confidence))


# ---------------------------------------------------------------- (a) supplier document in
def _rows(items):
    rows, top = [], None
    for i in items:  # ocr_image output is sorted by y then x
        h = max(i["bbox"][3] - i["bbox"][1], 1)
        if top is None or i["bbox"][1] - top > h * 0.5:
            rows.append([])
            top = i["bbox"][1]
        rows[-1].append(i["text"])
    return "\n".join(" ".join(r) for r in rows)


def _source_text(data, mime, text, ocr):
    if text:
        return text, None
    mime = (mime or "").split(";")[0].lower()
    try:
        if mime == "application/pdf":
            t = ocr.pdf_text(data)
            if not t:
                raise ApiError(422, "scanned_pdf", "PDF has no text layer; send it as a photo/image instead")
            return t, None
        if mime.startswith("image/"):
            items = ocr.ocr_image(data)
            if not items:
                raise ApiError(422, "no_text", "no text found in the image")
            return _rows(items), mean(i["conf"] for i in items)
        if mime in (tabular.XLSX, tabular.DOCX, "text/csv", "application/csv"):  # exact cells: no OCR, no confidence
            t = tabular.to_text(data, mime)
            if not t.strip():
                raise ApiError(422, "no_text", "no rows found in the file")
            return t, None
    except ApiError:
        raise
    except Exception as e:  # OcrError, corrupt file, missing engine
        raise ApiError(422, "ocr_failed", f"could not read the document ({e}); key the lines in manually") from e
    raise ApiError(415, "unsupported_media", f"cannot read {mime or 'unknown type'}; send text, PDF, an image, XLSX, DOCX or CSV")


MIN_READ_CONF = 0.6  # below this OCR mean confidence the text is mostly guesses (handwriting, blur): never quote from it by itself


def read_attachment(data: bytes, mime: str | None, ocr=ocr_mod) -> tuple[str, float | None]:
    """A customer's photo or document -> (text, OCR confidence or None for exact text). Same reading path as supplier documents."""
    text, conf = _source_text(data, mime, None, ocr)
    return text.strip()[:4000], None if conf is None else round(conf, 3)


def flag_from_photo(conn, doc_id) -> None:
    conn.execute("""update document_lines set needs_review=true, review_reason=concat_ws('; ', review_reason, 'read from a customer photo or file: check items and quantities')
                    where document_id=%s""", (doc_id,))


JUMP_PCT = Decimal(20)


def _flag_price_jumps(conn, tenant_id, v):
    """A supplier price far from the current cost book is either news or an injected/misread number: a human confirms.
    Marks the line needs_review and adds a doc flag naming the item and the change."""
    for l in v["lines"]:
        up, key, mq = _dec(l.get("unit_price")), l.get("item_key_suggestion"), _dec(l.get("min_qty")) or 1
        if not (up and key):
            continue
        cur = conn.execute("""select unit_cost from cost_items where tenant_id=%s and item_key=%s and min_qty=%s and superseded_by is null
                              order by effective_date desc limit 1""", (tenant_id, key, mq)).fetchone()
        if cur and cur["unit_cost"] > 0:
            pct = (up - cur["unit_cost"]) / cur["unit_cost"] * 100
            if abs(pct) > JUMP_PCT:
                l["needs_review"] = True
                l["failed"] = [*l["failed"], "price_jump"]
                v["doc_flags"].append(f"price_jump:{key}:{pct:+.0f}%")
                v["ok"] = False


def ingest_supplier_document(conn, tenant_id, *, data: bytes | None = None, mime: str | None = None,
                             text: str | None = None, party_id=None, supplier_name=None, kind="quotation",
                             channel="upload", actor=None, external_id=None, ilmu_client=None, ocr=ocr_mod,
                             raw: dict | None = None) -> dict:
    """raw = lines keyed by hand (no OCR, no model): same validation, storage and review path as an extracted document."""
    t = conn.execute("select * from tenants where id=%s", (tenant_id,)).fetchone()
    tpl = load_template(t["trade_template"])
    manual, ocr_conf = raw is not None, None
    if not manual:
        src, ocr_conf = _source_text(data, mime, text, ocr)
        with ai_log.logged(conn, tenant_id, actor, "supplier_doc"):
            raw = _ilmu(ilmu.extract_json, src[:20000], SUPPLIER_SCHEMA, client=ilmu_client, names=contact_names(conn, tenant_id))
    if ocr_conf is not None:  # the LLM never scores itself: confidence comes from the OCR engine
        for l in raw.get("lines") if isinstance(raw.get("lines"), list) else []:
            if isinstance(l, dict):
                l.setdefault("ocr_confidence", round(ocr_conf, 3))
    v = validate.validate_extraction(raw, tpl["item_catalog"])
    if not v["lines"]:
        raise ApiError(422, "no_lines", "no line items found; key the lines in manually")
    if manual:  # the person who typed the line chose its item: that settles the catalog match, not the other checks
        for l, src_l in zip(v["lines"], raw["lines"]):
            if src_l.get("item_key"):
                l["item_key_suggestion"] = src_l["item_key"]
                l["failed"] = [f for f in l["failed"] if f not in ("no_item_match", "fuzzy_item_match")]
                l["needs_review"] = bool(l["failed"])
    _flag_price_jumps(conn, tenant_id, v)
    if party_id is None:
        party_id = party(conn, tenant_id, "supplier", supplier_name or str(raw.get("supplier_name") or "Unknown supplier"))
    # integrity + replay: the same bytes/text must not become a second document, whoever forwards it
    sha = hashlib.sha256(json.dumps(raw, sort_keys=True, default=str).encode() if manual
                         else data if data else (text or "").encode()).hexdigest()
    if conn.execute("select 1 from documents where tenant_id=%s and direction='in' and extraction->>'source_sha256'=%s",
                    (tenant_id, sha)).fetchone():
        raise ApiError(409, "duplicate", "this exact document was already received")
    doc_no = str(raw["doc_no"])[:100] if raw.get("doc_no") else None
    if doc_no and conn.execute("select 1 from documents where tenant_id=%s and direction='in' and party_id=%s and doc_no=%s",
                               (tenant_id, party_id, doc_no)).fetchone():
        raise ApiError(409, "duplicate", f"document {doc_no} already recorded for this supplier")
    tot = raw.get("totals") if isinstance(raw.get("totals"), dict) else {}
    cur = str(raw.get("currency") or "").upper()
    doc_id = conn.execute(
        """insert into documents(tenant_id,direction,kind,party_id,doc_no,status,issued_on,valid_until,currency,
                                 stated_total,tax_total,extraction,source_channel,created_by)
           values (%s,'in',%s,%s,%s,'parsed',%s,%s,%s,%s,%s,%s,%s,%s) returning id""",
        (tenant_id, kind, party_id, doc_no, _date(raw.get("issued_on")) or today_my(), _date(raw.get("valid_until")),
         cur if re.fullmatch(r"[A-Z]{3}", cur) else t["currency"], _dec(tot.get("grand_total")), _dec(tot.get("sst")),
         Jsonb({"llm": raw, "doc_flags": v["doc_flags"], "source_sha256": sha}), channel, actor)).fetchone()["id"]
    for n, l in enumerate(v["lines"], 1):
        qty, up = _dec(l.get("qty")), _dec(l.get("unit_price"))
        qty = qty if qty and qty > 0 else None
        mq = _dec(l.get("min_qty"))
        mq = mq if mq and mq > 0 else None
        if qty is None and mq:  # a tier line states only its minimum: the minimum is the quantity the price is for
            qty = mq
        mq = mq or Decimal(1)
        disc, ocrc = _dec(l.get("discount_pct")), _dec(l.get("ocr_confidence"))
        attrs, unmapped = route_attrs(conn, tenant_id, "in", {k: x for k, x in l.items() if k not in LINE_KNOWN})
        lid = conn.execute(
            """insert into document_lines(document_id,line_no,description,item_key,qty,uom,unit_price,ocr_confidence,
                   needs_review,discount_pct,tax_rate,section,attrs,attrs_unmapped,min_qty,supplier_sku)
               values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) returning id""",
            (doc_id, n, str(l.get("description") or "")[:500], l.get("item_key_suggestion"), qty,
             str(l.get("uom") or "")[:20], up, ocrc if ocrc is not None and ocrc <= 1 else None,
             bool(l["needs_review"]) or qty is None or up is None,
             disc if disc is not None and disc <= 100 else None, _dec(l.get("tax_rate")),
             str(l["section"])[:100] if l.get("section") else None, Jsonb(attrs), Jsonb(unmapped), mq,
             str(l["sku"])[:100] if l.get("sku") else None)).fetchone()["id"]
        propose(conn, tenant_id, unmapped, lid)
    if not manual:
        _log_ai(conn, tenant_id, "parse_receipt_lines", doc_id,
                {"lines": len(v["lines"]), "doc_flags": v["doc_flags"], "source_sha256": sha},
                round(ocr_conf, 3) if ocr_conf is not None else None)
    _record_message(conn, None, doc_id, "in", channel, "[keyed in by hand]" if manual else (text or f"[{mime}]")[:2000], external_id)
    return {"doc_id": doc_id, "doc_no": doc_no, "ok": v["ok"], "doc_flags": v["doc_flags"]}


def import_own_quote(conn, tenant_id, *, customer_name, data: bytes | None = None, mime: str | None = None, text: str | None = None,
                     sent_on: date | None = None, actor=None, ilmu_client=None, ocr=ocr_mod, raw: dict | None = None) -> dict:
    """A quotation the owner already made and sent outside LARIS (Excel, Word, PDF, photo or pasted text) -> an outgoing document in status
    'sent', so it is tracked, chased and can get an accept link like any other. The owner is the approver (the actor must be an owner; the caller checks).
    Prices are what the paper says and are stored as owner_override (a person's own prices, never AI); the model only reads the paper. The customer is
    named by the caller: the paper's header carries the business's own name, so it cannot be read from the file. A line with no readable qty or price,
    or whose arithmetic does not add up, is flagged for review."""
    t = conn.execute("select * from tenants where id=%s", (tenant_id,)).fetchone()
    tpl = load_template(t["trade_template"])
    manual = raw is not None
    if not manual:
        src, ocr_conf = _source_text(data, mime, text, ocr)
        with ai_log.logged(conn, tenant_id, actor, "own_quote"):
            raw = _ilmu(ilmu.extract_json, src[:20000], SUPPLIER_SCHEMA, client=ilmu_client, names=contact_names(conn, tenant_id))
        for l in raw.get("lines") if isinstance(raw.get("lines"), list) else []:
            if isinstance(l, dict):
                l.setdefault("ocr_confidence", round(ocr_conf, 3)) if ocr_conf is not None else None
    v = validate.validate_extraction(raw, tpl["item_catalog"])
    if not v["lines"]:
        raise ApiError(422, "no_lines", "no line items found in that file")
    today = today_my()
    if sent_on and sent_on > today:
        raise ApiError(422, "future_date", "the date you sent it cannot be in the future")
    sha = hashlib.sha256(json.dumps(raw, sort_keys=True, default=str).encode() if manual else data if data else (text or "").encode()).hexdigest()
    if conn.execute("select 1 from documents where tenant_id=%s and direction='out' and extraction->>'source_sha256'=%s", (tenant_id, sha)).fetchone():
        raise ApiError(409, "duplicate", "this exact quotation was already added")
    party_id = party(conn, tenant_id, "customer", customer_name)
    doc_no = str(raw["doc_no"])[:100] if raw.get("doc_no") else next_quote_no(conn, tenant_id, t["quote_prefix"])
    if conn.execute("select 1 from documents where tenant_id=%s and direction='out' and party_id=%s and doc_no=%s", (tenant_id, party_id, doc_no)).fetchone():
        raise ApiError(409, "duplicate", f"quotation {doc_no} already recorded for this customer")
    tot = raw.get("totals") if isinstance(raw.get("totals"), dict) else {}
    cur = str(raw.get("currency") or "").upper()
    sent_at = datetime.combine(sent_on, datetime.min.time(), db.tz()).replace(hour=12) if sent_on else datetime.now(timezone.utc)
    doc_id = conn.execute(
        """insert into documents(tenant_id,direction,kind,party_id,doc_no,status,issued_on,valid_until,currency,stated_total,tax_total,
                                 extraction,source_channel,created_by,approved_by,approved_at,sent_at)
           values (%s,'out','quotation',%s,%s,'sent',%s,%s,%s,%s,%s,%s,'upload',%s,%s,now(),%s) returning id""",
        (tenant_id, party_id, doc_no, _date(raw.get("issued_on")) or sent_on or today, _date(raw.get("valid_until")),
         cur if re.fullmatch(r"[A-Z]{3}", cur) else t["currency"], _dec(tot.get("grand_total")), _dec(tot.get("sst")),
         Jsonb({"llm": raw, "doc_flags": v["doc_flags"], "source_sha256": sha, "imported_sent": True}), actor, actor, sent_at)).fetchone()["id"]
    review = 0
    for n, l in enumerate(v["lines"], 1):
        qty, up = _dec(l.get("qty")), _dec(l.get("unit_price"))
        qty = qty if qty and qty > 0 else None
        flag = qty is None or up is None or "arith_mismatch" in l["failed"] or "low_ocr_confidence" in l["failed"]
        review += flag
        disc = _dec(l.get("discount_pct"))
        conn.execute(
            """insert into document_lines(document_id,line_no,description,qty,uom,unit_price,price_source,price_override_reason,needs_review,
                                          discount_pct,tax_rate,section,review_reason)
               values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
            (doc_id, n, str(l.get("description") or "")[:500], qty, str(l.get("uom") or "unit")[:20], up,
             "owner_override" if up is not None else None, "taken from the owner's own quotation" if up is not None else None, flag,
             disc if disc is not None and disc <= 100 else None, _dec(l.get("tax_rate")),
             str(l["section"])[:100] if l.get("section") else None,
             "; ".join(l["failed"]) if flag else None))
    return {"doc_id": doc_id, "doc_no": doc_no, "lines": len(v["lines"]), "review": review, "doc_flags": v["doc_flags"]}


# ---------------------------------------------------------------- (b) customer enquiry in
def _items_schema(tpl):
    names = "; ".join(f"{k}: {r.get('description', k)}" for k, r in tpl["recipes"].items())
    raw = [c for c in tpl["item_catalog"] if tpl.get("resale_markup_pct") is not None and c["item_key"] not in tpl["recipes"]]  # raw materials sold as they are
    names += "".join(f"; {c['item_key']}: raw material ({', '.join(c['aliases'][:4])})" for c in raw)
    sized = [k for k, r in tpl["recipes"].items() if "area" in r]
    if sized:
        names += f". For {', '.join(sized)} put width, height (numbers as the customer gave them) and size_unit (mm, cm, m, in or ft) in attrs"
    asked = {k: r.get("ask") or (r.get("area") or {}).get("ask") for k, r in tpl["recipes"].items()}
    if asked := {k: v for k, v in asked.items() if v}:  # the model must use these exact names, or a detail the customer did give would be asked for again
        names += ". " + "; ".join(f"For {k} put {', '.join(v)} in attrs when the customer gives them, using exactly these names" for k, v in asked.items())
    return {"type": "object", "properties": {"items": {"type": "array", "items": {"type": "object", "properties": {
        "item_key": {"type": "string", "enum": [*tpl["recipes"], *(c["item_key"] for c in raw)], "description": names},
        "qty": {"type": "number"}, "attrs": {"type": "object"}}, "required": ["item_key", "qty"]}},
        "rush": {"type": "boolean", "description": "true only if the customer says it is urgent or needed in a hurry"}},
        "required": ["items"], "description": "Extract ONLY what the customer wants and how many. Never include prices."}


def missing_info(tpl: dict, items: list) -> list[dict]:
    """What the customer left out that a quote cannot be made without. Plain rules, no model.
    - the size of a product sold by area (width, height and a unit);
    - any detail a recipe lists under `ask` (for example colour, material, delivery_date), when the line gives no value for it.
    -> [{"item_key", "name", "needs": "size"}] and [{"item_key", "name", "needs": "detail", "details": [...]}], one of each per product."""
    out, seen_size, seen_detail = [], set(), set()
    for it in items:
        recipe = tpl["recipes"].get(it.get("item_key")) or {}
        rule, attrs = recipe.get("area"), it.get("attrs")
        attrs = attrs if isinstance(attrs, dict) else {}
        if rule and it["item_key"] not in seen_size:
            try:
                pricing._area_line(rule, attrs, rule["name"])
            except ValueError:
                seen_size.add(it["item_key"])
                out.append({"item_key": it["item_key"], "name": rule["name"], "needs": "size"})
        ask = [str(a) for a in (recipe.get("ask") or (rule or {}).get("ask") or []) if str(a).strip()]
        lacking = [a for a in ask if not str(attrs.get(a) or "").strip()]
        if lacking and it["item_key"] not in seen_detail:
            seen_detail.add(it["item_key"])
            out.append({"item_key": it["item_key"], "name": (rule or {}).get("name") or recipe.get("description") or it["item_key"], "needs": "detail", "details": lacking})
    return out


def customer_pricing(conn, tenant: dict, party_id) -> dict:
    """This customer's own prices and the discount of their loyalty tier, for pricing.price_quote."""
    p = conn.execute("select price_list, price_tier from parties where id=%s and tenant_id=%s", (party_id, tenant["id"])).fetchone() or {}
    tiers = (tenant.get("price_rules") or {}).get("loyalty") or []
    return {"prices": p.get("price_list") or {}, "discount_pct": next((x["discount_pct"] for x in tiers if x["name"] == p.get("price_tier")), 0)}


def handle_enquiry(conn, tenant_id, party_id, channel, text, *, actor=None, external_id=None, ilmu_client=None, enquiry_id=None) -> dict:
    """enquiry_id: quote an enquiry already in the inbox (its message is stored) instead of opening a new one."""
    t = conn.execute("select * from tenants where id=%s", (tenant_id,)).fetchone()
    tpl = pricing.with_rules(load_template(t["trade_template"]), dict(t))
    with ai_log.logged(conn, tenant_id, actor, "enquiry"):
        out = _ilmu(ilmu.extract_json, text[:4000], _items_schema(tpl), client=ilmu_client, names=contact_names(conn, tenant_id))
    items = out.get("items")
    if not isinstance(items, list) or not items or not all(isinstance(i, dict) for i in items):
        raise ApiError(422, "no_items", "LARIS could not find an item and a quantity in that text. Add them, for example: 3 acrylic signs, 60 x 30 cm.")
    if gaps := missing_info(tpl, items):
        sizes = [g["name"] for g in gaps if g["needs"] == "size"]
        details = [f'{g["name"]} ({", ".join(g["details"])})' for g in gaps if g["needs"] == "detail"]
        asks = ([f"the size of {', '.join(sizes)}: ask for the width, height and unit (mm, cm, m, in or ft)"] if sizes else []) + ([f"details: {'; '.join(details)}"] if details else [])
        raise ApiError(422, "missing_info", "the enquiry leaves out " + " and ".join(asks), missing=gaps)
    costs = {}  # item_key -> price tiers [(min_qty, unit_cost, id)] of the newest cost's supplier and uom
    for r in conn.execute(
            """select item_key, uom, supplier_id, min_qty, unit_cost, id from cost_items
               where tenant_id=%s and superseded_by is null and (valid_until is null or valid_until >= current_date)
               order by item_key, effective_date desc, created_at desc""", (tenant_id,)):
        first = costs.setdefault(r["item_key"], (r["supplier_id"], r["uom"], {}))
        if first[:2] == (r["supplier_id"], r["uom"]):
            first[2].setdefault(r["min_qty"], (r["min_qty"], r["unit_cost"], r["id"]))
    costs = {k: list(v[2].values()) for k, v in costs.items()}
    try:
        quote = pricing.price_quote(clean_items(items), costs, tpl, dict(t), rush=out.get("rush") is True, today=today_my(),
                                    customer=customer_pricing(conn, dict(t), party_id))
    except pricing.PriceInjection as e:
        raise ApiError(422, "price_injection", str(e))
    except pricing.MissingCost as e:
        raise ApiError(422, "missing_cost", f"There is no current supplier price for {str(e.args[0]).replace('_', ' ')}. Add a supplier quote that has it, then try again.")
    except pricing.NoRule as e:
        raise ApiError(422, "bad_items", e.args[0])
    except (KeyError, ValueError, TypeError, ArithmeticError) as e:
        why = str(e) if type(e) is ValueError else "check the item and the quantity on each line"  # anything else is wording for a programmer
        raise ApiError(422, "bad_items", f"could not price the enquiry: {why}")
    flagged = {v["line_no"] for v in pricing.margin_guard(quote, t["min_margin_pct"]) if v["line_no"]}
    flagged |= {l["line_no"] for l in quote["lines"] if l["below_moq"]}

    if enquiry_id:
        enq = enquiry_id
        conn.execute("update enquiries set status='quoted' where id=%s and tenant_id=%s", (enq, tenant_id))
    else:
        enq = conn.execute("insert into enquiries(tenant_id,party_id,channel,status) values (%s,%s,%s,'quoted') returning id",
                           (tenant_id, party_id, channel)).fetchone()["id"]
    doc_no = next_quote_no(conn, tenant_id, t["quote_prefix"])
    doc_id = conn.execute(
        """insert into documents(tenant_id,direction,kind,party_id,doc_no,status,valid_until,currency,enquiry_id,source_channel,created_by,
                                 payment_terms,terms_text)
           values (%s,'out','quotation',%s,%s,'draft',%s,%s,%s,%s,%s,%s,%s) returning id""",
        (tenant_id, party_id, doc_no, today_my() + timedelta(days=t["quote_validity_days"]), t["currency"], enq, channel, actor,
         t["quote_payment_terms"], t["quote_terms_text"])
    ).fetchone()["id"]
    for l in quote["lines"]:
        attrs, unmapped = route_attrs(conn, tenant_id, "out", l["attrs"])
        lid = conn.execute(
            """insert into document_lines(document_id,line_no,description,item_key,qty,uom,unit_price,price_source,
                   needs_review,attrs,attrs_unmapped,other_cost_per_unit,review_reason,discount_pct)
                   values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) returning id""",
            (doc_id, l["line_no"], l["description"] or pricing.resolve(tpl, l["item_key"]).get("description", l["item_key"]), l["item_key"],
             l["qty"], l["uom"], l["unit_price"], l["price_source"], l["line_no"] in flagged, Jsonb(attrs), Jsonb(unmapped),
             sum((q * u for _, q, u, cid in l["basis"] if cid is None), Decimal(0)) / l["qty"],  # labour + machine per unit
             "; ".join(f"below supplier MOQ for {k}: need {need:f}, minimum {mq:f}; priced at the lowest tier"
                       for k, need, mq in l["below_moq"]) or None, l.get("discount_pct"))
        ).fetchone()["id"]
        propose(conn, tenant_id, unmapped, lid)
        for _, q, uc, cid in l["basis"]:
            if cid is not None:  # rate-card hours have no cost_item row (see db/views.sql note)
                conn.execute("insert into line_cost_basis(out_line_id,cost_item_id,qty_consumed,cost_snapshot) values (%s,%s,%s,%s)",
                             (lid, cid, q / l["qty"], uc))  # per unit of the sold line, as in the seed
    _log_ai(conn, tenant_id, "extract_items", doc_id,
            {"items": [{"item_key": i["item_key"], "qty": str(i["qty"])} for i in items]})
    if not enquiry_id:
        _record_message(conn, enq, doc_id, "in", channel, text[:2000], external_id)
    return {"doc_id": doc_id, "doc_no": doc_no, "flagged_lines": sorted(flagged)}
