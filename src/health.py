"""Owner health readout: each check is a tiny function returning an item dict or None. Messages name settings, never their values."""
import logging
import os
import shutil
import time

from . import ai_services, auth, backup_state, db, mailer, ocr, own, probe, scheduler, tgbots, vision
from . import license as lic

log = logging.getLogger("laris")
RANK = {"info": 1, "warn": 2, "critical": 3}


def _item(level, code, message, fix):
    return {"level": level, "code": code, "message": message, "fix": fix}


def _deployed() -> bool:
    return bool(os.environ.get("REPLIT_DEPLOYMENT") or os.environ.get("REPL_DEPLOYMENT"))


def _set(name: str) -> bool:
    return bool(os.environ.get(name, "").strip())


def email_off(ctx):
    if not mailer.enabled():
        return _item("warn", "email_off", "Email is off, so sign-up codes, password resets and quotes cannot be emailed.", "Set MAILTRAP_API_TOKEN in Secrets and restart.")


def email_sandbox(ctx):
    if mailer.enabled() and _set("MAILTRAP_INBOX_ID"):
        return _item("info", "email_sandbox", "Email goes to a test inbox, so nobody receives it.", "Remove MAILTRAP_INBOX_ID from Secrets when you are ready to send real email.")


def rls_bypass(ctx):
    if db.rls_status(ctx.conn)[0]:
        return _item("critical", "rls_bypass", "The database login can see every business's data; businesses are not kept apart.", "Connect as the laris_app role (db/roles.sql) in DATABASE_URL.")


def demo_mode(ctx):
    if auth.header_mode_allowed(ctx.conn):
        return (_item("critical", "demo_mode", "Demo mode is on: anyone who can reach this site can act as the owner without signing in.",
                      "Set a password for the owner (BOOTSTRAP_OWNER_USERNAME / BOOTSTRAP_OWNER_PASSWORD), set REQUIRE_USER_TOKEN=1 and remove DEMO_MODE.")
                if _deployed() else
                _item("info", "demo_mode", "Demo mode is on: no sign-in is needed on this machine.", "Before going live, remove DEMO_MODE and give the owner a password."))


def scheduler_off(ctx):
    if os.environ.get("SCHEDULER") != "1":
        return _item("warn", "scheduler_off", "The background runner is off: follow-ups, expiry, clean-up and job reminders will not run.", "Set SCHEDULER=1 in Secrets and restart.")


def scheduler_failing(ctx):
    st = scheduler.status()
    if st["errors"] or st["ok"] is False:
        return _item("warn", "scheduler_failing", "The last background run had errors or is overdue, so some follow-ups or reminders may have been skipped.", "Check the server log for 'scheduler' lines.")


def ntp_offline(ctx):
    s = lic.status(ctx.conn, ctx.tenant_id)
    if s["enforced"] and s["clock"] and s["clock"]["source"] != "ntp":
        return _item("info", "ntp_offline", "The server cannot reach an internet time service, so the licence uses the machine's own clock.", "Allow outbound UDP port 123 (pool.ntp.org, time.google.com).")


def licence(ctx):
    s = lic.status(ctx.conn, ctx.tenant_id)
    if s["standing"]:
        return _item("warn" if s["standing"]["level"] == "warning" else "critical", "account_standing", "The LARIS team has put a notice on this account.", "Owner: open Licence to read the reason, put it right or appeal.")
    if s["status"] == "expired":
        return _item("critical", "licence_expiring", "Your licence has expired and changes are paused.", "Owner: open Licence, request or activate a new licence.")
    if s["status"] == "overdue":
        return _item("warn", "licence_expiring", "Your plan payment is overdue. Everything works until " + s["halts_at"][:10] + ", then changes pause.", "Owner: open Licence and pay the bill.")
    if s["status"] == "expiring":
        return _item("warn", "licence_expiring", f"Your licence ends in {max(s['days_left'], 0)} day(s).", "Owner: open Licence and request a renewal.")


def ilmu_not_set(ctx):
    if not any(x.get("text") for x in ai_services.listed()):
        return _item("info", "ilmu_not_set", "The AI that reads customer messages is not set up.", "Add a service: LARIS Enterprise, AI services." if own.own() else "Set ILMU_API_KEY in Secrets and restart.")


