"""The LARIS bot's message handling: link/unlink, one-tap bot creation, questions to the LARIS team. Routes stay in webhooks.py, which imports this lazily."""
import hashlib
import logging
import re

from .. import db, mailer, tgbots, tgpoll
from ..channels import telegram
from ..errors import ApiError
from . import webhooks as w
from .deps import HITS, Ctx, throttle

log = logging.getLogger("laris")
SUPPORT_CMD = re.compile(r"\s*/(?:start(?:@\w+)?\s+support|support(?:@\w+)?)(?:\s+(.+))?\s*$", re.I | re.S)
TICKETS_CMD = re.compile(r"\s*/tickets?(@\w+)?\s*$", re.I)
NEWBOT_CMD = re.compile(r"\s*/(?:start(?:@\w+)?\s+newbot|newbot(?:@\w+)?)\s*$", re.I)
T = {  # the words of the LARIS bot; {home} = this server's address, {bot}, {shop}
    "en": {"hello": "Hello, this is LARIS.\n\nNeed help? Write your question here. A person from our team answers in this chat.\n\n"
                    "Want a Telegram bot for your shop? Link your LARIS account first: sign in at {home}, open Settings, Channels, and press \"Link my Telegram\".",
           "ask": "What would you like to ask? Write it as a reply to this message.", "words": "Write your question in words first. You then get a link where you can add pictures.",
           "linked": "You are linked to LARIS ({shop}).\n\nHere you can:\n- send a product photo with the caption /catalog to add products\n- forward a supplier price list or PDF to record its prices",
           "yours": "\n\nThe bot of your shop is @{bot}. Customers write there; this chat is for you and your team.",
           "h_new": "\n\n/newbot creates the Telegram bot of your shop.", "h_desk": "\n\n/support asks the LARIS team, /tickets shows your questions.", "h_end": "\n/unlink ends the link.", "page_b": "Open my page",
           "how": "Sign in to LARIS and press \"Link my Telegram\" on your Account page. There you also choose for how long: until you unlink it, 7 days, 1 day or 1 hour. Send /unlink here at any time to end it.",
           "sign_b": "Sign in and link", "open": "with us", "waiting": "answered", "closed": "closed",
           "tickets": "Your questions. Press one to read it, add a picture or delete it. To write more about one, reply to our message about it here.",
           "no_tickets": "You have not asked us anything from this chat yet. Send /support to start.", "next": "\n\nNext: create a Telegram bot for {shop}. Press the button, or send /newbot.",
           "make": "Create the bot of {shop}: press the button and confirm in Telegram. LARIS connects it by itself, and we write here when it works.", "make_b": "Create my shop's bot", "open_b": "Open LARIS",
           "has_bot": "{shop} already has a bot: @{bot}. To use another one, disconnect it first in LARIS under Settings, Channels.",
           "not_linked": "Link your LARIS account first, so that the bot belongs to your shop: sign in at {home}, open Settings, Channels, and press \"Link my Telegram\".",
           "not_owner": "Only the owner of the business can create its bot.", "several": "You own more than one business on LARIS, so we cannot tell which one the bot is for. Create it in BotFather and paste its token under Settings, Channels.",
           "unavailable": "Bots cannot be created here right now. Try again later, or create one in BotFather and paste its token under Settings, Channels."},
    "ms": {"hello": "Salam, ini LARIS.\n\nPerlukan bantuan? Tulis soalan anda di sini. Ahli pasukan kami akan menjawab dalam sembang ini.\n\n"
                    "Mahu bot Telegram untuk kedai anda? Pautkan akaun LARIS anda dahulu: log masuk di {home}, buka Tetapan, Saluran, dan tekan \"Pautkan Telegram saya\".",
           "ask": "Apa yang anda ingin tanya? Tulis sebagai balasan kepada mesej ini.", "words": "Tulis soalan anda dahulu. Kemudian anda akan mendapat pautan untuk menambah gambar.",
           "linked": "Anda dipautkan kepada LARIS ({shop}).\n\nDi sini anda boleh:\n- menghantar gambar produk dengan kapsyen /catalog untuk menambah produk\n- memajukan senarai harga atau PDF pembekal untuk merekod harganya",
           "yours": "\n\nBot kedai anda ialah @{bot}. Pelanggan menulis di sana; sembang ini untuk anda dan pasukan anda.",
           "h_new": "\n\n/newbot mencipta bot Telegram kedai anda.", "h_desk": "\n\n/support bertanya kepada pasukan LARIS, /tickets memaparkan soalan anda.", "h_end": "\n/unlink menamatkan pautan.", "page_b": "Buka halaman saya",
           "how": "Log masuk ke LARIS dan tekan \"Pautkan Telegram saya\" di halaman Akaun anda. Di sana anda juga memilih tempohnya: sehingga anda menyahpautnya, 7 hari, 1 hari atau 1 jam. Hantar /unlink di sini pada bila-bila masa untuk menamatkannya.",
           "sign_b": "Log masuk dan pautkan", "open": "dengan kami", "waiting": "dijawab", "closed": "ditutup",
           "tickets": "Soalan anda. Tekan satu untuk membacanya, menambah gambar atau memadamnya. Untuk menulis lagi tentangnya, balas mesej kami mengenainya di sini.",
           "no_tickets": "Anda belum bertanya apa-apa daripada sembang ini. Hantar /support untuk bermula.", "next": "\n\nSeterusnya: cipta bot Telegram untuk {shop}. Tekan butang, atau hantar /newbot.",
           "make": "Cipta bot {shop}: tekan butang dan sahkan dalam Telegram. LARIS menyambungkannya sendiri, dan kami akan menulis di sini apabila ia berfungsi.", "make_b": "Cipta bot kedai saya", "open_b": "Buka LARIS",
           "has_bot": "{shop} sudah mempunyai bot: @{bot}. Untuk menggunakan bot lain, putuskan sambungannya dahulu dalam LARIS di Tetapan, Saluran.",
           "not_linked": "Pautkan akaun LARIS anda dahulu, supaya bot itu milik kedai anda: log masuk di {home}, buka Tetapan, Saluran, dan tekan \"Pautkan Telegram saya\".",
           "not_owner": "Hanya pemilik perniagaan boleh mencipta botnya.", "several": "Anda memiliki lebih daripada satu perniagaan di LARIS, jadi kami tidak tahu bot itu untuk yang mana. Cipta dalam BotFather dan tampal tokennya di Tetapan, Saluran.",
           "unavailable": "Bot tidak dapat dicipta di sini sekarang. Cuba lagi nanti, atau cipta dalam BotFather dan tampal tokennya di Tetapan, Saluran."},
}


