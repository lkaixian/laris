"""Landed-cost estimate for an imported order. Pure Decimal arithmetic, no model and no lookup: every rate is typed in by the person (LARIS never invents a duty,
tax or freight figure). Each line is rounded half-up to 0.01 and the total is the sum of the rounded lines, so the lines always add up to the total.

    CIF      = goods + insurance + freight, each converted to MYR at the stored rate
    duty     = CIF x duty rate
    excise   = (CIF + duty) x excise rate
    sales tax= (CIF + duty + excise) x sales tax rate
    landed   = CIF + duty + excise + sales tax + fees + local delivery

Tests: tests/test_landed_cost.py. The two worked examples there are worked by hand from this formula; they are NOT published customs examples,
and a person still has to check the formula and two published examples against Royal Malaysian Customs guidance (docs/crossborder/RULES.md)."""
from decimal import ROUND_HALF_UP, Decimal

CENT = Decimal("0.01")


def q(x) -> Decimal:
    return Decimal(str(x)).quantize(CENT, ROUND_HALF_UP)


def estimate(*, goods, insurance=0, freight=0, rate=1, duty_pct=0, excise_pct=0, sales_pct=0, fees=0, delivery=0, qty=None, freight_myr=0) -> dict:
    """Amounts of goods, insurance and freight are in the supplier's currency; rate is MYR per 1 unit of it. fees, delivery and freight_myr (a quoted freight price) are already MYR."""
    rate = Decimal(str(rate))
    if rate <= 0:
        raise ValueError("rate must be above zero")
    g, i, f = (q(Decimal(str(x)) * rate) for x in (goods, insurance, freight))
    f += q(freight_myr)  # a freight quote already in ringgit
    cif = g + i + f
    duty = q(cif * Decimal(str(duty_pct)) / 100)
    excise = q((cif + duty) * Decimal(str(excise_pct)) / 100)
    sales = q((cif + duty + excise) * Decimal(str(sales_pct)) / 100)
    fees, delivery = q(fees), q(delivery)
    landed = cif + duty + excise + sales + fees + delivery
    out = {"goods_myr": g, "insurance_myr": i, "freight_myr": f, "cif": cif, "duty": duty, "excise": excise, "sales_tax": sales, "fees": fees, "delivery": delivery, "landed": landed}
    if qty and Decimal(str(qty)) > 0:
        out["per_unit"] = (landed / Decimal(str(qty))).quantize(Decimal("0.0001"), ROUND_HALF_UP)
    return out
