"""Background jobs. run_once() is the testable unit; start() wraps it in APScheduler (app lifespan, SCHEDULER=1).
Every step runs per tenant in its own transaction and try/except, so one broken tenant cannot roll back or block the others."""
import logging
import os
from datetime import datetime, time, timedelta

from psycopg.types.json import Jsonb

from . import ai_quota, cloud, db, fx, mailer, pipeline, snapshots, stores, tgbots
from . import license as lic
from .templates import load_template

log = logging.getLogger("laris")
last_run = {"at": None, "ok": None, "errors": 0, "last_error": None}  # updated by every run_once; read it through status()


started_at = None  # set by start(): until the first pass is due there is nothing to be late with


def minutes() -> int:
    return int(os.environ.get("SCHEDULER_MINUTES", "15"))


def status() -> dict:
    """The last pass, shown as failed when no pass has finished for three intervals: a hung or dying runner records nothing by itself."""
    out = dict(last_run)
    since = datetime.fromisoformat(out["at"]) if out["at"] else started_at
    if started_at and datetime.now(pipeline.MY) - since > timedelta(minutes=3 * minutes()):
        out.update(ok=False, last_error=out["last_error"] or "overdue")
    return out


def send_mail(*a, **kw) -> bool:
    """The one place the scheduler sends email (tests replace it or mailer.send). Never raises."""
    return mailer.send(*a, **kw)


def purge_old_chats(c) -> int:
    """Chat text carries phone numbers and prices: blank it after RETENTION_DAYS (default 180, 0 keeps everything).
    Quotes, lines and the audit log stay; only the stored message bodies and transcripts go."""
    days = int(os.environ.get("RETENTION_DAYS", "180"))
    if days <= 0:
        return 0
    return c.execute("""update messages set body = '[expired]', transcript = null, media_key = null
                        where created_at < now() - %s * interval '1 day' and (body is distinct from '[expired]' and body is distinct from '[erased]')""",
                     (days,)).rowcount


def purge_stale(c) -> int:
    """Housekeeping across all businesses (ages are in docs/deploy.md): spent or expired email codes (1 day), finished invites (30 days),
    signups never verified (7 days, with their otherwise empty business), supplier reply text (180 days) and catalog photos (90 days).
    Rows stay for replies and catalog items; only the text / image bytes go (empty bytea, the image columns are NOT NULL)."""
    from .api.signup import _drop_pending
    n = c.execute("delete from email_codes where coalesce(used_at, expires_at) < now() - interval '1 day'").rowcount
    n += c.execute("""delete from invites where coalesce(accepted_at, expires_at) < now() - interval '30 days'
                      and (status <> 'pending' or expires_at < now() - interval '30 days')""").rowcount
    for u in c.execute("""select id, tenant_id from users u where not active and email_verified_at is null and created_at < now() - interval '7 days'
                          and not exists (select 1 from users o where o.tenant_id=u.tenant_id and o.id<>u.id) for update""").fetchall():
        _drop_pending(c, u)
        n += 1
    n += c.execute("update rfq_replies set message_text = null where message_text is not null and created_at < now() - interval '180 days'").rowcount
    n += c.execute("delete from booking_slots where starts_at < now() - interval '180 days'").rowcount  # names and numbers of past appointments
    n += c.execute("delete from opportunity_posts where status='pending' and created_at < now() - interval '7 days'").rowcount  # never confirmed: the buyer's address goes with it
    n += c.execute("update opportunity_posts set status='expired', ended_at=now(), contact_email=null where status='live' and needed_by < (now() at time zone 'Asia/Kuala_Lumpur')::date").rowcount
    n += c.execute("update opportunity_posts set contact_email=null where contact_email is not null and status in ('closed','filled','expired','removed')").rowcount
    n += c.execute("delete from form_answers a using forms f where f.id = a.form_id and a.at < now() - f.keep_days * interval '1 day'").rowcount  # as long as the owner of the form chose; null keeps them
    n += c.execute("delete from tickets where status = 'closed' and updated_at < now() - interval '12 months'").rowcount
    n += c.execute("delete from mail_in where seen_at < now() - interval '60 days'").rowcount
    n += c.execute("update tickets set status = 'closed' where status = 'waiting' and updated_at < now() - interval '60 days'").rowcount  # we answered, nobody wrote back
    n += c.execute("update payment_claims set slip = null, mime = null where slip is not null and status = 'refused' and decided_at < now() - interval '90 days'").rowcount  # not a record of any money
    n += c.execute("delete from ai_calls where at < now() - interval '90 days'").rowcount
    n += c.execute("update listing_items set cutout = null where cutout is not null and not in_shop and listing_id in (select id from listings where created_at < now() - interval '90 days')").rowcount  # derived from the photo, so it expires with it
    n += c.execute("update listing_items set crop = ''::bytea where length(crop) > 0 and not in_shop and listing_id in (select id from listings where created_at < now() - interval '90 days')").rowcount
    n += c.execute("update rfq_items set image = ''::bytea where length(image) > 0 and created_at < now() - interval '90 days'").rowcount  # the photo sent to suppliers
    n += c.execute("update listings set image = ''::bytea where length(image) > 0 and created_at < now() - interval '90 days'").rowcount
    return n