def vision_not_set(ctx):
    if vision.missing_env():
        return _item("info", "vision_not_set", "Reading product photos is not set up.", "Set " + " and ".join(vision.missing_env()) + " in Secrets and restart.")


def ai_trouble(ctx):
    """An own server's AI services: one that fails, a limit that is reached, a number the owner wanted to hear about."""
    if ai_services.own() and (w := ai_services.warnings()):
        return _item("warn", "ai_service", " ".join(w), "LARIS Enterprise, AI services: test the service, change its limit, or move another one up.")


def limit_near(ctx):
    """An own server's processor, memory or storage near the limit its owner set (src/watch.py looks every minute)."""
    from . import watch
    if own.own() and (t := [x["text"] for k, x in watch.troubles.items() if k in ("cpu", "memory", "disk", "disk_full", "free")]):
        return _item("warn", "limit_near", " ".join(t), "LARIS Enterprise, Usage and limits: raise the limit or make room.")


def whatsapp_not_set(ctx):
    if not (_set("WHATSAPP_TOKEN") and _set("WHATSAPP_PHONE_NUMBER_ID")) and not tgbots.has_number(ctx.conn, ctx.tenant_id):
        return _item("info", "whatsapp_not_set", "WhatsApp is not connected.", "Connect your WhatsApp Business account under Channels.")


def _own_bot(ctx) -> bool:
    return bool(ctx.conn.execute("select 1 from tenant_telegram_bots where tenant_id=%s", (ctx.tenant_id,)).fetchone())


def telegram_not_set(ctx):
    if not _own_bot(ctx) and (not _set("TELEGRAM_BOT_TOKEN") or tgbots.server_bot_off(ctx.conn, ctx.tenant_id)):
        return _item("info", "telegram_not_set", "Telegram is not connected.", "Connect your Telegram bot under Channels.")


def telegram_helper_not_set(ctx):
    if not tgbots.helper() and not _own_bot(ctx) and not tgbots.shared_for(ctx.conn, ctx.tenant_id):  # without a helper the business's own bot does it
        return _item("info", "telegram_helper_not_set", "Owners and staff cannot link their Telegram accounts yet.",
                     "Connect your Telegram bot under Channels: your own people are linked through it.")


def ocr_missing(ctx):
    if not (shutil.which("tesseract") or os.path.isdir(ocr.TESS_DIR)):
        return _item("info", "ocr_missing", "Text reading for scanned documents (Tesseract) is not installed.", "Install Tesseract on the server, or install paddleocr.")


def public_url_unset(ctx):
    if not _set("APP_PUBLIC_URL"):
        return _item("warn", "public_url_unset", "The site's public address is not set, so links in emails may be wrong.", "Set APP_PUBLIC_URL (for example https://yourshop.example) in Secrets.")


def secret_key_unset(ctx):
    if not _set("SECRET_KEY"):
        return _item("critical" if _deployed() else "warn", "secret_key_unset", "No secret key is set, so security codes are derived from the database address.", "Set SECRET_KEY to a long random value in Secrets.")


def proxy_not_trusted(ctx):
    if _deployed() and os.environ.get("TRUST_PROXY") != "1":
        return _item("warn", "proxy_not_trusted", "Every visitor looks like the same address, so one bad login streak can lock everyone out.", "Set TRUST_PROXY=1 in Secrets.")


def no_owner_email(ctx):
    if not ctx.conn.execute("select 1 from users where role = 'owner' and active and email is not null and email <> '' limit 1").fetchone():
        return _item("warn", "no_owner_email", "No active owner has an email address, so nobody can recover a lost password.", "Open Account from the menu under your name, then Your email, Add an email.")


def privacy_dpo_missing(ctx):
    if not ctx.conn.execute("select 1 from tenant_privacy where tenant_id=%s and dpo_name <> '' and (dpo_email <> '' or dpo_phone <> '')", (ctx.tenant_id,)).fetchone():
        new = ctx.conn.execute("select min(email_verified_at) > now() - interval '7 days' as new from users where tenant_id=%s and role='owner'", (ctx.tenant_id,)).fetchone()["new"]
        return _item("info" if new else "warn", "privacy_dpo_missing",  # not the first thing a new shop reads: on Home after a week
                     "No data protection officer contact is recorded (the amended PDPA asks for one).", "Owner: add the officer's name and email or phone under Settings, Privacy.")