def _say(m, key: str, **kw) -> str:
    return T["ms" if (m.lang or "").startswith("ms") else "en"][key].format(home=mailer.base_url() or "LARIS", **kw)


def _page_button(m, words: str = "make_b") -> dict | None:
    """Opens /telegram.html inside Telegram; Telegram takes only https addresses."""
    base = mailer.base_url() or ""
    return {"inline_keyboard": [[{"text": _say(m, words), "web_app": {"url": f"{base}/telegram.html"}}]]} if base.startswith("https://") and not tgpoll.on() else None


def _help(conn, m, http, desk: bool) -> tuple[str, dict | None]:
    """What a linked person can do in this chat, as things are for them now."""
    from .telegram_bots import mine
    x = mine(conn, m.sender, http)
    bot = _say(m, "yours", bot=x["bot"]) if x["bot"] and x["bot"] != "?" else _say(m, "h_new") if x["link"] else ""
    return _say(m, "linked", shop=", ".join(x["shops"])) + bot + (_say(m, "h_desk") if desk else "\n") + _say(m, "h_end"), _page_button(m, "page_b")


def _new_bot(conn, m, http) -> tuple[str, dict | None]:
    """/newbot -> (what to say, the button that starts it)."""
    from .telegram_bots import mine
    x = mine(conn, m.sender, http)
    if x["link"]:
        return _say(m, "make", shop=x["business"]), {"inline_keyboard": [[{"text": _say(m, "make_b"), "url": x["link"]}]]}
    return _say(m, x["why"], shop=x["business"], bot=x["bot"]), None


