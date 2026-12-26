"""Pure pricing rules. Decimal money, no DB. The AI supplies item_key + qty + attrs, never prices."""
from datetime import date, datetime, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal

CENT = Decimal("0.01")
PRICE_KEYS = {"price", "unit_price", "total", "amount", "discount", "cost", "unit_cost", "markup", "markup_pct"}


class PriceInjection(ValueError):
    pass


class NoRule(KeyError):
    """The template has no recipe for this item. args[0] is the sentence to show."""


class MissingCost(KeyError):
    pass


def D(x) -> Decimal:
    return x if isinstance(x, Decimal) else Decimal(str(x))


def _q(x: Decimal) -> Decimal:
    return x.quantize(CENT, ROUND_HALF_UP)


def _reject_price_keys(item: dict) -> None:
    bad = {k for k in item if k.lower() in PRICE_KEYS}
    bad |= {k for k in item.get("attrs") or {} if k.lower() in PRICE_KEYS}
    if bad:
        raise PriceInjection(f"price keys not allowed in input: {sorted(bad)}")


def pick_tier(entry, qty):
    """entry: (unit_cost, id) or a list of tiers [(min_qty, unit_cost, id)]. -> (unit_cost, id, min_qty or None).
    The tier with the largest min_qty <= qty; below the lowest tier (an MOQ, min_qty > 1) the lowest tier is used and
    its min_qty is returned so the caller can flag the line."""
    if isinstance(entry, tuple):
        return entry[0], entry[1], None
    tiers = sorted(entry, key=lambda t: t[0])
    ok = [t for t in tiers if t[0] <= qty]
    if ok:
        return ok[-1][1], ok[-1][2], None
    return tiers[0][1], tiers[0][2], tiers[0][0] if tiers[0][0] > 1 else None


def catalog_price(base_price, tiers, qty, size=None) -> dict:
    """Customer price of a confirmed catalog item, through the same pick_tier rule as supplier tiers.
    base_price: listing_items.price (the price for 1 when no size is named, may be None). tiers: listing_items.price_tiers
    [{size or None, min_qty, price}]; a size-less tier applies to every size that has none of its own. size: what the customer asked for.
    -> {unit_price: Decimal or None, size, tier_min_qty, below_moq: Decimal or None, why: str or None}.
    unit_price is None, with a reason, when no rule applies. Never a guess."""
    qty = D(qty)
    if qty <= 0:
        raise ValueError("qty must be > 0")
    own = {}  # lower-cased size -> its tiers
    for t in tiers:
        if t.get("size"):
            own.setdefault(t["size"].lower(), []).append(t)
    plain = [t for t in tiers if not t.get("size")]
    if base_price is not None and not any(D(t["min_qty"]) == 1 for t in plain):
        plain = plain + [{"min_qty": 1, "price": base_price}]
    if size and size.lower() in own:
        pick = own[size.lower()]
    elif not size and not plain and len(own) == 1:  # only one size is priced: nothing to ask
        pick = next(iter(own.values()))
        size = pick[0]["size"]
    elif own and not plain:
        why = "no price for size " + size if size else "size not given"
        return {"unit_price": None, "size": size, "tier_min_qty": None, "below_moq": None, "why": why}
    else:
        pick = plain
    if not pick:
        return {"unit_price": None, "size": size, "tier_min_qty": None, "below_moq": None, "why": "no price set"}
    uc, mq, moq = pick_tier([(D(t["min_qty"]), D(t["price"]), D(t["min_qty"])) for t in pick], qty)
    return {"unit_price": _q(uc), "size": size, "tier_min_qty": mq, "below_moq": None if moq is None else D(moq), "why": None}


def resolve(template, key):
    """The recipe for an enquiry item: a real recipe, or a raw material from item_catalog sold as it is (cost x resale_markup_pct, the same rules
    and margin guard as any recipe). None when the key is neither, or the template sets no resale_markup_pct (then raw materials are not quoted)."""
    if key in template["recipes"]:
        return template["recipes"][key]
    c = next((x for x in template["item_catalog"] if x["item_key"] == key), None)
    if c is None or template.get("resale_markup_pct") is None:
        return None
    return {"description": key.replace("_", " "), "uom": c["uom"], "markup_pct": template["resale_markup_pct"], "bom": [{"item_key": key, "qty": 1}]}


METRES = {"mm": Decimal("0.001"), "cm": Decimal("0.01"), "m": Decimal(1), "in": Decimal("0.0254"), "ft": Decimal("0.3048")}
SQ_METRES = {"m2": Decimal(1), "sqft": Decimal("0.09290304")}