def breach_overdue(ctx):
    n = ctx.conn.execute("""select count(*) as n from breach_incidents where status = 'open' and commissioner_notified_at is null
                            and (significant_harm or coalesce(people_affected, 0) > 1000) and detected_at + interval '72 hours' < now()""").fetchone()["n"]
    if n:
        return _item("critical", "breach_overdue", f"{n} open data breach(es) passed 72 hours with no Commissioner notice recorded.",
                     "Owner: notify the Commissioner now (confirm the rule at pdp.gov.my) and record the time in the breach register.")


def ai_not_reviewed(ctx):
    if not ctx.conn.execute("select 1 from tenant_ai where tenant_id=%s", (ctx.tenant_id,)).fetchone():
        return _item("info", "ai_not_reviewed", "The Assistant still works in its old mode because AI settings have not been reviewed.", "Owner: review AI settings and choose Off, Guide only, or Guide plus my data.")


def privacy_requests_waiting(ctx):
    n = ctx.conn.execute("select count(*) as n from data_requests where tenant_id=%s and status='pending' and requested_at < now() - interval '3 days'",
                         (ctx.tenant_id,)).fetchone()["n"]
    if n:
        return _item("warn", "privacy_requests_waiting", f"{n} customer privacy request(s) have waited more than 3 days.", "Owner: open Settings, Privacy, and erase or dismiss each request.")


def backup_stale(ctx):
    """Only where a backup folder is configured (docker-compose): a failed run, a stale dump or a failed restore drill is critical (src/backup_state.py)."""
    st = backup_state.assess()
    if st and st["level"] == "bad":
        return _item("critical", st["code"] if st["code"] == "backup_stale" else "backup_failed", st["message"], st["fix"])


def backup_offsite(ctx):
    """Warn while the backups never leave this machine, the newest off-site copy is old, or the monthly restore drill is due."""
    st = backup_state.assess()
    if st and st["level"] == "warn":
        return _item("warn", st["code"], st["message"], st["fix"])


CHECKS = (backup_stale, backup_offsite, email_off, email_sandbox, rls_bypass, demo_mode, scheduler_off, scheduler_failing, ntp_offline, licence, ilmu_not_set, vision_not_set, ai_trouble, limit_near,
          whatsapp_not_set, telegram_not_set, telegram_helper_not_set, ocr_missing, public_url_unset, secret_key_unset, proxy_not_trusted, no_owner_email, privacy_dpo_missing, breach_overdue, privacy_requests_waiting, ai_not_reviewed)


# What a shop owner can act on themselves. Everything else is about the server and is for whoever runs it.
SHOP = {no_owner_email, privacy_dpo_missing, breach_overdue, privacy_requests_waiting, ai_not_reviewed, licence, telegram_not_set, whatsapp_not_set}


def runs_server(ctx) -> bool:
    """On our own service only the platform admin runs the server. On a business's own server (no LICENSE_ISSUER_EMAIL) its owner does."""
    issuer = os.environ.get("LICENSE_ISSUER_EMAIL", "").strip().lower()
    return not issuer or bool(ctx.conn.execute("select 1 from users where id=%s and email_verified_at is not null and lower(email)=%s", (ctx.user_id, issuer)).fetchone())


def _svc(key, state):
    return {"key": key, "state": state}


