"""The LARIS bot's message handling: link/unlink, one-tap bot creation, questions to the LARIS team. Routes stay in webhooks.py, which imports this lazily."""
import hashlib
import logging
import re

from .. import db, mailer, own_bots, tgbots, tgpoll
from ..channels import telegram
from ..channels.base import InboundMessage
from ..errors import ApiError
from . import webhooks as w
from .deps import HITS, Ctx, throttle

log = logging.getLogger("laris")
SUPPORT_CMD = re.compile(r"\s*/(?:start(?:@\w+)?\s+support|support(?:@\w+)?)(?:\s+(.+))?\s*$", re.I | re.S)
TICKETS_CMD = re.compile(r"\s*/tickets?(@\w+)?\s*$", re.I)
NEWBOT_CMD = re.compile(r"\s*/(?:start(?:@\w+)?\s+newbot|newbot(?:@\w+)?)\s*$", re.I)
MYBOTS_CMD = re.compile(r"\s*/mybots?(?:@\w+)?\s*$", re.I)
FOLLOW_CMD = re.compile(r"\s*/start(?:@\w+)?\s+t_([0-9a-f]{32})\s*$", re.I)  # the button on a report's own page (web/src/Report.tsx)
OWN_CMD = re.compile(r"\s*/start(?:@\w+)?\s+own_(\w{6,40})\s*$", re.I)  # the link an own server showed (src/own_bots.py)
T = {  # the words of the LARIS bot; {home} = this server's address, {bot}, {shop}. \x02 and \x03 = bold from here to there (telegram.bold)
    "en": {"hello": "👋 \x02Hello, this is LARIS.\x03\n\n💬 \x02Need help?\x03\nWrite your question here. A person from our team answers in this chat.\n\n"
                    "🤖 \x02Want a Telegram bot for your shop?\x03\nLink your LARIS account first (/link). Then you create the bot with one tap.",
           "ask": "✏️ What would you like to ask? Write it as a reply to this message.", "ask_hint": "Your question",
           "words": "✏️ Write your question in words first. You then get a link where you can add pictures.",
           "linked": "✅ \x02You are linked to LARIS\x03 ({shop}).\n\n📸 \x02Add products:\x03 send a product photo with the caption /catalog\n📄 \x02Record prices:\x03 forward a supplier's price list or PDF",
           "yours": "\n\n🤖 The bot of your shop is @{bot}. Customers write there; this chat is for you and your team.", "h_end": "\n\n🔓 /unlink ends the link.",
           "page_b": "📊 Open my page", "ask_b": "💬 Ask LARIS", "tickets_b": "🎫 My questions", "bot_b": "🤖 Open @{bot}", "sign_b": "🔗 Link my account", "make_b": "🤖 Create my shop's bot",
           "how": "🔗 \x02Link your LARIS account\x03\n\n1. Sign in to LARIS and open your Account page.\n2. Press \"Link my Telegram\" and choose for how long: until you unlink it, 7 days, 1 day or 1 hour.\n\n🔓 Send /unlink here at any time to end it.",
           "open": "with us", "waiting": "answered", "closed": "closed",
           "tickets": "🎫 Your questions. Press one to read it and write back.\n\n✏️ You can also reply to our message about it here.",
           "open_b": "🎫 Open this question", "follow": "🔔 \x02You follow this report here:\x03 {title}\n\nOur answers come to this chat.\n\n↩️ To write to us about it, reply to this message.",
           "no_follow": "⚠️ That link does not work. The report was deleted, or another Telegram already follows it.",
           "no_tickets": "🎫 You have not asked us anything from this chat yet.", "next": "\n\n👉 \x02Next:\x03 create a Telegram bot for {shop}. Press the button, or send /newbot.",
           "make": "🤖 \x02Create the bot of {shop}\x03\n\n1. Press the button below.\n2. Confirm in Telegram.\n\nLARIS connects it by itself, and we write here when it works.",
           "has_bot": "🤖 {shop} already has a bot: @{bot}.\n\nTo use another one, disconnect it first in LARIS under Settings, Channels.",
           "not_linked": "🔗 \x02Link your LARIS account first\x03, so that the bot belongs to your shop.\n\nSign in at {home}, open Settings, Channels, and press \"Link my Telegram\".",
           "not_owner": "🙏 Only the owner of the business can create its bot.",
           "several": "🙏 You own more than one business on LARIS, so we cannot tell which one the bot is for. Create it in BotFather and paste its token under Settings, Channels.",
           "unavailable": "🙏 Bots cannot be created here right now. Try again later, or create one in BotFather and paste its token under Settings, Channels.",
           "bots": "📋 \x02{shop}\x03: {n} of {most}", "bots_own": " (your own server)", "no_bot": "no bot yet", "bots_end": "\n\n⚙️ Open your page to change the name, description and replies of each one.",
           "bots_none": "📋 You have no bot yet.",
           "own_make": "🤖 \x02Create a bot for {shop}\x03\n\nIt will belong to the LARIS server of that business. Go on only if you started this in LARIS yourself.\n\n1. Press the button below.\n2. Confirm in Telegram.\n3. Go back to LARIS: it connects the bot by itself.",
           "own_bad": "⚠️ That link is no longer good. Start again in LARIS on your server.",
           "own_done": "🎉 \x02@{bot} is made.\x03\n\nGo back to LARIS on your server. It connects the bot within a few seconds.\n\n📋 /mybots shows all your bots.",
           "tries": "⏳ Too many tries. Please wait an hour, or ask for a new link in the LARIS dashboard.", "bad_code": w.BAD_CODE,
           "taken": "⚠️ This Telegram account is already linked to someone else at {shop}. Send /unlink from it first.",
           "done": "✅ \x02Linked to {shop}\x03 as {name}{span}.\n\n📸 \x02Add products:\x03 send a product photo with the caption /catalog\n📄 \x02Record prices:\x03 forward a supplier's price list\n\n🔓 /unlink ends the link.",
           "1": " for 1 hour", "24": " for 1 day", "168": " for 7 days", "gone": "🔓 Disconnected. Send /link to link it again.", "none": w.NOT_LINKED,
           "over": "⏰ Your Telegram is no longer linked to LARIS: the time you chose is over. Send /link to link it again.",
           "bot_on": "🎉 \x02Your bot @{bot} is connected.\x03\n\nCustomers can message it now. Open it and write \"hi\" to try it."},
    "ms": {"hello": "👋 \x02Salam, ini LARIS.\x03\n\n💬 \x02Perlukan bantuan?\x03\nTulis soalan anda di sini. Ahli pasukan kami akan menjawab dalam sembang ini.\n\n"
                    "🤖 \x02Mahu bot Telegram untuk kedai anda?\x03\nPautkan akaun LARIS anda dahulu (/link). Kemudian anda cipta bot itu dengan satu tekan.",
           "ask": "✏️ Apa yang anda ingin tanya? Tulis sebagai balasan kepada mesej ini.", "ask_hint": "Soalan anda",
           "words": "✏️ Tulis soalan anda dahulu. Kemudian anda akan mendapat pautan untuk menambah gambar.",
           "linked": "✅ \x02Anda dipautkan kepada LARIS\x03 ({shop}).\n\n📸 \x02Tambah produk:\x03 hantar gambar produk dengan kapsyen /catalog\n📄 \x02Rekod harga:\x03 majukan senarai harga atau PDF pembekal",
           "yours": "\n\n🤖 Bot kedai anda ialah @{bot}. Pelanggan menulis di sana; sembang ini untuk anda dan pasukan anda.", "h_end": "\n\n🔓 /unlink menamatkan pautan.",
           "page_b": "📊 Buka halaman saya", "ask_b": "💬 Tanya LARIS", "tickets_b": "🎫 Soalan saya", "bot_b": "🤖 Buka @{bot}", "sign_b": "🔗 Pautkan akaun saya", "make_b": "🤖 Cipta bot kedai saya",
           "how": "🔗 \x02Pautkan akaun LARIS anda\x03\n\n1. Log masuk ke LARIS dan buka halaman Akaun anda.\n2. Tekan \"Pautkan Telegram saya\" dan pilih tempohnya: sehingga anda menyahpautnya, 7 hari, 1 hari atau 1 jam.\n\n🔓 Hantar /unlink di sini pada bila-bila masa untuk menamatkannya.",
           "open": "dengan kami", "waiting": "dijawab", "closed": "ditutup",
           "tickets": "🎫 Soalan anda. Tekan satu untuk membacanya dan membalas.\n\n✏️ Anda juga boleh membalas mesej kami mengenainya di sini.",
           "open_b": "🎫 Buka soalan ini", "follow": "🔔 \x02Anda mengikuti laporan ini di sini:\x03 {title}\n\nJawapan kami akan tiba dalam sembang ini.\n\n↩️ Untuk menulis kepada kami tentangnya, balas mesej ini.",
           "no_follow": "⚠️ Pautan itu tidak berfungsi. Laporan itu sudah dipadam, atau Telegram lain sudah mengikutinya.",
           "no_tickets": "🎫 Anda belum bertanya apa-apa daripada sembang ini.", "next": "\n\n👉 \x02Seterusnya:\x03 cipta bot Telegram untuk {shop}. Tekan butang, atau hantar /newbot.",
           "make": "🤖 \x02Cipta bot {shop}\x03\n\n1. Tekan butang di bawah.\n2. Sahkan dalam Telegram.\n\nLARIS menyambungkannya sendiri, dan kami akan menulis di sini apabila ia berfungsi.",
           "has_bot": "🤖 {shop} sudah mempunyai bot: @{bot}.\n\nUntuk menggunakan bot lain, putuskan sambungannya dahulu dalam LARIS di Tetapan, Saluran.",
           "not_linked": "🔗 \x02Pautkan akaun LARIS anda dahulu\x03, supaya bot itu milik kedai anda.\n\nLog masuk di {home}, buka Tetapan, Saluran, dan tekan \"Pautkan Telegram saya\".",
           "not_owner": "🙏 Hanya pemilik perniagaan boleh mencipta botnya.",
           "several": "🙏 Anda memiliki lebih daripada satu perniagaan di LARIS, jadi kami tidak tahu bot itu untuk yang mana. Cipta dalam BotFather dan tampal tokennya di Tetapan, Saluran.",
           "unavailable": "🙏 Bot tidak dapat dicipta di sini sekarang. Cuba lagi nanti, atau cipta dalam BotFather dan tampal tokennya di Tetapan, Saluran.",
           "bots": "📋 \x02{shop}\x03: {n} daripada {most}", "bots_own": " (pelayan anda sendiri)", "no_bot": "belum ada bot", "bots_end": "\n\n⚙️ Buka halaman anda untuk menukar nama, penerangan dan balasan setiap satu.",
           "bots_none": "📋 Anda belum mempunyai bot.",
           "own_make": "🤖 \x02Cipta bot untuk {shop}\x03\n\nBot ini akan menjadi milik pelayan LARIS perniagaan itu. Teruskan hanya jika anda sendiri memulakannya dalam LARIS.\n\n1. Tekan butang di bawah.\n2. Sahkan dalam Telegram.\n3. Kembali ke LARIS: ia menyambungkan bot itu sendiri.",
           "own_bad": "⚠️ Pautan itu tidak lagi boleh digunakan. Mulakan semula dalam LARIS di pelayan anda.",
           "own_done": "🎉 \x02@{bot} sudah dicipta.\x03\n\nKembali ke LARIS di pelayan anda. Ia menyambungkan bot itu dalam beberapa saat.\n\n📋 /mybots menunjukkan semua bot anda.",
           "tries": "⏳ Terlalu banyak percubaan. Sila tunggu sejam, atau minta pautan baharu di papan pemuka LARIS.", "bad_code": "⚠️ Pautan itu tidak berfungsi. Minta yang baharu di papan pemuka LARIS (Pasukan, Pautkan Telegram).",
           "taken": "⚠️ Akaun Telegram ini sudah dipautkan kepada orang lain di {shop}. Hantar /unlink daripadanya dahulu.",
           "done": "✅ \x02Dipautkan kepada {shop}\x03 sebagai {name}{span}.\n\n📸 \x02Tambah produk:\x03 hantar gambar produk dengan kapsyen /catalog\n📄 \x02Rekod harga:\x03 majukan senarai harga pembekal\n\n🔓 /unlink menamatkan pautan.",
           "1": " selama 1 jam", "24": " selama 1 hari", "168": " selama 7 hari", "gone": "🔓 Pautan diputuskan. Hantar /link untuk memautkannya semula.", "none": "🔗 Minta pemilik perniagaan anda menghantar pautan daripada papan pemuka LARIS.",
           "over": "⏰ Telegram anda tidak lagi dipautkan kepada LARIS: tempoh yang anda pilih sudah tamat. Hantar /link untuk memautkannya semula.",
           "bot_on": "🎉 \x02Bot anda @{bot} telah disambungkan.\x03\n\nPelanggan boleh menghantar mesej kepadanya sekarang. Buka dan tulis \"hai\" untuk mencubanya."},
}
ICON = {"open": "🕒", "waiting": "💬", "closed": "✅"}  # a question's state, in the list of them
PRESS = {"/support", "/tickets", "/newbot", "/link", "/mybots"}  # what a button of this bot may say in the person's place: only commands that change nothing by themselves


