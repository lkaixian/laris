"""The help desk by email. An answer goes out in the reporter's language with the answer in it; a reply to that email lands on the report.
Replies are fetched, not pushed: LARIS asks Mailtrap's inbound inbox once a minute, so nothing on this server has to be open for it.
MAILTRAP_INBOUND_ADDRESS (where a reply goes) and MAILTRAP_INBOUND_ID (that inbox's number); without both, the emails say to answer on the page.
MAILTRAP_INBOUND_TOKEN when the sending token may not read that inbox."""
import html
import logging
import os
import re
from datetime import datetime

import httpx

from . import db, mailer, pipeline, worktime

log = logging.getLogger("laris")
API = "https://mailtrap.io/api/inbound/inboxes"
CUT = "~~~~~~~~~~"  # everything from this line down is our own email quoted back
KEY = re.compile(r"\[(\d{4,12})-([0-9a-f]{12})\]")
AUTO = re.compile(r"^\s*(automatic reply|auto(matic)?[ -]?(reply|response)|out of office|undeliverable|undelivered mail|delivery status notification|mail delivery (failed|subsystem)|balasan automatik|自动回复|自動回覆)", re.I)
MAX_NEW = 40  # reports made from emails in a day

W = {
    "en": dict(new="We have your report", new_p="Thank you for writing to us. A person reads every report. We will email you the answer.", ans="We answered your report", closed="We answered and closed your report",
               hi="Hello,", go="Open the report", reply="To write back, reply to this email or open the report.", page="To write back, open the report. Replies to this email are not read.",
               again="If it is not solved, write back and the report opens again.", soon="We answer within {days} working day (Monday to Friday, {open} to {close}, Malaysia time).",
               first="Your plan has priority support: we answer within {hours} working hours (Monday to Friday, {open} to {close}, Malaysia time).", cut="Write your reply above this line",
               private="The link is private: anyone who has it can read the report. We never ask for a password or a code. If this was not you, open the link and delete the report.",
               foot="You got this email because this address was entered in LARIS report {no}."),
    "ms": dict(new="Laporan anda telah diterima", new_p="Terima kasih kerana menulis kepada kami. Setiap laporan dibaca oleh orang. Kami akan menghantar jawapan melalui e-mel.", ans="Kami telah menjawab laporan anda", closed="Kami telah menjawab dan menutup laporan anda",
               hi="Salam,", go="Buka laporan", reply="Untuk membalas, balas e-mel ini atau buka laporan.", page="Untuk membalas, buka laporan. Balasan kepada e-mel ini tidak dibaca.",
               again="Jika belum selesai, balas dan laporan akan dibuka semula.", soon="Kami menjawab dalam {days} hari bekerja (Isnin hingga Jumaat, {open} hingga {close}, waktu Malaysia).",
               first="Pelan anda mempunyai sokongan keutamaan: kami menjawab dalam {hours} jam bekerja (Isnin hingga Jumaat, {open} hingga {close}, waktu Malaysia).", cut="Tulis balasan anda di atas baris ini",
               private="Pautan ini peribadi: sesiapa yang memilikinya boleh membaca laporan. Kami tidak pernah meminta kata laluan atau kod. Jika ini bukan anda, buka pautan dan padam laporan.",
               foot="Anda menerima e-mel ini kerana alamat ini dimasukkan dalam laporan LARIS {no}."),
    "zh": dict(new="我们已收到您的反馈", new_p="感谢您的来信。每条反馈都有人阅读，我们会通过电子邮件答复您。", ans="我们已答复您的反馈", closed="我们已答复并关闭您的反馈",
               hi="您好，", go="打开反馈", reply="如需回复，请直接回复此邮件或打开反馈页面。", page="如需回复，请打开反馈页面。直接回复此邮件不会被阅读。",
               again="如果问题仍未解决，请回复，反馈会重新打开。", soon="我们会在 {days} 个工作日内答复（周一至周五，{open} 至 {close}，马来西亚时间）。",
               first="您的套餐享有优先支持：我们会在 {hours} 个工作小时内答复（周一至周五，{open} 至 {close}，马来西亚时间）。", cut="请在此行上方填写回复",
               private="此链接是私密的：持有链接的人都能阅读反馈。我们绝不会索取密码或验证码。如果不是您本人，请打开链接并删除反馈。",
               foot="您收到此邮件，是因为 LARIS 反馈 {no} 中填写了此地址。"),
    "ta": dict(new="உங்கள் அறிக்கை கிடைத்தது", new_p="எங்களுக்கு எழுதியதற்கு நன்றி. ஒவ்வொரு அறிக்கையையும் ஒருவர் படிக்கிறார். பதிலை மின்னஞ்சலில் அனுப்புவோம்.", ans="உங்கள் அறிக்கைக்குப் பதிலளித்தோம்", closed="உங்கள் அறிக்கைக்குப் பதிலளித்து மூடினோம்",
               hi="வணக்கம்,", go="அறிக்கையைத் திற", reply="பதிலெழுத, இந்த மின்னஞ்சலுக்குப் பதிலளிக்கவும் அல்லது அறிக்கையைத் திறக்கவும்.", page="பதிலெழுத, அறிக்கையைத் திறக்கவும். இந்த மின்னஞ்சலுக்கான பதில்கள் படிக்கப்படுவதில்லை.",
               again="இன்னும் தீரவில்லை என்றால் பதிலெழுதுங்கள், அறிக்கை மீண்டும் திறக்கும்.", soon="{days} வேலை நாளுக்குள் பதிலளிப்போம் (திங்கள் முதல் வெள்ளி வரை, {open} முதல் {close} வரை, மலேசிய நேரம்).",
               first="உங்கள் திட்டத்தில் முன்னுரிமை ஆதரவு உள்ளது: {hours} வேலை நேரத்திற்குள் பதிலளிப்போம் (திங்கள் முதல் வெள்ளி வரை, {open} முதல் {close} வரை, மலேசிய நேரம்).", cut="உங்கள் பதிலை இந்த வரிக்கு மேலே எழுதவும்",
               private="இந்த இணைப்பு தனிப்பட்டது: இதை வைத்திருக்கும் எவரும் அறிக்கையைப் படிக்கலாம். நாங்கள் ஒருபோதும் கடவுச்சொல் அல்லது குறியீட்டைக் கேட்பதில்லை. இது நீங்கள் இல்லையென்றால், இணைப்பைத் திறந்து அறிக்கையை நீக்கவும்.",
               foot="LARIS அறிக்கை {no} இல் இந்த முகவரி உள்ளிடப்பட்டதால் இந்த மின்னஞ்சல் வந்தது."),
}