def expire_quotes(c, tid) -> int:
    return c.execute("""update documents set status='expired', decision_reason='validity period ended'
                        where tenant_id=%s and direction='out' and status in ('sent','read') and valid_until < current_date""", (tid,)).rowcount


def queue_followups(c, tid, template) -> int:
    hrs = load_template(template)["followup_hours"]
    return c.execute(
        """insert into followups(document_id, due_at, reason)
           select d.id, now(), 'no reply after ' || %s::text || 'h' from documents d
           where d.tenant_id=%s and d.direction='out' and d.status in ('sent','read')
             and d.sent_at < now() - %s * interval '1 hour'
             and not exists (select 1 from followups f where f.document_id=d.id)""", (hrs, tid, hrs)).rowcount


def remind_jobs(c, tid) -> int:
    """One email per person listing their jobs due today or overdue; a job is reminded at most once per calendar day there.
    Recipient: the assignee (verified email), else the active owners with a verified email. Returns the emails sent."""
    if lic.status(c, tid)["read_only"]:
        return 0
    today = pipeline.today_my()
    jobs = c.execute(
        """select j.id, j.assignee_id, coalesce(d.doc_no, j.title) as doc_no, coalesce(p.name, 'no customer') as customer,
                  (%s::date - j.due_on) as days_overdue
           from jobs j left join documents d on d.id = j.quote_id left join parties p on p.id = coalesce(d.party_id, j.party_id)
           where j.tenant_id=%s and j.status <> 'done' and j.due_on <= %s
             and (j.remind_sent_at is null or j.remind_sent_at < %s) order by j.due_on, coalesce(d.doc_no, j.title), j.id""",
        (today, tid, today, datetime.combine(today, time.min, db.tz()))).fetchall()
    if not jobs:
        return 0
    people = {u["id"]: u for u in c.execute(
        "select id, name, email, language, role::text as role from users where tenant_id=%s and active and email is not null and email_verified_at is not null", (tid,))}
    owners = [u for u in people.values() if u["role"] == "owner"]
    to: dict[str, dict] = {}  # lower-cased email -> {user, jobs}
    skipped = 0
    for j in jobs:
        who = [people[j["assignee_id"]]] if j["assignee_id"] in people else [] if j["assignee_id"] else owners
        skipped += not who
        for u in who:
            to.setdefault(u["email"].lower(), {"user": u, "jobs": []})["jobs"].append(j)
    base = mailer.base_url()
    sent = 0
    for e in to.values():
        if send_mail(e["user"]["email"], *mailer.job_reminder_mail(e["user"]["name"], e["jobs"], f"{base}/#/jobs" if base else None, e["user"]["language"]), category="job_reminder"):
            c.execute("update jobs set remind_sent_at = now() where id = any(%s)", ([j["id"] for j in e["jobs"]],))
            sent += 1
    log.info("job reminders: %s email(s) sent, %s job(s) without a recipient", sent, skipped)
    return sent