def _helper_link(conn, chat, code, scope=None) -> tuple[str, bool]:
    try:
        throttle(f"helperlink:{chat}", 5, 3600, "too many tries", HITS)  # wrong guesses only: a success below gives the slot back
    except ApiError:
        return "Too many tries. Please wait an hour, or ask for a new link in the LARIS dashboard.", False
    row = conn.execute("""select c.id, c.user_id, c.tenant_id, c.hours, u.name uname, t.name tname from telegram_link_codes c
                          join users u on u.id = c.user_id and u.active join tenants t on t.id = c.tenant_id
                          where c.code_hash = %s and c.used_at is null and c.expires_at > now()
                            and (%s::uuid is null or c.tenant_id = %s) for update of c""",
                       (hashlib.sha256(code.upper().encode()).hexdigest(), scope, scope)).fetchone()
    if not row:
        return w.BAD_CODE, False
    HITS[f"helperlink:{chat}"].pop()
    if conn.execute(f"select 1 from users where tenant_id=%(t)s and id <> %(u)s and active and {w.HANDLE_Q}", {"t": row["tenant_id"], "u": row["user_id"], "s": chat}).fetchone():
        return f"This Telegram account is already linked to someone else at {row['tname']}. Send /unlink from it first.", False
    conn.execute("update users set channel_handle = %s, telegram_until = now() + make_interval(hours => %s) where id = %s", (f"tg:{chat}", row["hours"], row["user_id"]))
    conn.execute("update telegram_link_codes set used_at = now() where id = %s", (row["id"],))
    conn.execute("insert into audit_log(tenant_id,actor,entity,entity_id,event) values (%s,'system:helper','users',%s,'telegram linked')",
                 (row["tenant_id"], row["user_id"]))
    span = {1: " for 1 hour", 24: " for 1 day", 168: " for 7 days"}.get(row["hours"], "")
    return (f"Linked to {row['tname']} as {row['uname']}{span}. Staff: send a product photo with the caption /catalog, or forward a supplier "
            "price list. Send /unlink to disconnect."), True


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
                               where u.id = o.id returning u.id, u.tenant_id, o.h""").fetchall()
        _gone(conn, over, "telegram link ended")
    if over and tgbots.helper():
        from .deps import Services
        svc = svc or Services()
        for u in over:
            if chat := telegram.chat_of(u["h"]):
                try:
                    svc.send("telegram", chat, "Your Telegram is no longer linked to LARIS: the time you chose is over. Send /link to link it again.", tgbots.helper())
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
            reply, ok = _helper_link(conn, chat, lk.group(1), scope)
            if ok and scope is None and (x := telegram_bots.mine(conn, chat, s.http))["link"]:
                markup = _page_button(m) or {"inline_keyboard": [[{"text": _say(m, "make_b"), "url": x["link"]}]]}
                reply += _say(m, "next", shop=x["business"])
        elif w.UNLINK_CMD.match(cmd):
            gone = unlink(conn, chat, scope)
            reply = "Disconnected. You can link again from the LARIS dashboard." if gone else w.NOT_LINKED
        elif scope is None and w.LINK_HOW.match(cmd):
            base = mailer.base_url()
            reply = _say(m, "how")
            markup = {"inline_keyboard": [[{"text": _say(m, "sign_b"), "url": f"{base}/#/account/telegram"}]]} if (base or "").startswith("https://") else None
        elif desk and TICKETS_CMD.match(cmd):
            mine = tickets.of_chat(conn, chat)
            reply = f"{tickets.CHAT_HEAD}\n{_say(m, 'tickets' if mine else 'no_tickets')}"
            markup = {"inline_keyboard": [[{"text": f"{x['no']} ({_say(m, x['status'])}) {x['title']}"[:60], "url": x["link"]}] for x in mine]} if mine else None
        elif scope is None and NEWBOT_CMD.match(cmd):
            reply, markup = _new_bot(conn, m, s.http)
        elif desk and (sup := SUPPORT_CMD.match(cmd)):
            ask = (sup.group(1) or "").strip()
            fresh = True
            if not ask:
                reply, markup = f"{tickets.CHAT_HEAD}\n{_say(m, 'ask')}", {"force_reply": True}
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
                reply = _say(m, "hello")
            else:
                ask = words
        elif not who:
            reply, ok = w.NOT_LINKED, False
        elif w.HELP_CMD.match(cmd):
            reply = w.HELPER_HELP
        else:
            m.tenant_id = who[0]["tenant_id"]
    if ask:
        reply = tickets.from_chat(s, chat, ask, "ms" if (m.lang or "").startswith("ms") else "en", no, fresh)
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


def _managed_bot(s, mb, token):
    """One-tap bot creation: the owner confirmed a bot made through the helper (the manager bot). The business is found ONLY through the
    creator's linked chat (a linked owner of exactly one business); anything else in the update is ignored. Failures: a plain sentence to the owner."""
    from . import telegram_bots  # here, not at the top: telegram_bots imports webhooks
    uid = str((mb.get("user") or {}).get("id") or "") if isinstance(mb, dict) else ""
    bot = (mb.get("bot") or {}).get("id") if isinstance(mb, dict) else None
    if not uid.isdigit() or not isinstance(bot, int):
        return
    try:
        with db.tx("staff", "system:helper", tenant=db.ALL_TENANTS) as conn:
            owners = conn.execute(f"select id, tenant_id from users where active and role = 'owner' and {w.HANDLE_Q}", {"s": uid}).fetchall()
            if len(owners) != 1:
                msg = w.NOT_OWNER
            else:
                tid = owners[0]["tenant_id"]
                gone = conn.execute("""select event from audit_log where tenant_id=%s and event in ('telegram bot connected', 'telegram bot disconnected')
                                       and coalesce(before, after)->>'bot_id' = %s order by id desc limit 1""", (tid, str(bot))).fetchone()
                if gone and gone["event"].endswith("disconnected"):
                    return  # Telegram also reports a changed token: a bot the owner took away stays away
                new = telegram.managed_bot_token(bot, client=s.http, token=token)
                if tgbots.token_for(conn, tid) == new:
                    return  # our own "New token" button: already in use
                me = telegram_bots.connect_bot(Ctx(conn, "owner", owners[0]["id"], owners[0]["tenant_id"], "", frozenset()), new, s.http)
                msg = f"Your bot @{me.get('username')} is connected. Customers can message it now."
    except ApiError as e:
        msg = e.message
    except Exception as e:  # never the exception text: it can carry a URL with a token
        log.warning("managed bot from %s failed: %s", w._h(uid), type(e).__name__)
        msg = "Sorry, we could not connect your new bot. Please try again, or connect it from the LARIS dashboard (Settings, Telegram)."
    try:
        s.send("telegram", uid, msg, token)
    except Exception as e:
        log.warning("helper reply to %s failed: %s", w._h(uid), type(e).__name__)
