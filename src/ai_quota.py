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
LABEL = {"ai": "AI messages", "photos": "photo reads", "tools": "AI tool lookups", "voice": "voice note minutes"}
TOOLS_TIMES = 2  # lookups by the AI tools people connect themselves (Claude, ChatGPT; src/api/mcp.py): that AI does the thinking, we only search. A plan may say its own number (tools_month). Repeated in web/src/Pricing.tsx

VOICE_MAX = 300  # seconds: the longest voice note that is listened to, so one recording cannot use up a month


def voice_seconds(data: bytes) -> int:
    """How long a recording is, from its bytes. Voice notes of WhatsApp and Telegram are Ogg: the last page says how many samples came before it.
    ponytail: any other sound file is taken as 64 kbit/s; read its own header if people start sending those."""
    n, at = len(data), data.rfind(b"OggS")
    if data[:4] != b"OggS" or n < at + 14:
        return max(1, n // 8000)
    head = data.find(b"\x01vorbis", 0, 200)
    rate = int.from_bytes(data[head + 12:head + 16], "little") if head > 0 else 48000  # Opus always counts at 48 kHz
    samples = int.from_bytes(data[at + 6:at + 14], "little")
    said = samples // rate if rate and samples < 2 ** 63 else 0
    return max(1, said, n // 16000)  # never less than its size allows at 128 kbit/s, whatever the file says


def add_voice(conn, tid, seconds: int) -> None:
    conn.execute("insert into usage_events(tenant_id, kind, seconds) values (%s,'voice',%s)", (tid, seconds))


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
    if meter == "voice":  # whole minutes used; a custom licence has no number for them
        x = conn.execute(f"select coalesce(sum(seconds), 0)::int s, count(*) n from usage_events where tenant_id=%s and kind='voice' and at >= {MONTH}", (tid,)).fetchone()
        return {"used": x["s"] // 60, "limit": plan and plan.get("voice_month"), "seconds": x["s"], "notes": x["n"]}
    cap, extra, times = plan and plan["ai_month"], s.get("addons", {}).get("ai", 0) * lic.ADDONS["ai"][1], TOOLS_TIMES if meter == "tools" else 1
    cap = None if cap is None else cap * times
    if meter == "tools" and plan:
        cap = plan.get("tools_month", cap)
    return {"used": conn.execute(f"select count(*) n from ai_calls where tenant_id=%s and (kind='mcp')=%s and at >= {MONTH}", (tid, meter == "tools")).fetchone()["n"],
            "limit": None if cap is None else cap + extra * times}


def usage(conn, tid) -> dict:
    """{plan, limited, resets_at, ai: {used, limit}, tools: {used, limit}, photos: {used, limit, monthly, saved, bought}, voice: {used, limit, seconds, notes}, the first two in minutes}; limit is None when nothing limits this business."""
    s, plan = _plan(conn, tid)
    resets = conn.execute(f"select (({MONTH}) + interval '1 month') t").fetchone()["t"]
    return {"plan": (s.get("custom") or {}).get("name") or s["plan"], "limited": plan is not None, "resets_at": resets.isoformat(),
            "ai": _meter(conn, tid, s, plan, "ai"), "tools": _meter(conn, tid, s, plan, "tools"), "photos": _meter(conn, tid, s, plan, "photos"),
            "voice": _meter(conn, tid, s, plan, "voice")}


def check(conn, tid, meter: str) -> None:
    """429 ai_limit when this month's allowance for `meter` ("ai", "tools", "photos" or "voice") is used up."""
    s, plan = _plan(conn, tid)
    if plan is None:
        return
    m = _meter(conn, tid, s, plan, meter)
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
