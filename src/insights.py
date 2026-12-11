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


def profile(orders: list[dict], today) -> dict:
    """One customer's orders ({on, sales}) -> how much, how often and how long ago. days_between is None until there are two order days."""
    days = sorted({o["on"] for o in orders})
    return {"orders": len(orders), "value": sum((o["sales"] for o in orders), 0), "first_on": days[0] if days else None, "last_on": days[-1] if days else None,
            "days_between": round((days[-1] - days[0]).days / (len(days) - 1)) if len(days) > 1 else None,
            "days_since_last": (today - days[-1]).days if days else None}


def pay_behaviour(invoices: list[dict], today) -> dict:
    """invoices: {due_on, balance, last_paid_on}. Late = paid in full after the due date, or still owing past it."""
    due = [i for i in invoices if i["due_on"]]
    late = [((i["last_paid_on"] or today) if i["balance"] <= 0 else today) - i["due_on"] for i in due]
    late = [d.days for d in late if d.days > 0]
    return {"invoices": len(invoices), "outstanding": sum((max(i["balance"], 0) for i in invoices), 0), "late": len(late),
            "with_due_date": len(due), "avg_days_late": round(sum(late) / len(late)) if late else 0}


def repeat_due(p: dict, *, early: int = 7) -> bool:
    """Is this customer's next order about due? Needs two order days (a usual gap); true from `early` days before it."""
    return p["days_between"] is not None and p["days_since_last"] >= p["days_between"] - early


def lead_score(*, read: bool, earlier_orders: int, referred: bool, days_since_sent: int) -> int:
    """0-100 for an open quote: opened by the customer 30, ordered before 30, referred 15, and up to 25 for being fresh (7 days: 25, 30 days: 10)."""
    return 30 * read + 30 * (earlier_orders > 0) + 15 * referred + (25 if days_since_sent <= 7 else 10 if days_since_sent <= 30 else 0)


def bought_together(rows: list[dict], party_id, top: int = 3) -> list[dict]:
    """rows: {order_id, party_id, item}. -> items the customer never ordered, by how many orders paired them with something the customer does order."""
    orders: dict = {}
    for r in rows:
        orders.setdefault(r["order_id"], set()).add(r["item"].lower())
    names = {r["item"].lower(): r["item"] for r in rows}
    mine = {r["item"].lower() for r in rows if r["party_id"] == party_id}
    n: dict = {}
    for items in orders.values():
        if items & mine:
            for x in items - mine:
                n[x] = n.get(x, 0) + 1
    return [{"item": names[k], "orders": v} for k, v in sorted(n.items(), key=lambda kv: (-kv[1], kv[0]))[:top]]
