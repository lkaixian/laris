"""Fixed rules behind the Performance page (src/api/insights.py). Pure: figures in, answer out. No database, no clock, no AI."""


def health_score(*, outstanding, overdue, done_with_due: int, on_time: int, quotes_sent: int, quotes_won: int, sales, sales_before) -> dict:
    """0-100 from four equally weighted shares. A part with nothing to measure is left out (never counted as good or bad); None when none can be."""
    parts = {
        "collections": 1 - float(overdue / outstanding) if outstanding > 0 else None,
        "on_time": on_time / done_with_due if done_with_due else None,
        "quotes_won": quotes_won / quotes_sent if quotes_sent else None,
        "sales_trend": min(float(sales / sales_before), 1.0) if sales_before > 0 else None,
    }
    have = [v for v in parts.values() if v is not None]
    return {"score": round(sum(have) / len(have) * 100) if have else None, "parts": {k: None if v is None else round(v * 100) for k, v in parts.items()}}


def outcome_summary(rows: list[dict]) -> list[dict]:
    """rows: {won, category (None = not recorded), value} -> one line per category: won and lost counts and values, most lost first."""
    out: dict = {}
    for r in rows:
        c = out.setdefault(r["category"] or "none", {"won": 0, "lost": 0, "won_value": 0, "lost_value": 0})
        k = "won" if r["won"] else "lost"
        c[k] += 1
        c[k + "_value"] += r["value"]
    return sorted(({"category": k, **v} for k, v in out.items()), key=lambda x: (-x["lost"], -x["won"], x["category"]))