def _ms(lang) -> str:
    return "ms" if (lang or "").startswith("ms") else "en"


def _say(m, key: str, **kw) -> str:
    return T[_ms(m.lang)][key].format(home=mailer.base_url() or "LARIS", **kw)


def _ask_keys(m) -> list[dict]:
    return [{"text": _say(m, "ask_b"), "callback_data": "/support"}, {"text": _say(m, "tickets_b"), "callback_data": "/tickets"}]


def _page() -> str | None:
    """The page inside Telegram, which takes only https addresses."""
    base = mailer.base_url() or ""
    return f"{base}/telegram.html" if base.startswith("https://") and not tgpoll.on() else None


def _open_key(m, no: int) -> dict:
    return {"text": _say(m, "open_b"), "web_app": {"url": f"{_page()}?ticket={no}"}}


def _sign_key(m) -> list[dict]:
    """The page where Telegram is linked; without a web address the command says how."""
    base = mailer.base_url() or ""
    return [{"text": _say(m, "sign_b"), **({"url": f"{base}/#/account/telegram"} if base.startswith("https://") else {"callback_data": "/link"})}]


def _keys(m, x: dict, desk: bool) -> dict | None:
    """The buttons of a linked person. x: telegram_bots.mine."""
    rows = []
    if _page():
        rows.append([{"text": _say(m, "page_b"), "web_app": {"url": _page()}}])
    if x["link"]:
        rows.append([{"text": _say(m, "make_b"), "url": x["link"]}])
    elif x["bot"] and x["bot"] != "?":
        rows.append([{"text": _say(m, "bot_b", bot=x["bot"]), "url": f"https://t.me/{x['bot']}"}])
    if desk:
        rows.append(_ask_keys(m))
    return {"inline_keyboard": rows} if rows else None