def with_rules(template: dict, tenant: dict) -> dict:
    """The trade template plus the owner's area products, which then behave like any other recipe."""
    area = (tenant.get("price_rules") or {}).get("area") or []
    asks = tenant.get("ask_defaults")
    if not area and not asks:
        return template
    recipes = {k: {**r, "ask": r.get("ask") or r["ask_default"]} if asks and r.get("ask_default") else r for k, r in template["recipes"].items()}  # a business switched on by default gets the template's questions
    return {**template, "recipes": {**recipes, **{a["key"]: {"description": a["name"], "uom": "pcs", "area": a} for a in area}}}


def _area_line(rule: dict, attrs: dict, name: str):
    """-> (billed area in the rule's unit, "4 x 2 ft, 8.00 sqft"). The model reports the size as the customer said it; converting is ours."""
    unit = str(attrs.get("size_unit") or "").strip().lower()
    try:
        w, h = D(attrs.get("width")), D(attrs.get("height"))
        ok = unit in METRES and 0 < w * METRES[unit] <= 100 and 0 < h * METRES[unit] <= 100
    except ArithmeticError:
        ok = False
    if not ok:
        raise ValueError(f"width, height and their unit (mm, cm, m, in or ft) are needed for {name}")
    area = _q(w * METRES[unit] * h * METRES[unit] / SQ_METRES[rule["unit"]])
    billed = max(area, D(rule.get("min_area") or 0))
    return billed, f"{w:f} x {h:f} {unit}, {billed:f} {rule['unit']}" + (" minimum" if billed > area else "")


def in_peak(rules: dict, today: date) -> bool:
    a, b, d = rules.get("peak_from"), rules.get("peak_to"), today.strftime("%m-%d")
    if not (a and b):
        return False
    return a <= d <= b if a <= b else d >= a or d <= b  # a season may run over the new year


def _charges(rules: dict, subtotal: Decimal, rush: bool, today: date) -> list:
    """Rush and peak-season percentages on the items, then a top-up to the minimum charge. Each is its own visible line."""
    out, total = [], subtotal
    for label, pct, on in (("Rush charge", rules.get("rush_pct"), rush), ("Peak season charge", rules.get("peak_pct"), in_peak(rules, today))):
        if on and pct and D(pct) > 0:
            v = _q(subtotal * D(pct) / 100)
            out.append((f"{label} ({D(pct):f}%)", v))
            total += v
    least = D(rules.get("minimum_charge") or 0)
    if total < least:
        out.append(("Minimum charge top-up", _q(least - total)))
    return out