def services(ctx, live: bool = False, force: bool = False) -> tuple[list[dict], str | None]:
    """Every part LARIS depends on, one row each: ok = working when last checked; set = configured but never tested (we call
    Telegram, ILMU and the rest only when asked to); warn = working with a problem; down = broken; off = not set up or switched off."""
    from .api.assistant import rag_on  # lazy: the api package imports this module
    out = []

    def add(key, fn):
        try:
            with ctx.conn.transaction():
                state = fn()
            out.append(_svc(key, state))
        except Exception as e:  # a broken probe shows as down, the type only is logged
            log.warning("service probe %s failed: %s", key, type(e).__name__)
            out.append(_svc(key, "down"))

    def database():
        ctx.conn.execute("select 1").fetchone()
        return "warn" if db.rls_status(ctx.conn)[0] else "ok"

    def licence_state():
        s = lic.status(ctx.conn, ctx.tenant_id)
        return "off" if not s["enforced"] else {"active": "ok", "free": "ok", "expiring": "warn", "overdue": "warn"}.get(s["status"], "down")

    def clock_state():
        s = lic.status(ctx.conn, ctx.tenant_id)
        return "off" if not s["enforced"] else "ok" if s["clock"] and s["clock"]["source"] == "ntp" else "warn"

    def scheduler_state():
        st = scheduler.status()
        return "off" if os.environ.get("SCHEDULER") != "1" else "warn" if st["errors"] or st["ok"] is False else "ok"

    ai = ctx.conn.execute("select * from tenant_ai where tenant_id=%s", (ctx.tenant_id,)).fetchone()
    rag = rag_on(ai)

    def mcp_state():
        keys = ctx.conn.execute("select 1 from api_keys where tenant_id=%s and (role_id is not null or link_id is not null) and link_ready and revoked_at is null limit 1", (ctx.tenant_id,)).fetchone()
        return "off" if not keys else "set" if rag else "warn"  # keys exist but the owner has not agreed to record reading: every call is refused

    add("database", database)
    add("licence", licence_state)
    add("clock", clock_state)
    add("scheduler", scheduler_state)
    add("rag", lambda: "set" if rag else "off")
    add("mcp", mcp_state)
    add("ilmu", lambda: "set" if any(x.get("text") for x in ai_services.listed()) else "off")
    add("vision", lambda: "off" if vision.missing_env() else "set")
    add("ocr", lambda: "ok" if shutil.which("tesseract") or os.path.isdir(ocr.TESS_DIR) else "off")
    add("email", lambda: "off" if not mailer.enabled() else "warn" if _set("MAILTRAP_INBOX_ID") else "set")
    add("telegram", lambda: "set" if _own_bot(ctx) or _set("TELEGRAM_BOT_TOKEN") and not tgbots.server_bot_off(ctx.conn, ctx.tenant_id) else "off")
    add("telegram_helper", lambda: "set" if tgbots.helper() else "off")
    def backups_state():
        st = backup_state.assess()
        return "off" if not st else {"ok": "ok", "warn": "warn", "bad": "down"}[st["level"]]

    add("backups", backups_state)
    add("whatsapp", lambda: "set" if _set("WHATSAPP_TOKEN") and _set("WHATSAPP_PHONE_NUMBER_ID") or tgbots.has_number(ctx.conn, ctx.tenant_id) else "off")
    found, at = probe.run(ctx, out, force) if live else probe.last(ctx.tenant_id)  # run is the only place this readout calls out to the network
    def shown(v):  # a remembered result never hides that the service was switched off or has a problem in its settings
        f = found.get(v["key"], {})
        return v if v["state"] not in ("set", "warn") or (v["state"] == "warn" and f.get("state") == "ok") else {**v, **f}
    for v in out:  # which service it is, as its owner named it: nothing to rename here when another one takes over
        if (kind := {"ilmu": "text", "vision": "photo"}.get(v["key"])) and v["state"] != "off" and (able := ai_services.use(kind)):
            v["by"] = able[0]["name"]
    return [shown(v) for v in out], at


def report(ctx, live: bool = False, force: bool = False) -> dict:
    items = []
    for chk in CHECKS if runs_server(ctx) else [c for c in CHECKS if c in SHOP]:
        try:
            with ctx.conn.transaction():  # a database error in one must not end the others
                it = chk(ctx)
            if it:
                items.append(it)
        except Exception as e:  # one broken check yields no item; the type only, the text could carry a URL or a secret
            log.warning("health check %s failed: %s", chk.__name__, type(e).__name__)
    items.sort(key=lambda i: -RANK[i["level"]])
    svc, at = services(ctx, live, force)
    return {"level": items[0]["level"] if items else "ok", "items": items, "services": svc, **({"checked_at": at} if at else {})}