def _help(conn, m, http, desk: bool) -> tuple[str, dict | None]:
    """What a linked person can do in this chat, as things are for them now."""
    from .telegram_bots import mine
    x = mine(conn, m.sender, http)
    bot = _say(m, "yours", bot=x["bot"]) if x["bot"] and x["bot"] != "?" else ""
    return _say(m, "linked", shop=", ".join(x["shops"])) + bot + _say(m, "h_end"), _keys(m, x, desk)


def _new_bot(conn, m, http) -> tuple[str, dict | None]:
    """/newbot -> (what to say, the button that starts it)."""
    from .telegram_bots import mine
    x = mine(conn, m.sender, http)
    if x["link"]:
        return _say(m, "make", shop=x["business"]), {"inline_keyboard": [[{"text": _say(m, "make_b"), "url": x["link"]}]]}
    keys = _sign_key(m) if x["why"] == "not_linked" else [{"text": _say(m, "bot_b", bot=x["bot"]), "url": f"https://t.me/{x['bot']}"}] if x["why"] == "has_bot" and x["bot"] != "?" else None
    return _say(m, x["why"], shop=x["business"], bot=x["bot"]), {"inline_keyboard": [keys]} if keys else None


def _my_bots(conn, m, http) -> tuple[str, dict | None]:
    """/mybots -> each business with its bots and how many it may have, and the page where each one is set."""
    from .telegram_bots import mine
    x = mine(conn, m.sender, http)
    told = "\n\n".join(_say(m, "bots", shop=a["shop"], n=len(a["bots"]), most=a["most"]) + (_say(m, "bots_own") if a["own"] else "") + "\n"
                       + ("\n".join(f"• @{b['username']}" for b in a["bots"]) or _say(m, "no_bot")) for a in x["accounts"])
    page = [[{"text": _say(m, "page_b"), "web_app": {"url": _page()}}]] if _page() else []
    rows = (page if told else []) + ([[{"text": _say(m, "make_b"), "url": x["link"]}]] if x["link"] else [] if x["linked"] or told else [_sign_key(m)])
    return (told or _say(m, "bots_none")) + (_say(m, "bots_end") if page and any(a["bots"] for a in x["accounts"]) else ""), {"inline_keyboard": rows} if rows else None