def price_quote(items, cost_lookup, template, tenant, owner_overrides=None, rush=False, today=None, customer=None) -> dict:
    """customer: {"prices": {item_key: price}, "discount_pct": n}: their own price replaces ours (per unit of area for area products);
    the loyalty discount applies to items that have no price of their own.
    items: [{item_key (recipe key), qty, attrs?}]. cost_lookup: {item_key: (unit_cost, cost_item_id) or [(min_qty, unit_cost, cost_item_id)] price tiers}.
    owner_overrides: {index: unit_price}, trusted caller (owner-authenticated) only."""
    overrides = owner_overrides or {}
    rules = tenant.get("price_rules") or {}
    prices, loyalty = (customer or {}).get("prices") or {}, D((customer or {}).get("discount_pct") or 0)
    template = with_rules(template, tenant)
    lines = []
    for i, it in enumerate(items):
        _reject_price_keys(it)
        recipe = resolve(template, it["item_key"])
        if recipe is None:
            raise NoRule(f"LARIS has no price rule for {str(it['item_key']).replace('_', ' ')}. Type this quote by hand, or ask the customer for something from your list.")
        qty = D(it["qty"])
        if qty <= 0:
            raise ValueError("the quantity must be above zero")
        basis, cost, below = [], None, []
        attrs, description = it.get("attrs") or {}, None
        if "area" in recipe:
            rule = recipe["area"]
            if it["item_key"] in prices:
                rule = {**rule, "rate": prices[it["item_key"]]}
            billed, size = _area_line(rule, attrs, rule["name"])
            attrs = {k: v for k, v in attrs.items() if k not in ("width", "height", "size_unit")}
            description = f"{rule['name']} ({size})"
            unit_price, source = _q(D(rule["rate"]) * billed), "fixed_rate_card"
            if rule.get("cost") is not None:  # the owner's own cost per unit of area, so the margin floor applies
                basis.append((it["item_key"], billed * qty, D(rule["cost"]), None))
                cost = billed * qty * D(rule["cost"])
        elif "fixed_rate" in recipe:
            unit_price, source = _q(D(template["rate_card"][recipe["fixed_rate"]])), "fixed_rate_card"
        else:
            unit_cost = Decimal(0)
            for b in recipe["bom"]:
                if b["item_key"] not in cost_lookup:
                    raise MissingCost(b["item_key"])
                need = D(b["qty"]) * qty  # the amount of that material this order buys picks the tier
                uc, cid, moq = pick_tier(cost_lookup[b["item_key"]], need)
                if moq is not None:
                    below.append((b["item_key"], need, D(moq)))
                basis.append((b["item_key"], need, D(uc), cid))
                unit_cost += D(b["qty"]) * D(uc)
            for rate, hrs in recipe.get("hours", {}).items():
                rc = D(template["rate_card"][rate])
                basis.append((rate, D(hrs) * qty, rc, None))  # ponytail: rate card has no cost_item row yet
                unit_cost += D(hrs) * rc
            markup = D(rules["markup_pct"] if rules.get("markup_pct") is not None else tenant.get("markup_pct", recipe["markup_pct"]))
            unit_price, source = _q(unit_cost * (1 + markup / 100)), "cost_item_markup"
            cost = sum((q * u for _, q, u, _ in basis), Decimal(0))
        own = it["item_key"] in prices
        if own and "area" not in recipe:
            unit_price, source = _q(D(prices[it["item_key"]])), "fixed_rate_card"
        off = loyalty if loyalty > 0 and not own else None
        if i in overrides:
            unit_price, source = _q(D(overrides[i])), "owner_override"
        lines.append({"line_no": i + 1, "item_key": it["item_key"], "qty": qty, "uom": recipe["uom"],
                      "attrs": attrs, "description": description, "unit_price": unit_price, "price_source": source,
                      "discount_pct": off, "line_total": _q(unit_price * qty * (1 - D(off or 0) / 100)), "line_cost": cost, "basis": basis,
                      "below_moq": below})
    own_price = [l["item_key"] in prices for l in lines]
    gross = sum((_q(l["unit_price"] * l["qty"]) for l in lines), Decimal(0))
    volume = max((D(v["discount_pct"]) for v in rules.get("volume") or [] if gross >= D(v["min_subtotal"])), default=Decimal(0))
    for l, own in zip(lines, own_price):  # order-size discount: the larger of it and the customer's tier, never both
        if volume > D(l["discount_pct"] or 0) and not own:
            l["discount_pct"], l["line_total"] = volume, _q(l["unit_price"] * l["qty"] * (1 - volume / 100))
    today = today or datetime.now(timezone(timedelta(hours=8))).date()  # Malaysia
    for label, amount in _charges(rules, sum((l["line_total"] for l in lines), Decimal(0)), rush, today):
        lines.append({"line_no": len(lines) + 1, "item_key": None, "qty": Decimal(1), "uom": "job", "attrs": {}, "description": label,
                      "unit_price": amount, "price_source": "fixed_rate_card", "line_total": amount, "line_cost": None, "basis": [], "below_moq": []})
    return {"lines": lines, **_totals(lines)}


def _totals(lines) -> dict:
    sub = sum((l["line_total"] for l in lines), Decimal(0))
    costed = [l for l in lines if l["line_cost"] is not None]
    rev = sum((l["line_total"] for l in costed), Decimal(0))
    cost = sum((l["line_cost"] for l in costed), Decimal(0))
    return {"subtotal": sub, "cost": cost, "margin_pct": _pct(rev, cost)}


def _pct(rev: Decimal, cost: Decimal):
    return None if rev == 0 else ((rev - cost) / rev * 100).quantize(CENT, ROUND_HALF_UP)


def margin_guard(quote: dict, min_margin_pct) -> list:
    """Violations: lines (and the quote overall) whose margin is below the floor. Empty = ok."""
    floor, out = D(min_margin_pct), []
    for l in quote["lines"]:
        if l["line_cost"] is None:
            continue
        m = _pct(l["line_total"], l["line_cost"])
        if m is not None and m < floor:
            out.append({"line_no": l["line_no"], "margin_pct": m, "min_margin_pct": floor})
    if quote["margin_pct"] is not None and quote["margin_pct"] < floor:
        out.append({"line_no": None, "margin_pct": quote["margin_pct"], "min_margin_pct": floor})
    return out