OURS = {"LARIS", *(v for w in W.values() for v in w.values())}  # stands above the cut line when our email is quoted back


def _env(k: str) -> str:
    return (os.environ.get(k) or "").strip()


def address() -> str | None:
    """Where a reply to the desk goes, once somebody reads that inbox."""
    return _env("MAILTRAP_INBOUND_ADDRESS") if _env("MAILTRAP_INBOUND_ID") else None


def mail(t: dict, url: str, answer: str | None = None, closed: bool = False) -> tuple[str, str, str]:
    """To the person who reported something: received (no answer), or our answer. Their own words are never in it: the address is not proven."""
    w = W[t["lang"]]
    title = w["closed" if closed else "ans"] if answer else w["new"]
    lines = [x.strip() for x in answer.splitlines() if x.strip()] if answer else [w["new_p"], w["first" if t.get("priority") else "soon"].format(days=worktime.REPLY_DAYS, hours=worktime.PRIORITY_HOURS, open=worktime.SUPPORT["open"], close=worktime.SUPPORT["close"])]
    blocks = [("note", f"{CUT} {w['cut']} {CUT}")] if address() else []
    blocks += [("p", w["hi"]), *(("p", x) for x in lines), *([("p", w["again"])] if closed else []), ("button", w["go"], url),
               ("note", w["reply" if address() else "page"]), ("note", w["private"])]
    return mailer._mail(f"{title} [{t['no']}-{t['mail_key']}]", title, w["reply" if address() else "page"], blocks, w["foot"].format(no=t["no"]), lang=t["lang"])


def words(m: dict) -> str:
    """What the person typed: without our email quoted under it, the "On ... wrote:" line above that, and "> " lines."""
    s = m.get("text_body") or html.unescape(re.sub(r"<[^<>]+>", "", re.sub(r"(?i)<br\s*/?>|</(p|div|tr|li)>|<table\b[^<>]*>", "\n", re.sub(r"(?is)<(style|script|head)\b.*?(?:</\1>|(?=<body\b)|\Z)", "", m.get("html_body") or ""))))
    s = s.replace("\x00", "").replace("\r\n", "\n").replace("\xa0", " ").replace("\u200c", "")
    quoted = CUT in s
    out = [x.rstrip() for x in s.split(CUT, 1)[0].split("\n") if not x.lstrip().startswith(">")]
    while out and (not out[-1].strip() or quoted and " ".join(out[-1].split()) in OURS):
        out.pop()
    if quoted and out:  # the mail program's own words about what it quotes: "On ... wrote:", or a block with our subject in it
        n = next((i for i, x in enumerate(reversed(out)) if not x.strip()), len(out))  # lines since the last empty one
        tail = " ".join(out[-n:])
        if KEY.search(tail) and n <= 8:
            del out[-n:]
        elif re.search(r"[:：]\s*$", tail) and re.search(r"@|\d{4}", tail):
            del out[-(n if n <= 3 else 1):]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(out)).strip()[:5000]


def _get(path: str, **params) -> dict:
    r = httpx.get(f"{API}/{_env('MAILTRAP_INBOUND_ID')}/messages{path}", params=params, timeout=15,
                  headers={"Authorization": f"Bearer {_env('MAILTRAP_INBOUND_TOKEN') or _env('MAILTRAP_API_TOKEN')}"})
    r.raise_for_status()
    return r.json()


