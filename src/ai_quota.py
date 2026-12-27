"""Monthly AI allowance per plan: chat calls (ai_calls rows) and photo reads (listings rows). The month is the calendar month (1st 00:00 to the 1st of
the next month), Kuala Lumpur. Only a licensed installation is limited: no licence key configured (demo, development) means no limit.
Photo reads are used in this order: the plan's number for the month, then what was saved (unused reads of earlier months, up to half the monthly number),
then what was bought (never expires). photo_credit holds the last two as they were when the month began."""
from datetime import timedelta

from . import license as lic
from .errors import ApiError

PAPER_READ = "paper matched from a photo"  # Match my paper (src/api/chain.py) is a photo read too; its audit line is what is counted
KL = "at time zone 'Asia/Kuala_Lumpur'"
MONTH = f"date_trunc('month', now() {KL}) {KL}"
LABEL = {"ai": "AI messages", "photos": "photo reads", "tools": "AI tool lookups"}
TOOLS_TIMES = 2  # lookups by the AI tools people connect themselves (Claude, ChatGPT; src/api/mcp.py): that AI does the thinking, we only search. Repeated in web/src/Pricing.tsx


def close_month(cap: int, saved: int, bought: int, used: int) -> tuple[int, int]:
    """(saved, bought) for the next month, after `used` reads in this one."""
    return min(cap // 2, max(0, cap + saved - used)), max(0, bought - max(0, used - cap - saved))


def _photos_read(conn, tid, month) -> int:
    span = f">= %(m)s::timestamp {KL} and {{0}} < (%(m)s::timestamp + interval '1 month') {KL}"
    return conn.execute(f"""select (select count(*) from listings where tenant_id=%(t)s and created_at {span.format('created_at')})
                                 + (select count(*) from audit_log where tenant_id=%(t)s and event=%(e)s and at {span.format('at')}) n""",
                        {"t": tid, "m": month, "e": PAPER_READ}).fetchone()["n"]


def _photos(conn, tid, cap: int | None) -> dict:
    """{used, limit, monthly, saved, bought}: the last two are what is left of them now. cap None: nothing limits this business."""
    now = conn.execute(f"select date_trunc('month', now() {KL})::date m").fetchone()["m"]
    used = _photos_read(conn, tid, now)
    if cap is None:
        return {"used": used, "limit": None}
    get = lambda: conn.execute("select month, cap, saved, bought from photo_credit where tenant_id=%s", (tid,)).fetchone()  # noqa: E731
    x = get()
    if not x:
        conn.execute("insert into photo_credit(tenant_id, month, cap) values (%s,%s,%s) on conflict do nothing", (tid, now, cap))
        x = get()
    if x["month"] < now:
        saved, bought, m = x["saved"], x["bought"], x["month"]
        while m < now:
            saved, bought = close_month(x["cap"], saved, bought, _photos_read(conn, tid, m))
            m = (m + timedelta(days=31)).replace(day=1)
        # "and month": whoever comes second changes nothing; minus what was used, so a purchase at the same moment is kept
        conn.execute("update photo_credit set month=%s, cap=%s, saved=%s, bought=bought-%s where tenant_id=%s and month=%s",
                     (now, cap, min(saved, cap // 2), x["bought"] - bought, tid, x["month"]))
        x = get()
    elif cap > x["cap"]:
        conn.execute("update photo_credit set cap=%s where tenant_id=%s and month=%s and cap < %s", (cap, tid, now, cap))
        x = {**x, "cap": cap}
    # x["cap"], not cap: after a change to a smaller plan the bigger number stays until the 1st, else reads already made would eat what was bought
    cap, saved, bought = x["cap"], x["saved"], x["bought"]
    over = max(0, used - cap)
    return {"used": used, "limit": cap + saved + bought, "monthly": cap, "saved": max(0, saved - over), "bought": max(0, bought - max(0, over - saved))}


def _plan(conn, tid) -> tuple[dict, dict | None]:
    s = lic.status(conn, tid) if lic.configured() else {"plan": None}  # no licence key set: nothing to look up (and nothing cached early)
    return s, lic.limits(s)


def _meter(conn, tid, s: dict, plan: dict | None, meter: str) -> dict:
    if meter == "photos":
        return _photos(conn, tid, plan and plan["photos_month"])
    cap = plan and plan["ai_month"]
    cap = None if cap is None else cap + s.get("addons", {}).get("ai", 0) * lic.ADDONS["ai"][1]
    return {"used": conn.execute(f"select count(*) n from ai_calls where tenant_id=%s and (kind='mcp')=%s and at >= {MONTH}", (tid, meter == "tools")).fetchone()["n"],
            "limit": cap * TOOLS_TIMES if cap and meter == "tools" else cap}


def usage(conn, tid) -> dict:
    """{plan, limited, resets_at, ai: {used, limit}, tools: {used, limit}, photos: {used, limit, monthly, saved, bought}}; limit is None when nothing limits this business."""
    s, plan = _plan(conn, tid)
    resets = conn.execute(f"select (({MONTH}) + interval '1 month') t").fetchone()["t"]
    return {"plan": (s.get("custom") or {}).get("name") or s["plan"], "limited": plan is not None, "resets_at": resets.isoformat(),
            "ai": _meter(conn, tid, s, plan, "ai"), "tools": _meter(conn, tid, s, plan, "tools"), "photos": _meter(conn, tid, s, plan, "photos")}


def check(conn, tid, meter: str) -> None:
    """429 ai_limit when this month's allowance for `meter` ("ai", "tools" or "photos") is used up."""
    m = _meter(conn, tid, *_plan(conn, tid), meter)
    if m["limit"] == 0:
        raise ApiError(429, "ai_limit", f"Your plan does not include {LABEL[meter]}.")
    if m["limit"] is not None and m["used"] >= m["limit"]:
        raise ApiError(429, "ai_limit", f"This month's {LABEL[meter]} allowance on your plan ({m['limit']}) is used up. It resets on the 1st; a higher plan has more.")


def roll(conn, tid) -> int:
    """The scheduler: start the month for a business that reads no photos, so that what it did not use is saved."""
    _meter(conn, tid, *_plan(conn, tid), "photos")
    return 0


def bought_left(conn, tid) -> int:
    """Bought photo reads not used yet; closes the months before this one first."""
    _, plan = _plan(conn, tid)
    x = conn.execute("select cap from photo_credit where tenant_id=%s", (tid,)).fetchone()
    return _photos(conn, tid, (plan or {}).get("photos_month") or (x["cap"] if x else 0))["bought"]


def add_photos(conn, tid, n: int) -> None:
    """Bought photo reads, once their bill is paid; n < 0 takes unused ones back for a refund (src/api/billing.py)."""
    bought_left(conn, tid)
    conn.execute("update photo_credit set bought=bought+%s where tenant_id=%s", (n, tid))