def remind_payments(c, tid, svc=None) -> int:
    """Overdue-payment reminders to customers, only for a business whose owner turned automatic reminders on (off by default). Returns the number sent."""
    if lic.status(c, tid)["read_only"] or not c.execute("select 1 from tenants where id=%s and auto_payment_reminders", (tid,)).fetchone():
        return 0
    from .api import receivables
    from .api.deps import Services
    return sum(x["status"] == "sent" for x in receivables.send_due(c, svc or Services(), tid, source="scheduler"))


def remind_permits(c, tid) -> int:
    """Email the owners about licences and permits close to expiry, once per threshold (api/ops.PERMIT_DAYS). Returns the emails sent."""
    from .api.ops import PERMIT_DAYS, permit_rows
    if lic.status(c, tid)["read_only"]:
        return 0
    owners = c.execute("select email, language from users where tenant_id=%s and active and role='owner' and email is not null and email_verified_at is not null", (tid,)).fetchall()
    sent = 0
    for p in permit_rows(c, tid):
        due = None if p["days_left"] is None else min((d for d in PERMIT_DAYS if p["days_left"] <= d), default=None)  # no expiry, nothing to remind
        if due is None or (p["reminded_at_days"] is not None and p["reminded_at_days"] <= due):
            continue
        ok = sum(bool(send_mail(o["email"], *mailer.permit_mail(p["name"], p["expires_on"], p["days_left"], o["language"]), category="permit_reminder")) for o in owners)
        if ok:
            c.execute("update permits set reminded_at_days=%s where id=%s", (due, p["id"]))
        sent += ok
    return sent


def remind_imports(c, tid) -> int:
    """Overseas orders (switch CROSSBORDER_GUIDE): email the owners once each when the Form E is still missing 7 days before the estimated ship date, when the
    self-billed e-invoice is due within 7 days, and 3 days before the estimated arrival. Each is recorded in import_files.reminded so it is sent once."""
    from . import flags
    if not flags.on("CROSSBORDER_GUIDE") or lic.status(c, tid)["read_only"]:
        return 0
    from .api.import_guide import due_on
    today = pipeline.today_my()
    owners = c.execute("select email, language from users where tenant_id=%s and active and role='owner' and email is not null and email_verified_at is not null", (tid,)).fetchall()
    sent = 0
    for f in c.execute("""select f.id, f.reminded, f.form_e_received_on, f.est_ship_on, f.est_arrival_on, f.cleared_on, f.k1_ref, d.status, d.doc_no, sp.country,
                                 exists (select 1 from einvoice_submissions e where e.import_file_id=f.id and e.status in ('submitted','valid')) as billed
                          from import_files f join chain_docs d on d.id=f.po_id left join supplier_profiles sp on sp.supplier_id=d.party_id where f.tenant_id=%s and d.status not in ('cancelled','void')""", (tid,)).fetchall():
        due = []
        if f["country"] == "CN":  # ACFTA Form E
            if f["form_e_received_on"] is None and f["est_ship_on"] and 0 <= (f["est_ship_on"] - today).days <= 7:
                due.append(("form_e", str(f["est_ship_on"]), f["est_ship_on"]))
        if f["cleared_on"] and not f["billed"] and (due_on(f["cleared_on"]) - today).days <= 7:
            due.append(("self_billed", str(f["cleared_on"]), due_on(f["cleared_on"])))
        if f["est_arrival_on"] and not f["k1_ref"] and not f["cleared_on"] and 0 <= (f["est_arrival_on"] - today).days <= 3:
            due.append(("arrival", str(f["est_arrival_on"]), f["est_arrival_on"]))
        for key, mark, on in due:
            if f["reminded"].get(key) == mark:  # sent once per date: a corrected date earns a new reminder
                continue
            if sum(bool(send_mail(o["email"], *mailer.import_mail(key, f["doc_no"], on, o["language"]), category="import_reminder")) for o in owners):
                c.execute("update import_files set reminded = reminded || %s where id=%s", (Jsonb({key: mark}), f["id"]))
                sent += 1
    return sent


def plan_bills(c, tid) -> int:
    """LARIS's own bill for the business's plan (src/api/billing.py): runs while read-only too, that is when it matters."""
    from .api.billing import run_renewals
    return run_renewals(c, tid)


