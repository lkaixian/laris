"""The owner's daily briefing: counts and money owed from the records, fixed wording, no AI. Never a cost or margin figure."""
from datetime import timedelta

from . import pipeline, receivables

LINES = {
    "en": ("LARIS briefing {day}", "Jobs due today: {due_today}", "Jobs overdue: {late}", "Invoices overdue: RM{overdue}", "Quotes waiting for the customer: {waiting}",
           "Follow-ups to decide: {followups}", "Licences or permits expiring within 30 days: {permits}"),
    "ms": ("Taklimat LARIS {day}", "Kerja perlu siap hari ini: {due_today}", "Kerja lewat: {late}", "Invois tertunggak: RM{overdue}", "Sebut harga menunggu pelanggan: {waiting}",
           "Susulan perlu diputuskan: {followups}", "Lesen atau permit tamat dalam 30 hari: {permits}"),
    "zh": ("LARIS 每日简报 {day}", "今天到期的工作：{due_today}", "逾期工作：{late}", "逾期发票：RM{overdue}", "等待客户回复的报价：{waiting}",
           "待处理的跟进：{followups}", "30 天内到期的执照或许可证：{permits}"),
}


def text(conn, tenant_id) -> str:
    from .api import receivables as api_receivables
    today = pipeline.today_my()
    j = conn.execute("""select count(*) filter (where due_on = %s) as due_today, count(*) filter (where due_on < %s) as late
                        from jobs where tenant_id=%s and status <> 'done'""", (today, today, tenant_id)).fetchone()
    n = lambda sql, *a: conn.execute(sql, (tenant_id, *a)).fetchone()["n"]  # noqa: E731
    v = {"day": today.strftime("%d/%m/%Y"), **j,
         "overdue": f"{receivables.q(api_receivables.report(conn, tenant_id, today)['overdue']):,.2f}",
         "waiting": n("select count(*) as n from documents where tenant_id=%s and direction='out' and status in ('sent','read')"),
         "followups": n("select count(*) as n from followups f join documents d on d.id = f.document_id where d.tenant_id=%s and f.state in ('pending','drafted')"),
         "permits": n("select count(*) as n from permits where tenant_id=%s and expires_on <= %s", today + timedelta(days=30))}
    lang = (conn.execute("select doc_language from tenants where id=%s", (tenant_id,)).fetchone() or {}).get("doc_language")
    return "\n".join(LINES.get(lang, LINES["en"])).format(**v)