def take(c, m: dict) -> tuple[int, str, str] | None:
    """One email onto the desk: (number, app, what happened) for the team, or None when it is not for the desk."""
    from .api import tickets  # local: tickets imports this module
    sub, who = str(m.get("subject") or "").replace("\x00", ""), re.search(r"[^\s<>\"]+@[^\s<>\"]+", str(m.get("from") or "")[:500])
    head = {str(k).lower(): str(v).lower() for k, v in m["headers"].items()} if isinstance(m.get("headers"), dict) else {}
    if AUTO.search(sub) or head.get("auto-submitted", "no") != "no" or not who or re.match(r"(mailer-daemon|postmaster|no-?reply)@", who[0], re.I):
        return None  # a machine wrote it
    text, k = words(m), KEY.search(sub)
    t = k and c.execute("select * from tickets where no=%s and mail_key=%s for update", (int(k[1]), k[2])).fetchone()
    lost = len(m.get("attachments") or [])
    if not text and not lost:
        return None
    text = text or "(no words, only files)"
    if t:
        if c.execute("select count(*) n from ticket_messages where ticket_id=%s", (t["id"],)).fetchone()["n"] >= tickets.MAX_MESSAGES:
            return None
        what = "The sender wrote again by email"
    else:  # somebody wrote to the address themselves
        if c.execute("select count(*) n from tickets where version='email' and created_at > now() - interval '1 day'").fetchone()["n"] >= MAX_NEW:
            return None
        email = tickets.download_notify.clean(who[0])
        t = c.execute("insert into tickets(app, version, kind, title, email) values ('other','email','question',%s,%s) returning *",
                      ((KEY.sub("", sub).strip() or "An email")[:140], email)).fetchone()
        what = "A new report by email"
    tickets._say(c, t, "sender", text, "open", by_mail=True)
    if lost:
        tickets._say(c, t, "note", f"{lost} file(s) came with this email and are not here. Ask the sender to add them on the page.", None)
    return t["no"], t["app"], f"Priority support. {what}" if tickets.first(c, t["id"]) else what


def collect(limit: int = 5) -> int:
    """New emails onto the desk. Each in its own transaction, marked as read together with what it changed."""
    from .api import tickets
    if not address() or not tickets._team():
        return 0
    n, last = 0, None
    for _ in range(limit):  # pages
        page = _get("", **({"last_id": last} if last else {}))
        ids = [str(x["id"]) for x in page.get("data") or []]
        with tickets._tx() as c:
            seen = {x["id"] for x in c.execute("select id from mail_in where id = any(%s)", (ids,)).fetchall()}
        for i in reversed([i for i in ids if i not in seen]):  # oldest first
            try:
                m = _get(f"/{i}")
                with tickets._tx() as c:
                    if not c.execute("insert into mail_in(id) values (%s) on conflict do nothing returning id", (i,)).fetchone():
                        continue  # another worker took it
                    got = take(c, m)
            except Exception as e:  # tried again next time; the emails after it do not wait for it
                log.warning("ticket mail: an email could not be read: %s", type(e).__name__)
                continue
            if got:
                n += 1
                mailer.send(tickets._team(), *mailer.ticket_team_mail(*got, f"{mailer.base_url() or tickets.HOME}/#/tickets/{got[0]}"), category="ticket")
        last = page.get("last_id")
        if not last or seen or not ids:
            break
    return n


def safe_collect():
    try:
        with db.within(None):
            collect()
    except Exception as e:  # never the words or the address
        log.warning("ticket mail: could not read the inbox: %s", type(e).__name__)


def late(now: datetime | None = None) -> int:
    """One email to the team when three quarters of the promised time (src/worktime.py) is gone and nobody has answered, so there is still time to keep it."""
    from .api import tickets
    if not tickets._team() or not mailer.enabled():
        return 0
    now, n = now or datetime.now(pipeline.MY), 0
    with tickets._tx() as c:
        rows = c.execute(f"select no, app, late_told_at, {tickets.PRIORITY} priority, {tickets.SINCE} since from tickets t where status='open' order by no").fetchall()
    for x in rows:
        if not x["since"] or (x["late_told_at"] and x["late_told_at"] >= x["since"]):
            continue
        waited, most = worktime.minutes(x["since"], now, worktime.SUPPORT), worktime.promised(x["priority"])
        if waited * 4 < most * 3:
            continue
        what = f"{'Priority support. ' if x['priority'] else ''}Waiting {waited / 60:.0f} of {most / 60:.0f} working hours"
        if not mailer.send(tickets._team(), *mailer.ticket_team_mail(x["no"], x["app"], what, f"{mailer.base_url() or tickets.HOME}/#/tickets/{x['no']}"), category="ticket"):
            break  # email is not working now: the next run tries again
        with tickets._tx() as c:
            c.execute("update tickets set late_told_at=%s where no=%s", (now, x["no"]))
        n += 1
    return n


def safe_late():
    try:
        with db.within(None):
            late()
    except Exception as e:
        log.warning("ticket mail: could not look for late reports: %s", type(e).__name__)
