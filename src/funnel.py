"""Onboarding funnel: how far each business has got, read from records that already exist. Counts only, no names, no money.
Seven milestones in the order a new business usually reaches them; a business may skip one, so `reached` counts each on its own."""
MILESTONES = ("signup", "price_rule", "enquiry", "quote", "order", "invoice", "payment")
MIN_GROUP = 5  # a group smaller than this is shown as "<5": a figure about one or two businesses is about those businesses

SQL = """select t.id,
  (select min(created_at) from users where tenant_id = t.id) as signup,
  t.price_rules_first_at as price_rule,
  (select min(created_at) from enquiries where tenant_id = t.id) as enquiry,
  (select min(sent_at) from documents where tenant_id = t.id and direction = 'out') as quote,
  (select min(created_at) from jobs where tenant_id = t.id and quote_id is not null) as "order",
  (select min(issued_at) from deal_docs where tenant_id = t.id and kind = 'invoice' and status <> 'void') as invoice,
  (select min(created_at) from payments where tenant_id = t.id and reverses_payment_id is null) as payment
  from tenants t"""


def mine(c, tenant_id) -> dict:
    """{milestone: timestamp or None} for one business."""
    return dict(c.execute(SQL + " where t.id = %s", (tenant_id,)).fetchone())


def next_step(m: dict) -> str | None:
    """The first milestone not reached yet (signup is always reached), or None when all are."""
    return next((k for k in MILESTONES if not m.get(k)), None)


def shown(n: int):
    return n if n >= MIN_GROUP else f"<{MIN_GROUP}"


def platform(c) -> dict:
    """Run with scope '*' (admin only). -> {"businesses", "steps": [{"key", "reached"}]}; each figure is a number or "<5"."""
    rows = c.execute(SQL + " where t.name not ilike '%%synthetic%%'").fetchall()  # the synthetic demo cohort is not a real business
    return {"businesses": shown(len(rows)), "steps": [{"key": k, "reached": shown(sum(bool(r[k]) for r in rows))} for k in MILESTONES]}
