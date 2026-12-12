"""Readiness history: the fixed JS-SEZ readiness figures (src/readiness.py) saved once a week, so progress shows over time. No model, nothing estimated.
Rows are written only through the database function readiness_snapshot_put (db/migrations/0015): never edited, one per business per week."""
from datetime import date, timedelta

from psycopg.types.json import Jsonb

from . import readiness


def week_of(day: date) -> date:
    return day - timedelta(days=day.weekday())  # the Monday


def put(c, tid, today: date, replace: bool = True) -> bool:
    """Work out today's figures and store them as this week's snapshot. replace=False leaves an existing row for the week alone. -> True when written."""
    rep = readiness.checks(readiness.facts(c, tid, today))
    by = {x["key"]: x for x in rep["checks"]}
    return c.execute("select readiness_snapshot_put(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) as ok",
                     (tid, today, rep["score"], rep["done"], rep["total"], Jsonb({k: x["state"] for k, x in by.items()}),
                      by["quote_speed"]["data"]["median_minutes"], by["on_time"]["data"]["pct"], by["chain"]["data"]["pct"], replace)).fetchone()["ok"]


def step(c, tid) -> int:
    """The weekly job (scheduler): the first pass of a week stores the snapshot; later passes see the row and skip (no work every 15 minutes)."""
    from . import pipeline
    today = pipeline.today_my()
    if c.execute("select 1 from readiness_snapshots where tenant_id=%s and week_of=%s", (tid, week_of(today))).fetchone():
        return 0
    return int(put(c, tid, today, replace=False))
