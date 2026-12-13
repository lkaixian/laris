"""What LHDN MyInvois said when asked whether a TIN belongs to a registration number (table tin_checks, db/migrations/0017_tin_checks.sql). Reads only: the
endpoints in api/gov.py write the rows. Used by readiness (the business's own pair), the Supplier Passport and the e-invoice warning for a customer."""
from datetime import date

from .myinvois import mask

PLAIN = {"valid": "LHDN confirms this tax number belongs to this registration number.",
         "not_found": "LHDN has no taxpayer with this tax number and registration number together.",
         "invalid_input": "LHDN could not read the tax number or the registration number."}
READINESS_DAYS = 180           # a check older than this no longer counts for the readiness score
READINESS_ENVIRONMENTS = ("production",)  # LHDN's sandbox holds test taxpayers, so a sandbox "valid" proves nothing about a real registration


def latest(c, tid, party_id, tin, id_value, *, env=None, within_hours=None, within_days=None):
    """The newest check of exactly this pair (same business or customer, same TIN and registration number), optionally in one environment and recent. None if none."""
    if not tin or not id_value:
        return None
    sql, args = ["select * from tin_checks where tenant_id=%s and party_id is not distinct from %s and tin=%s and id_type='BRN' and id_value=%s"], [tid, party_id, tin, id_value]
    if env:
        sql.append("and environment=%s")
        args.append(env)
    if within_hours:
        sql.append("and checked_at > now() - make_interval(hours => %s)")
        args.append(within_hours)
    if within_days:
        sql.append("and checked_at > now() - make_interval(days => %s)")
        args.append(within_days)
    return c.execute(" ".join(sql) + " order by checked_at desc limit 1", args).fetchone()


def out(row, *, cached=False) -> dict | None:
    """A check as the screens get it. The TIN is masked: the full number stays in the database and the business's own settings."""
    return {"state": row["result"], "message": PLAIN[row["result"]], "checked_on": row["checked_at"].date(), "environment": row["environment"], "tin": mask(row["tin"]), "cached": cached} if row else None


def verified_on(c, tid, tin, brn) -> date | None:
    """The date of the newest valid production check of the business's own TIN + BRN pair within READINESS_DAYS, else None."""
    for env in READINESS_ENVIRONMENTS:
        row = latest(c, tid, None, tin, brn, env=env, within_days=READINESS_DAYS)
        if row and row["result"] == "valid":
            return row["checked_at"].date()
    return None
