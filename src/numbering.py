"""The number printed on every paper. Each shop writes its own format per paper: letters, digits and - / . _ # ( ), with parts in braces:
{YYYY} {YY} {MM} {DD} for the date and one run of zeros, {0000}, for the running number (as many digits as zeros).
Not set: the letters in tenants (QT, INV ...), the year and four digits. The counters are the rows of chain_counters, one per paper and period."""
import re

from psycopg.types.json import Jsonb

from . import pipeline
from .errors import ApiError

# paper -> standard letters, the column that holds the shop's own letters (or None), its table
KINDS = {"quote": ("QT", "quote_prefix", "documents"), "proforma": ("PF", "proforma_prefix", "deal_docs"), "delivery_order": ("DO", "delivery_order_prefix", "deal_docs"),
         "invoice": ("INV", "invoice_prefix", "deal_docs"), "receipt": ("RC", "receipt_prefix", "deal_docs"), "credit_note": ("CN", None, "deal_docs"),
         "cpo": ("CPO", None, "chain_docs"), "so": ("SO", None, "chain_docs"), "spo": ("SPO", None, "chain_docs"), "grn": ("GRN", None, "chain_docs")}
COLS = ", ".join(x[1] for x in KINDS.values() if x[1])
MAX = 25  # a DuitNow QR carries 25 characters of reference, and that is how a payment finds its invoice
PART = re.compile(r"\{(YYYY|YY|MM|DD|0{1,8})\}")
PLAIN = re.compile(r"[A-Za-z0-9 /._#()-]*")


def render(fmt: str, n: int, day) -> str:
    return PART.sub(lambda m: f"{n:0{len(m[1])}d}" if m[1][0] == "0" else day.strftime({"YYYY": "%Y", "YY": "%y", "MM": "%m", "DD": "%d"}[m[1]]), fmt)


def check(fmt: str, restart: str, day) -> str:
    fmt = " ".join(fmt.split())
    parts = PART.findall(fmt)
    # the first character: a spreadsheet would read - or . as the start of a sum
    if not PLAIN.fullmatch(PART.sub("", fmt)) or not re.match(r"[A-Za-z0-9#({]", fmt):
        raise ApiError(422, "bad_format", "Use letters, digits, spaces and - / . _ # ( ) only, and start with a letter, a digit, # or a bracket.")
    if sum(p[0] == "0" for p in parts) != 1:
        raise ApiError(422, "no_counter", "The format needs the running number, once.")
    if restart != "never" and not {"YYYY", "YY"} & set(parts):  # or last year's numbers would come again
        raise ApiError(422, "needs_year", "To start again at 1, the format needs the year.")
    if restart == "month" and "MM" not in parts:
        raise ApiError(422, "needs_month", "To start again every month, the format needs the month.")
    if len(render(fmt, 1, day)) > MAX:
        raise ApiError(422, "too_long", f"A number can have {MAX} characters at most.")
    return fmt


def own(c, tenant_id) -> dict:
    return c.execute("select doc_numbers from tenants where id=%s", (tenant_id,)).fetchone()["doc_numbers"]


def _specs(c, tenant_id, lock=False) -> dict:
    """paper -> (format, when it starts again, whether the shop wrote it)"""
    t = c.execute(f"select doc_numbers, {COLS} from tenants where id=%s" + (" for no key update" if lock else ""), (tenant_id,)).fetchone()
    return {k: (o["format"], o["restart"], True) if (o := t["doc_numbers"].get(k)) else (standard(k, t), "year", False) for k in KINDS}


def standard(kind: str, t) -> str:
    letters, col, _ = KINDS[kind]
    return f"{t[col] if col else letters}-{{YYYY}}-{{0000}}"


def _period(restart: str, day) -> int:
    return {"never": 0, "year": day.year, "month": day.year * 100 + day.month}[restart]


def _used(c, tenant_id, kind: str, no: str) -> bool:
    table = KINDS[kind][2]
    also, p = ("direction='out'", ()) if table == "documents" else ("kind=%s", (kind,))
    return bool(c.execute(f"select 1 from {table} where tenant_id=%s and doc_no=%s and {also}", (tenant_id, no, *p)).fetchone())