def _own_bot(conn, m, code: str, http) -> tuple[str, dict | None]:
    """The link of somebody's own server -> what to do, and the button that makes the bot."""
    from .telegram_bots import _create_url, _manager
    try:
        throttle(f"ownbot:{m.sender}", 20, 3600, "too many tries", HITS)
    except ApiError:
        return _say(m, "tries"), None
    got, manager = own_bots.opened(conn, code, m.sender), _manager(http)
    if not got or not manager:
        return _say(m, "unavailable" if got else "own_bad"), None
    return _say(m, "own_make", shop=got[0]), {"inline_keyboard": [[{"text": _say(m, "make_b"), "url": _create_url(manager, *got)}]]}


def _helper_link(conn, m, code, scope=None) -> tuple[str, bool]:
    chat = m.sender
    try:
        throttle(f"helperlink:{chat}", 5, 3600, "too many tries", HITS)  # wrong guesses only: a success below gives the slot back
    except ApiError:
        return _say(m, "tries"), False
    row = conn.execute("""select c.id, c.user_id, c.tenant_id, c.hours, u.name uname, t.name tname from telegram_link_codes c
                          join users u on u.id = c.user_id and u.active join tenants t on t.id = c.tenant_id
                          where c.code_hash = %s and c.used_at is null and c.expires_at > now()
                            and (%s::uuid is null or c.tenant_id = %s) for update of c""",
                       (hashlib.sha256(code.upper().encode()).hexdigest(), scope, scope)).fetchone()
    if not row:
        return _say(m, "bad_code"), False
    HITS[f"helperlink:{chat}"].pop()
    if conn.execute(f"select 1 from users where tenant_id=%(t)s and id <> %(u)s and active and {w.HANDLE_Q}", {"t": row["tenant_id"], "u": row["user_id"], "s": chat}).fetchone():
        return _say(m, "taken", shop=row["tname"]), False
    conn.execute("update users set channel_handle = %s, telegram_until = now() + make_interval(hours => %s) where id = %s", (f"tg:{chat}", row["hours"], row["user_id"]))
    conn.execute("update telegram_link_codes set used_at = now() where id = %s", (row["id"],))
    conn.execute("insert into audit_log(tenant_id,actor,entity,entity_id,event) values (%s,'system:helper','users',%s,'telegram linked')",
                 (row["tenant_id"], row["user_id"]))
    span = _say(m, str(row["hours"])) if row["hours"] in (1, 24, 168) else ""
    return _say(m, "done", shop=row["tname"], name=row["uname"], span=span), True


