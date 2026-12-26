"""An owner who lost the phone and the recovery codes. (Staff ask their owner: DELETE /api/users/{id}/2fa.)
The LARIS team starts it from the help desk after asking questions. The person is emailed at once with a link that stops it, nothing changes for
WAIT_HOURS, and any sign-in that still passes the second step stops it too. After the wait the right password switches two-step off, once, within
VALID_DAYS. So neither a caller with a good story nor a stolen mailbox is enough alone, and the team never gets into the account."""
import secrets

from . import auth
from .errors import ApiError

WAIT_HOURS, VALID_DAYS = 48, 7
# switches every method off for one person
OFF = "update users set app_2fa=false, email_2fa=false, totp_secret_enc=null, totp_pending_enc=null, totp_last_step=null, totp_recovery=null where id=%s and tenant_id=%s returning id"
OPEN = "stopped_at is null and done_at is null"


def _audit(c, x, event):
    c.execute("insert into audit_log(tenant_id,actor,entity,entity_id,event) values (%s,'laris:team','users',%s,%s)", (x["tenant_id"], x["user_id"], event))


def start(c, email: str) -> tuple[str, object, str | None] | None:
    """(token for the stop link, when it is ready, the owner's language) for the owner accounts of this proven address that have two-step on; None when there are none."""
    us = c.execute("""select id as user_id, tenant_id, language from users where lower(email)=%s and active and email_verified_at is not null and role='owner'
                      and (app_2fa or email_2fa or totp_secret_enc is not null) order by id for update""", (email,)).fetchall()
    if not us:
        return None
    ids = [u["user_id"] for u in us]
    if c.execute(f"select 1 from two_step_resets where user_id=any(%s) and {OPEN} and expires_at > now()", (ids,)).fetchone():
        raise ApiError(409, "already_started", "A reset for this address is already waiting.")
    c.execute(f"update two_step_resets set stopped_at=now() where user_id=any(%s) and {OPEN}", (ids,))  # an old one nobody used
    tok = secrets.token_urlsafe(24)
    for u in us:
        ready = c.execute("""insert into two_step_resets(tenant_id, user_id, stop_sha256, ready_at, expires_at)
                             values (%s, %s, %s, now() + %s * interval '1 hour', now() + %s * interval '1 hour') returning ready_at""",
                          (u["tenant_id"], u["user_id"], auth.token_hash(tok), WAIT_HOURS, WAIT_HOURS + VALID_DAYS * 24)).fetchone()["ready_at"]
        _audit(c, u, "the LARIS team started a two-step reset")
    return tok, ready, us[0]["language"]


def stop(c, where: str, value, why: str) -> int:
    """`where` is one of this module's callers' own column names, never input."""
    rows = c.execute(f"update two_step_resets set stopped_at=now() where {where}=%s and {OPEN} returning user_id, tenant_id", (value,)).fetchall()
    for x in rows:
        _audit(c, x, why)
    return len(rows)


def due(c, user_id) -> None:
    """Right after the password was right, before the second step is asked for."""
    x = c.execute(f"update two_step_resets set done_at=now() where user_id=%s and {OPEN} and ready_at <= now() and expires_at > now() returning user_id, tenant_id",
                  (user_id,)).fetchone()
    if x:
        c.execute(OFF, (user_id, x["tenant_id"]))
        auth.forget_unproven(c, user_id)
        auth.revoke_credentials(c, user_id)
        _audit(c, x, "two-step sign-in switched off by the reset the LARIS team started")