def _last(c, tenant_id, kind: str, period: int, year: int) -> int:
    """The last running number of this period. Nothing counted yet: carry on from the papers made before the counters were (whatever their letters)."""
    rows = {x["yr"]: x["last"] for x in c.execute("select yr, last from chain_counters where tenant_id=%s and kind=%s", (tenant_id, kind))}
    if rows or KINDS[kind][2] == "chain_docs":
        return rows.get(period, 0)
    table = KINDS[kind][2]
    also, p = ("direction='out'", ()) if table == "documents" else ("kind=%s", (kind,))
    return c.execute(f"""select coalesce(max(substring(doc_no from '[0-9]+$')::int), 0) as n from {table}
                         where tenant_id=%s and doc_no ~ %s and {also}""", (tenant_id, f"-{year}-[0-9]{{1,9}}$", *p)).fetchone()["n"]


def _free(c, tenant_id, kind: str, fmt: str, n: int, day) -> int:
    while _used(c, tenant_id, kind, render(fmt, n, day)):  # ponytail: one look per used number; jump past the highest if a shop ever sets its counter back by thousands
        n += 1
    return n


def next_no(c, tenant_id, kind: str) -> str:
    """The next number, taken: counted in the caller's transaction, so a paper that is not saved leaves no gap. The counter's row lock queues concurrent papers."""
    day = pipeline.today_my()
    fmt, restart, _ = _specs(c, tenant_id)[kind]
    yr = _period(restart, day)
    c.execute("insert into chain_counters(tenant_id, kind, yr, last) values (%s,%s,%s,%s) on conflict do nothing", (tenant_id, kind, yr, _last(c, tenant_id, kind, yr, day.year)))
    last = c.execute("select last from chain_counters where tenant_id=%s and kind=%s and yr=%s for update", (tenant_id, kind, yr)).fetchone()["last"]
    n = _free(c, tenant_id, kind, fmt, last + 1, day)
    c.execute("update chain_counters set last=%s where tenant_id=%s and kind=%s and yr=%s", (n, tenant_id, kind, yr))
    return render(fmt, n, day)


def listed(c, tenant_id) -> list[dict]:
    day, out = pipeline.today_my(), []
    for k, (fmt, restart, own) in _specs(c, tenant_id).items():
        n = _free(c, tenant_id, k, fmt, _last(c, tenant_id, k, _period(restart, day), day.year) + 1, day)
        out.append({"id": k, "kind": k, "format": fmt, "restart": restart, "next_number": n, "example": render(fmt, n, day), "own": own})
    return out


def save(c, tenant_id, kind: str, fmt: str | None, restart: str | None, nxt: int | None) -> None:
    """What is left out stays; an empty format is the standard one. Papers already made keep their number."""
    day = pipeline.today_my()
    was_fmt, was_restart, _ = _specs(c, tenant_id, lock=True)[kind]
    t = c.execute(f"select {COLS} from tenants where id=%s", (tenant_id,)).fetchone()
    fmt = was_fmt if fmt is None else fmt.strip() or standard(kind, t)
    restart = restart or was_restart
    fmt = check(fmt, restart, day)
    if nxt is None:
        nxt = _free(c, tenant_id, kind, fmt, _last(c, tenant_id, kind, _period(was_restart, day), day.year) + 1, day)
    elif _used(c, tenant_id, kind, no := render(fmt, nxt, day)):
        raise ApiError(409, "number_used", f"{no} is already used. Choose another next number.")
    own = None if (fmt, restart) == (standard(kind, t), "year") else {"format": fmt, "restart": restart}
    c.execute("update tenants set doc_numbers = case when %(v)s::jsonb is null then doc_numbers - %(k)s else doc_numbers || jsonb_build_object(%(k)s::text, %(v)s::jsonb) end where id=%(t)s",
              {"k": kind, "v": Jsonb(own) if own else None, "t": tenant_id})
    c.execute("""insert into chain_counters(tenant_id, kind, yr, last) values (%s,%s,%s,%s)
                 on conflict (tenant_id, kind, yr) do update set last=excluded.last""", (tenant_id, kind, _period(restart, day), nxt - 1))


def named_in(no: str, text: str) -> bool:
    """Is this paper named in a line of a bank statement? A DuitNow QR drops the signs of a number (INV/2612/0001 arrives as INV26120001), and a short or
    plain one (1058) must stand alone, or it would be found inside an account number."""
    text = text.lower()
    for x in {no.lower(), re.sub(r"[^a-z0-9-]", "", no.lower())}:
        if x and (x in text if len(x) >= 8 and re.search("[a-z]", x) else re.search(rf"(?<![a-z0-9]){re.escape(x)}(?![a-z0-9])", text)):
            return True
    return False