def unlink(conn, chat: str, scope=None) -> bool:
    """Every account this chat is linked to lets go of it; scope: only this business's."""
    gone = conn.execute(f"update users set channel_handle = null, telegram_until = null where active and {w.HANDLE_Q} and (%(scope)s::uuid is null or tenant_id = %(scope)s) returning id, tenant_id", {"s": chat, "scope": scope}).fetchall()
    _gone(conn, gone, "telegram unlinked")
    return bool(gone)


def _gone(conn, users, event: str) -> None:
    for u in users:
        conn.execute("insert into audit_log(tenant_id,actor,entity,entity_id,event) values (%s,'system:helper','users',%s,%s)", (u["tenant_id"], u["id"], event))


def lapse(svc=None) -> int:
    """Scheduler, every minute: links that were made for a while and are over. The lookups above stopped counting them at the second they ended."""
    with db.tx("owner", "system:helper", tenant=db.ALL_TENANTS) as conn:
        over = conn.execute("""update users u set channel_handle = null, telegram_until = null from (select id, channel_handle h from users where telegram_until <= now() for update) o
                               where u.id = o.id returning u.id, u.tenant_id, u.language, o.h""").fetchall()
        _gone(conn, over, "telegram link ended")
    if over and tgbots.helper():
        from .deps import Services
        svc = svc or Services()
        for u in over:
            if chat := telegram.chat_of(u["h"]):
                try:
                    svc.send("telegram", chat, T[_ms(u["language"])]["over"], tgbots.helper())
                except Exception as e:  # noqa: BLE001  the link is gone all the same
                    log.warning("the end of a Telegram link could not be told: %s", type(e).__name__)
    return len(over)