def remind_sst(c, tid) -> int:
    """Email the owners 7 days before the SST return deadline of the taxable period they chose (src/sst_return.py), once per deadline. Returns the emails sent."""
    from . import sst_return
    if lic.status(c, tid)["read_only"]:
        return 0
    t = c.execute("select sst_registered, sst_period_parity as parity, sst_reminded_for from tenants where id=%s", (tid,)).fetchone()
    if not t["sst_registered"] or not t["parity"]:
        return 0
    today = pipeline.today_my()
    nxt = sst_return.next_deadline(t["parity"], today)
    days = (nxt["deadline"] - today).days
    if days > sst_return.REMIND_DAYS or t["sst_reminded_for"] == nxt["deadline"]:
        return 0
    owners = c.execute("select email, language from users where tenant_id=%s and active and role='owner' and email is not null and email_verified_at is not null", (tid,)).fetchall()
    ok = sum(bool(send_mail(o["email"], *mailer.sst_mail(nxt["start"], nxt["end"], nxt["deadline"], days, o["language"]), category="sst_reminder")) for o in owners)
    if ok:
        c.execute("update tenants set sst_reminded_for=%s where id=%s", (nxt["deadline"], tid))
    return ok


def send_briefing(c, tid, svc=None) -> int:
    """The daily briefing to the owner's own Telegram, once a day from BRIEFING_HOUR (default 8, on the business's clock), only when switched on."""
    now, token = datetime.now(db.tz()), tgbots.staff_token(c, tid)
    if not token or now.hour < int(os.environ.get("BRIEFING_HOUR", "8")) or lic.status(c, tid)["read_only"]:
        return 0
    if not c.execute("select 1 from tenants where id=%s and daily_briefing and briefing_sent_on is distinct from %s", (tid, now.date())).fetchone():
        return 0
    from . import briefing
    from .api.deps import Services
    from .api.ops import briefing_chats
    body, sent, svc = briefing.text(c, tid), 0, svc or Services()
    for chat in briefing_chats(c, tid):
        try:
            svc.send("telegram", chat, body, token)
            sent += 1
        except Exception as e:  # never the exception text: it can carry a URL with a token
            log.warning("briefing send failed: %s", type(e).__name__)
    if sent:
        c.execute("update tenants set briefing_sent_on=%s where id=%s", (now.date(), tid))
    return sent


def followup_hours_ok(now) -> bool:
    return 9 <= now.hour < 18


def auto_followups(c, tid, svc=None) -> int:
    """Send pending quote follow-ups itself, only when the owner switched it on: business hours, quotes still open and unanswered, up to the
    owner's value limit and number a day. The wording is pipeline.followup_text (fixed). A failed send is tried again the next day."""
    now = datetime.now(db.tz())
    if lic.status(c, tid)["read_only"] or not followup_hours_ok(now):
        return 0
    t = c.execute("select auto_followups as on_, auto_followup_daily_max as cap, auto_followup_max_value as top from tenants where id=%s", (tid,)).fetchone()
    if not t or not t["on_"]:  # no row: an unverified signup the purge removed during this pass
        return 0
    start = datetime.combine(now.date(), time.min, db.tz())
    used = c.execute("select count(*) as n from followups f join documents d on d.id=f.document_id where d.tenant_id=%s and f.auto_tried_at >= %s", (tid, start)).fetchone()["n"]
    if used >= t["cap"]:
        return 0
    rows = c.execute(
        """select f.id, f.document_id from followups f join documents d on d.id = f.document_id
           where d.tenant_id=%s and d.direction='out' and f.state='pending' and d.status in ('sent','read') and (d.valid_until is null or d.valid_until >= %s)
             and (f.auto_tried_at is null or f.auto_tried_at < %s) and not exists (select 1 from jobs j where j.quote_id = d.id)
             and not exists (select 1 from messages m where m.direction='in' and (m.document_id = d.id or m.enquiry_id = d.enquiry_id) and m.created_at > d.sent_at)
             and (select coalesce(sum(round(l.qty * l.unit_price * (1 - coalesce(l.discount_pct, 0) / 100), 2)), 0) from document_lines l
                  where l.document_id = d.id and not l.is_header) <= %s
           order by f.due_at limit %s for update of f skip locked""", (tid, now.date(), start, t["top"], t["cap"] - used)).fetchall()
    from .api.deps import Services
    svc, sent = svc or Services(), 0
    for f in rows:
        try:
            with c.transaction():  # a database error here must not undo the marks of those already sent: they would be sent again
                ok = pipeline.send_followup(c, svc.send, f["document_id"])
        except Exception as e:  # never the exception text: it can carry a URL with a token
            log.warning("automatic follow-up not delivered: %s", type(e).__name__)
            ok = False
        c.execute("update followups set auto_tried_at=now(), state=case when %s then 'sent' else state end where id=%s", (ok, f["id"]))
        if ok:
            c.execute("insert into audit_log(tenant_id,actor,entity,entity_id,event) values (%s,'system:scheduler','followups',%s,'follow-up sent automatically')", (tid, f["id"]))
            sent += 1
    return sent


