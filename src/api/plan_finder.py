"""A few questions from a new owner: suggest a plan, remember the one they pick, and hide the parts they did not ask for (src/features.py).
Under /api/license, so it works before any licence exists. The suggestion is advice only: nothing here grants or limits a plan."""
from typing import Literal

from fastapi import APIRouter, Depends
from psycopg.types.json import Jsonb
from pydantic import BaseModel, Field

from .. import features, license as lic
from ..errors import ApiError
from .deps import Ctx, audit, read_ctx, reply, require_owner, write_ctx

r = APIRouter(prefix="/api/license")
ORDER = ["free", "starter", "standard", "pro", "custom"]


def recommend(people: int, quotes: int, income: str | None, needs) -> str:
    """The smallest plan that fits. The thresholds follow the plan list: seats, the Free quote limit, job board in Standard, suppliers and assistant in Pro."""
    rank = max(1 if people > 1 or quotes > 20 else 0,
               3 if people > 10 else 2 if people > 3 else 0,
               2 if "jobs" in needs or income == "over_3m" else 0,
               3 if "suppliers" in needs or "assistant" in needs else 0,
               4 if people > lic.PLANS["pro"]["seats"] else 0)
    return ORDER[rank]


class Answers(BaseModel, extra="forbid"):
    people: int = Field(ge=1, le=10000)
    quotes: int = Field(ge=0, le=1_000_000)  # a month
    income: Literal["under_300k", "300k_3m", "over_3m"] | None = None  # a year, RM; optional
    needs: list[str] = Field(default_factory=list, max_length=len(features.FEATURES))


class Choice(BaseModel, extra="forbid"):
    chosen: Literal["free", "starter", "standard", "pro", "custom"] | None  # None: skipped


def _profile(ctx: Ctx) -> dict | None:
    return ctx.conn.execute("select profile from tenants where id=%s", (ctx.tenant_id,)).fetchone()["profile"]


def _save(ctx: Ctx, profile: dict):
    ctx.conn.execute("update tenants set profile=%s where id=%s", (Jsonb(profile), ctx.tenant_id))
    return reply(ctx, {"profile": profile})


@r.get("/profile")
def get_profile(ctx: Ctx = Depends(read_ctx)):
    require_owner(ctx)
    return reply(ctx, {"profile": _profile(ctx)})


@r.post("/profile")
def answer(body: Answers, ctx: Ctx = Depends(write_ctx)):
    require_owner(ctx)
    if set(body.needs) - set(features.FEATURES):
        raise ApiError(422, "unknown_feature", "No such feature.")
    off = [k for k in features.FEATURES if k not in body.needs]
    ctx.conn.execute("update tenants set features_off=%s where id=%s", (off, ctx.tenant_id))
    pick = recommend(body.people, body.quotes, body.income, body.needs)
    audit(ctx, "tenants", ctx.tenant_id, "plan finder", None, {"recommended": pick, "off": off})
    return _save(ctx, {**body.model_dump(), "recommended": pick, "chosen": pick})


@r.put("/profile")
def choose(body: Choice, ctx: Ctx = Depends(write_ctx)):
    require_owner(ctx)
    return _save(ctx, {**(_profile(ctx) or {}), "chosen": body.chosen})