def safe_lapse() -> None:
    try:
        lapse()
    except Exception as e:  # noqa: BLE001  the scheduler goes on
        log.warning("ending Telegram links failed: %s", type(e).__name__)


def _helper(s, m, token, scope=None):
    """One helper-bot message -> [(message, ok)]. Nothing but the link commands and the guide runs for a chat that is not linked.
    scope: the business whose own bot this is; then only its own people can be linked or unlinked here."""
    from . import telegram_bots, tickets  # here, not at the top: telegram_bots imports webhooks
    m.to, m.external_id = token, f"h:{m.external_id}"
    chat, cmd = m.sender, (m.text or "") if not m.media_kind else ""
    reply, ok, markup, ask, no, fresh = None, True, None, None, None, False
    desk = scope is None and bool(tickets._team())  # the help desk is on this server, and this is the LARIS bot, not a shop's own
    with db.tx("staff", "system:helper", tenant=db.ALL_TENANTS) as conn:
        who = conn.execute(w.STAFF_Q, {"ch": "telegram", "d": "".join(c for c in chat if c.isdigit()), "s": chat, "scope": scope}).fetchall()
        if lk := w.LINK_CMD.match(cmd):
            reply, ok = _helper_link(conn, m, lk.group(1), scope)
            if ok and scope is None:
                x = telegram_bots.mine(conn, chat, s.http)
                markup = _keys(m, x, desk)
                reply += _say(m, "next", shop=x["business"]) if x["link"] else ""
        elif w.UNLINK_CMD.match(cmd):
            gone = unlink(conn, chat, scope)
            reply = _say(m, "gone" if gone else "none")
        elif scope is None and w.LINK_HOW.match(cmd):
            reply, markup = _say(m, "how"), {"inline_keyboard": [k]} if "url" in (k := _sign_key(m))[0] else None
        elif desk and TICKETS_CMD.match(cmd):
            mine = tickets.of_chat(conn, chat)
            reply = f"{telegram.bold(tickets.CHAT_HEAD)}\n\n{_say(m, 'tickets' if mine else 'no_tickets')}"
            markup = {"inline_keyboard": [[{"text": f"{ICON[x['status']]} {x['no']} ({_say(m, x['status'])}) {x['title']}"[:60], **({"web_app": {"url": f"{_page()}?ticket={x['no']}"}} if _page() else {"url": x["link"]})}] for x in mine] + [_ask_keys(m)[:1]]}
        elif desk and (f := FOLLOW_CMD.match(cmd)):
            x = tickets.follow(conn, chat, f.group(1))
            head = f"{tickets.CHAT_HEAD} ({x['no']})" if x else tickets.CHAT_HEAD
            reply = f"{telegram.bold(head)}\n\n" + (_say(m, "follow", title=x["title"]) if x else _say(m, "no_follow"))
            markup = {"inline_keyboard": [[_open_key(m, x["no"])]]} if x and _page() else None
        elif scope is None and (o := OWN_CMD.match(cmd)):
            reply, markup = _own_bot(conn, m, o.group(1), s.http)
        elif scope is None and MYBOTS_CMD.match(cmd):
            reply, markup = _my_bots(conn, m, s.http)
        elif scope is None and NEWBOT_CMD.match(cmd):
            reply, markup = _new_bot(conn, m, s.http)
        elif desk and (sup := SUPPORT_CMD.match(cmd)):
            ask = (sup.group(1) or "").strip()
            fresh = True
            if not ask:
                reply, markup = f"{telegram.bold(tickets.CHAT_HEAD)}\n\n{_say(m, 'ask')}", {"force_reply": True, "input_field_placeholder": _say(m, "ask_hint")}
        elif desk and cmd.strip() and not cmd.lstrip().startswith("/") and (m.reply_text or "").startswith(tickets.CHAT_HEAD):  # an answer to us, also from a linked person
            ask, no = cmd.strip(), tickets.number_in(m.reply_text)
            fresh = not no
        elif who and scope is None and (w.HELP_CMD.match(cmd) or cmd.strip() and not any(c.isdigit() for c in cmd)):  # "hi", a question: no price list has no number in it
            reply, markup = _help(conn, m, s.http, desk)
        elif len(who) > 1:  # the same chat is linked in two businesses: never guess
            log.warning("helper message from %s dropped: ambiguous_sender", w._h(chat))
            return [(m, False)]
        elif not who and desk:
            words = cmd.strip()
            if m.media_kind:
                reply, ok = _say(m, "words"), False
            elif not words or words.startswith("/") or words.isascii() and len(words) < 10 and not tickets.chatting(conn, chat):  # "hi": say what this bot is for
                reply, markup = _say(m, "hello"), {"inline_keyboard": [_ask_keys(m), _sign_key(m)]}
            else:
                ask = words
        elif not who:
            reply, ok = _say(m, "none"), False
        elif w.HELP_CMD.match(cmd):
            reply = w.HELPER_HELP
        else:
            m.tenant_id = who[0]["tenant_id"]
    if ask:
        reply = tickets.from_chat(s, chat, ask, _ms(m.lang), no, fresh)
        if not reply:
            return [(m, True)]
    if reply:
        try:
            if markup:
                telegram.send_message(chat, reply, client=s.http, token=token, reply_markup=markup)
            else:
                s.send("telegram", chat, reply, token)
        except Exception as e:
            log.warning("helper reply to %s failed: %s", w._h(chat), type(e).__name__)
        return [(m, ok)]
    return w._process(s, [m])