def ask_reviews(c, tid, svc=None) -> int:
    from .api.customer import ask_reviews as run
    return run(c, tid, svc)


def recurring(c, tid) -> int:
    from .api.finance import run_recurring
    return run_recurring(c, tid)


def owner_report(c, tid, svc=None) -> int:
    from .api.extras import send_owner_report
    return send_owner_report(c, tid, svc)


def workflows(c, tid) -> int:
    from .api.extras import find_matches
    return find_matches(c, tid)


def deliver_webhooks(c, tid) -> int:
    """Tell the business's own systems about new events (src/outbound.py: public https addresses only)."""
    from . import outbound, tgbots
    return 0 if lic.status(c, tid)["read_only"] else outbound.deliver(c, tid, tgbots.decrypt)


SCHED_LOCK = 7412340002  # pg_try_advisory_lock key: with two instances running, only one does a pass at a time


def run_once() -> dict:
    """One pass, skipped (all zeros) when another instance holds the lock. See _run."""
    import psycopg
    try:
        with psycopg.connect(db.url(), autocommit=True, prepare_threshold=None, connect_timeout=15) as lk:
            if not lk.execute("select pg_try_advisory_lock(%s)", (SCHED_LOCK,)).fetchone()[0]:
                log.info("scheduler: another instance is running a pass, skipped")
                return {"expired": 0, "followups": 0, "purged": 0, "reminders": 0}
            out = _run()
            for st in stores.opened():  # a store that is shut waits: nothing here can read it
                bad, why = last_run["errors"], last_run["last_error"]
                with db.within(st):
                    if delete_due_businesses():
                        with db.tx("owner", "system:scheduler", tenant=db.ALL_TENANTS) as c:
                            empty = not c.execute("select 1 from tenants limit 1").fetchone()
                        if empty:
                            stores.drop(st)
                            log.info("scheduler: deleted store %s with its database", st.id)
                            continue
                    more = _run()
                    stores.tidy(st)
                out = {k: out[k] + more[k] for k in out}
                last_run.update(errors=last_run["errors"] + bad, last_error=last_run["last_error"] or why, ok=last_run["ok"] and not bad)
            if stores.domain():
                stores.sweep()
            return out  # the lock is released when `lk` closes
    except Exception as e:  # a pass that could not even start (database unreachable) is a failed pass
        last_run.update(at=datetime.now(pipeline.MY).isoformat(), ok=False, errors=1, last_error=type(e).__name__)
        raise


def delete_due_businesses() -> int:
    """Businesses whose owner asked for deletion WAIT_DAYS ago (src/api/closing.py). One transaction each."""
    with db.tx("owner", "system:scheduler", tenant=db.ALL_TENANTS) as c:
        due = c.execute("select id from tenants where delete_after <= now()").fetchall()
    for t in due:
        with db.tx("owner", "system:scheduler", tenant=db.ALL_TENANTS) as c:
            c.execute("select laris_purge_tenant(%s)", (t["id"],))
        log.info("scheduler: deleted business %s", str(t["id"])[:8])
    return len(due)


