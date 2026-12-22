"""Neutral ranking of shipping quotes. Pure Decimal arithmetic on stored facts: no model, no fee, no company flag (a referral fee or a paid listing is never an input).
Each quote carries: price in MYR (converted at the owner's dated rate), quoted transit days, the company's reliability % from recorded LARIS shipments, and when it was received.
Price and speed: lower is better; reliability: higher is better. Every part is min-max scaled to 0..1 across the quotes received (all equal = 1).
A quote with no transit time scores 0 on speed (flagged), so leaving it out never helps. A part counts only when at least two quotes carry it (one number cannot be compared); a quote that lacks a counted reliability figure is scored on its other parts, with the weights re-scaled, and flagged. Ties (equal score to 4 places) go to the earliest quote received, then the id: fixed, never random."""
from decimal import ROUND_HALF_UP, Decimal

DEFAULT_WEIGHTS = {"price": 50, "speed": 30, "reliability": 20}
MIN_HISTORY = 5  # recorded shipments a company needs before its reliability is shown or used
P4 = Decimal("0.0001")


def weights(raw: dict | None) -> dict[str, Decimal]:
    w = {k: Decimal(str((raw or {}).get(k, DEFAULT_WEIGHTS[k]))) for k in DEFAULT_WEIGHTS}
    if any(v < 0 or v > 100 for v in w.values()) or sum(w.values()) <= 0:
        raise ValueError("each weight is 0 to 100 and they cannot all be zero")
    return w


def reliability_pct(n: int, on_time: int) -> Decimal | None:
    """None below MIN_HISTORY shipments: 'Not enough history'."""
    return None if n < MIN_HISTORY else (Decimal(on_time) * 100 / Decimal(n)).quantize(Decimal("0.1"), ROUND_HALF_UP)


def _scale(vals: dict, high_is_good: bool) -> dict:
    lo, hi = min(vals.values()), max(vals.values())
    if hi == lo:
        return {k: Decimal(1) for k in vals}
    return {k: ((v - lo) / (hi - lo) if high_is_good else (hi - v) / (hi - lo)) for k, v in vals.items()}


def rank(quotes: list[dict], raw_weights: dict | None = None) -> dict:
    """quotes: [{id, price_myr: Decimal|None, transit_days: int|None, reliability: Decimal|None, received_at}]. A quote with no price_myr (no exchange rate yet) is left out and listed."""
    w = weights(raw_weights)
    usable = [x for x in quotes if x.get("price_myr") is not None]
    left_out = [x["id"] for x in quotes if x.get("price_myr") is None]
    raw = {"price": {x["id"]: Decimal(x["price_myr"]) for x in usable}, "speed": {x["id"]: Decimal(x["transit_days"]) for x in usable if x.get("transit_days") is not None},
           "reliability": {x["id"]: Decimal(x["reliability"]) for x in usable if x.get("reliability") is not None}}
    counted = {k for k, v in raw.items() if len(v) >= 2 or (k == "price" and len(v) == 1)}
    norm = {k: _scale(raw[k], k == "reliability") if k in counted else {} for k in raw}
    rows = []
    for x in usable:
        parts, flags = [], []
        for k in ("price", "speed", "reliability"):
            if k not in counted:
                continue
            if x["id"] not in norm[k]:
                flags.append(k)
                if k == "speed":  # a company must not gain by leaving the transit time out: it scores 0 on speed
                    parts.append({"part": k, "value": None, "scaled": Decimal(0), "weight": w[k]})
                    norm[k][x["id"]] = Decimal(0)
                continue
            parts.append({"part": k, "value": raw[k][x["id"]], "scaled": norm[k][x["id"]].quantize(P4, ROUND_HALF_UP), "weight": w[k]})
        tw = sum(p["weight"] for p in parts)
        score = (sum(norm[p["part"]][x["id"]] * p["weight"] for p in parts) / tw).quantize(P4, ROUND_HALF_UP) if tw > 0 else Decimal(0)
        for p in parts:
            p["share"] = (p["weight"] / tw).quantize(P4, ROUND_HALF_UP) if tw > 0 else Decimal(0)
        rows.append({"id": x["id"], "score": score, "parts": parts, "not_compared_on": flags, "received_at": x["received_at"]})
    rows.sort(key=lambda r: (-r["score"], r["received_at"], str(r["id"])))
    for i, r in enumerate(rows, 1):
        r["rank"] = i
    notes = {"speed": "speed was left out of the ranking: fewer than two quotes give a transit time",
             "reliability": "reliability was left out of the ranking: fewer than two of these companies have 5 or more shipments recorded on LARIS"}
    notes = [n for k, n in notes.items() if k not in counted and usable]
    return {"rows": rows, "left_out": left_out, "notes": notes, "weights": w}


# ---- the two ways to look at the directory. Both only sort; neither hides a company, and a referral fee or a paid listing is never an input.
VIEWS = ("recommended", "community")
BASIS = {
    "recommended": "Companies whose licences LARIS has checked come first, then by the share of recorded shipments that arrived within the quoted time. Companies without enough history follow, in alphabetical order.",
    "community": "By the average rating businesses gave after real shipments recorded on LARIS (from 5 ratings), then by how many ratings there are. Companies without enough ratings follow, in alphabetical order.",
}


def order_companies(companies: list[dict], view: str) -> list[dict]:
    """Directory rows, each with `stats` (None when there is not enough history) and `licences_verified_on`, in the order of `view`."""
    if view not in VIEWS:
        raise ValueError("view is recommended or community")

    def key(c: dict):
        st = c.get("stats") or {}
        name = (c.get("name") or "").lower()
        if view == "recommended":
            on_time = st.get("on_time_pct")
            return (0 if c.get("licences_verified_on") else 1, 0 if on_time is not None else 1, -float(on_time or 0), name)
        rated = st.get("rating_avg")
        return (0 if rated is not None else 1, -float(rated or 0), -int(st.get("rating_n") or 0), name)

    return sorted(companies, key=key)

