"""The owner's own commands for their AI tools: a name, what it is for, and the words the tool gets. They live in LARIS, so a change reaches every connected tool at
once; the tool collects them over MCP (prompts/list and prompts/get in src/api/mcp.py). In Claude Code each one is a slash command of the laris server."""
import re
from uuid import UUID

from fastapi import APIRouter
from pydantic import BaseModel, Field

from ..errors import ApiError
from .deps import Depends, Ctx, audit, guarded, read_ctx, reply, require_owner, write_ctx

r = APIRouter(prefix="/api/settings/ai-commands")
MOST = 20
BLANK = re.compile(r"\{([a-z][a-z0-9_]{0,29})\}")


class CommandIn(BaseModel, extra="forbid"):
    name: str = Field(pattern=r"^[a-z][a-z0-9-]{0,29}$")
    description: str = Field(min_length=1, max_length=200)
    body: str = Field(min_length=1, max_length=4000)


def of(conn, tenant_id) -> list[dict]:
    rows = conn.execute("select id, name, description, body, updated_at from ai_commands where tenant_id=%s order by name", (tenant_id,)).fetchall()
    return [{**x, "asks": blanks(x["body"])} for x in rows]


def blanks(body: str) -> list[str]:
    """What the person fills in: each {word}, once, in order."""
    return list(dict.fromkeys(BLANK.findall(body)))


def fill(body: str, given: dict) -> str:
    return BLANK.sub(lambda m: str(given.get(m[1], m[0]))[:1000], body)


def clean(body: CommandIn) -> tuple[str, str, str]:
    what, words = " ".join(body.description.split()), body.body.strip()
    if not what or not words:
        raise ApiError(422, "empty_command", "Say what the command is for, and write its words.")
    if len(blanks(words)) > 10:
        raise ApiError(422, "too_many_blanks", "A command can ask for at most 10 things.")
    return body.name, what, words


@r.get("")
def commands(ctx: Ctx = Depends(read_ctx)):
    require_owner(ctx)
    return reply(ctx, of(ctx.conn, ctx.tenant_id))


@r.post("")
def add(body: CommandIn, ctx: Ctx = Depends(write_ctx)):
    require_owner(ctx)
    name, what, words = clean(body)
    have = [x["name"] for x in of(ctx.conn, ctx.tenant_id)]
    if name in have:
        raise ApiError(409, "name_taken", "You already have a command with this name.")
    if len(have) >= MOST:
        raise ApiError(409, "too_many", f"At most {MOST} commands. Remove one first.")
    with guarded():
        cid = ctx.conn.execute("insert into ai_commands(tenant_id, name, description, body, updated_by) values (%s,%s,%s,%s,%s) returning id",
                               (ctx.tenant_id, name, what, words, ctx.user_id)).fetchone()["id"]
    audit(ctx, "ai_commands", cid, "AI command added", None, {"name": name})
    return reply(ctx, {"id": cid}, 201)


@r.put("/{cid}")
def change(cid: UUID, body: CommandIn, ctx: Ctx = Depends(write_ctx)):
    require_owner(ctx)
    name, what, words = clean(body)
    if ctx.conn.execute("select 1 from ai_commands where tenant_id=%s and name=%s and id<>%s", (ctx.tenant_id, name, cid)).fetchone():
        raise ApiError(409, "name_taken", "You already have a command with this name.")
    with guarded():
        if not ctx.conn.execute("update ai_commands set name=%s, description=%s, body=%s, updated_by=%s, updated_at=now() where id=%s and tenant_id=%s returning id",
                                (name, what, words, ctx.user_id, cid, ctx.tenant_id)).fetchone():
            raise ApiError(404, "not_found", "no such command")
    audit(ctx, "ai_commands", cid, "AI command changed", None, {"name": name})
    return reply(ctx, {"id": cid})


@r.delete("/{cid}")
def remove(cid: UUID, ctx: Ctx = Depends(write_ctx)):
    require_owner(ctx)
    row = ctx.conn.execute("delete from ai_commands where id=%s and tenant_id=%s returning name", (cid, ctx.tenant_id)).fetchone()
    if not row:
        raise ApiError(404, "not_found", "no such command")
    audit(ctx, "ai_commands", cid, "AI command removed", {"name": row["name"]}, None)
    return reply(ctx, {"id": cid})