def pressed(s, q, token) -> None:
    """A press on one of this bot's own buttons: the same as sending its command."""
    who, cmd = (q.get("from") or {}, q.get("data")) if isinstance(q, dict) else ({}, None)
    chat = str(who.get("id") or "")
    if cmd not in PRESS or not chat.isdigit() or str(((q.get("message") or {}).get("chat") or {}).get("id")) != chat:  # only in a chat with one person
        return
    try:
        telegram.answer_button(q.get("id"), client=s.http, token=token)
    except Exception as e:  # noqa: BLE001  the answer below matters, the turning button does not
        log.warning("a press on a button was not confirmed: %s", type(e).__name__)
    _helper(s, InboundMessage("telegram", f"{chat}:press:{q.get('id')}", chat, text=cmd, lang=who.get("language_code")), token)


def _managed_bot(s, mb, token):
    """One-tap bot creation: the owner confirmed a bot made through the helper (the manager bot). The business is found ONLY through the
    creator's linked chat (a linked owner of exactly one business); anything else in the update is ignored. Failures: a plain sentence to the owner."""
    from . import telegram_bots  # here, not at the top: telegram_bots imports webhooks
    uid = str((mb.get("user") or {}).get("id") or "") if isinstance(mb, dict) else ""
    bot = (mb.get("bot") or {}).get("id") if isinstance(mb, dict) else None
    if not uid.isdigit() or not isinstance(bot, int):
        return
    keys = None
    try:
        with db.tx("staff", "system:helper", tenant=db.ALL_TENANTS) as conn:
            words = T[_ms((mb.get("user") or {}).get("language_code"))]
            theirs = own_bots.made(conn, uid, mb["bot"])
            if theirs is False:
                return  # a changed name or token of a bot on somebody's own server
            owners = [] if theirs else conn.execute(f"select id, tenant_id from users where active and role = 'owner' and {w.HANDLE_Q}", {"s": uid}).fetchall()
            if theirs:
                msg = words["own_done"].format(bot=mb["bot"].get("username"))
            elif len(owners) != 1:
                msg = w.NOT_OWNER
            else:
                tid = owners[0]["tenant_id"]
                gone = conn.execute("""select event from audit_log where tenant_id=%s and event in ('telegram bot connected', 'telegram bot disconnected')
                                       and coalesce(before, after)->>'bot_id' = %s order by id desc limit 1""", (tid, str(bot))).fetchone()
                if gone and gone["event"].endswith("disconnected"):
                    return  # Telegram also reports a changed token: a bot the owner took away stays away
                new = telegram.managed_bot_token(bot, client=s.http, token=token)
                had = conn.execute(f"select token_enc from {tgbots.EVERY} where tenant_id=%s and bot_id=%s", (tid, bot)).fetchone()
                if had and tgbots.decrypt(had["token_enc"]) == new:
                    return  # our own "New token" button: already in use
                me = telegram_bots.connect_bot(Ctx(conn, "owner", owners[0]["id"], owners[0]["tenant_id"], "", frozenset()), new, s.http, more=tgbots.most(conn, tid) > 1)
                msg, keys = words["bot_on"].format(bot=me.get("username")), {"inline_keyboard": [[{"text": words["bot_b"].format(bot=me.get("username")), "url": f"https://t.me/{me.get('username')}"}]]}
    except ApiError as e:
        msg = e.message
    except Exception as e:  # never the exception text: it can carry a URL with a token
        log.warning("managed bot from %s failed: %s", w._h(uid), type(e).__name__)
        msg = "🙏 Sorry, we could not connect your new bot. Please try again, or connect it from the LARIS dashboard (Settings, Telegram)."
    try:
        if keys:
            telegram.send_message(uid, msg, client=s.http, token=token, reply_markup=keys)
        else:
            s.send("telegram", uid, msg, token)
    except Exception as e:
        log.warning("helper reply to %s failed: %s", w._h(uid), type(e).__name__)
