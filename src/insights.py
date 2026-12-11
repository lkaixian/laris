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