def _run() -> dict:
    """Per tenant: blank old chat text, expire sent quotes past valid_until (allowed transition, owner-level system actor), queue a
    follow-up for sent/read quotes with no decision after the template's followup_hours (once per quote), and email job reminders."""
    out, errors, last = {"expired": 0, "followups": 0, "purged": 0, "reminders": 0}, 0, None
    try:
        with db.tx("owner", "system:scheduler", tenant=db.ALL_TENANTS) as c:
            tenants = c.execute("select id, trade_template from tenants order by name, id").fetchall()
    except Exception as e:
        log.warning("scheduler: could not list tenants: %s", type(e).__name__)
        tenants, errors, last = [], 1, type(e).__name__
    try:
        with db.tx("owner", "system:scheduler", tenant=db.ALL_TENANTS) as c:
            log.info("scheduler: purged %s stale row(s)", purge_stale(c))
    except Exception as e:
        errors, last = errors + 1, type(e).__name__
        log.warning("scheduler: purge failed: %s %s", type(e).__name__, getattr(getattr(e, "diag", None), "message_primary", "") or "")  # a database error names the column or table, never row values
    try:
        delete_due_businesses()
    except Exception as e:
        errors, last = errors + 1, type(e).__name__
        log.warning("scheduler: business deletion failed: %s %s", type(e).__name__, getattr(getattr(e, "diag", None), "message_primary", "") or "")
    for t in tenants:
        for key, step in (("purged", lambda c: purge_old_chats(c)), ("expired", lambda c: expire_quotes(c, t["id"])),
                          ("followups", lambda c: queue_followups(c, t["id"], t["trade_template"])), ("webhooks", lambda c: deliver_webhooks(c, t["id"])), ("rate", lambda c: fx.refresh(c, t["id"])), ("photos", lambda c: ai_quota.roll(c, t["id"])), ("snapshots", lambda c: snapshots.step(c, t["id"])), # one transaction each: a step that fails must not undo the record of what another already sent
                          *(("reminders", lambda c, f=f: f(c, t["id"])) for f in (remind_jobs, remind_payments, remind_permits, remind_imports, remind_sst, plan_bills, send_briefing, auto_followups, ask_reviews, recurring, owner_report, workflows))):
            try:
                with db.tx("owner", "system:scheduler", tenant=str(t["id"])) as c:  # its own transaction, scoped to the tenant
                    n = step(c)
                if key in out:  # webhooks are not part of the pass counts
                    out[key] += n
            except Exception as e:  # no row data in the log, only the exception type
                errors, last = errors + 1, type(e).__name__
                log.warning("scheduler: tenant %s failed: %s", str(t["id"])[:8], type(e).__name__)
    try:
        if not stores.here():
            cloud.check_licences()  # self-hosted only (LARIS_CLOUD_URL)
    except Exception as e:
        errors, last = errors + 1, type(e).__name__
        log.warning("scheduler: licence check failed: %s", type(e).__name__)
    last_run.update(at=datetime.now(pipeline.MY).isoformat(), ok=not errors, errors=errors, last_error=last)
    return out


def start():
    from apscheduler.schedulers.background import BackgroundScheduler
    global started_at
    started_at = datetime.now(pipeline.MY)
    s = BackgroundScheduler()

    def every(fn, **kw):  # name: in a compiled release every function would be called "cython_function_or_method" in the log
        s.add_job(fn, "interval", max_instances=1, name=f"{fn.__module__}.{fn.__name__}", **kw)

    every(run_once, minutes=minutes())
    from . import statuspage  # local: statuspage imports this module
    from . import download_notify, downloadpage, own, tghook, ticket_mail, watch
    from .api import helper_bot
    every(downloadpage.safe_sync, minutes=15, next_run_time=started_at + timedelta(seconds=30))
    every(download_notify.safe_run, minutes=15, next_run_time=started_at + timedelta(minutes=5))
    every(ticket_mail.safe_collect, minutes=1, next_run_time=started_at + timedelta(seconds=45))
    every(ticket_mail.safe_late, minutes=5, next_run_time=started_at + timedelta(minutes=2))
    every(helper_bot.safe_lapse, minutes=1, next_run_time=started_at + timedelta(seconds=50))
    every(statuspage.safe_tell, minutes=1, next_run_time=started_at + timedelta(minutes=1))
    every(tghook.safe_point, minutes=10, next_run_time=started_at + timedelta(seconds=15))
    if own.own():
        every(watch.safe_look, minutes=1, next_run_time=started_at + timedelta(seconds=20))
    every(statuspage.sample, minutes=1, next_run_time=started_at)
    s.start()
    return s
