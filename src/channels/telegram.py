import json
import os
import re
from datetime import datetime, timezone

import httpx

from .base import MAX_MEDIA, InboundMessage, read_capped


def _ok(r, what):
    """raise_for_status without the URL: it embeds the bot token and ends up in logs."""
    if r.status_code >= 400:
        raise RuntimeError(f"telegram {what} failed: HTTP {r.status_code}")


TG_CONTACT = re.compile(r"^\s*(?:tg|telegram):(-?\d+)\s*$", re.I)  # a party contact that means "send on Telegram"
NOT_STARTED = "supplier must open the bot and press Start first"


def chat_of(contact) -> str | None:
    m = TG_CONTACT.match(contact or "")
    return m.group(1) if m else None


def _api(method, token=None):
    return f"https://api.telegram.org/bot{token or os.environ['TELEGRAM_BOT_TOKEN']}/{method}"


# What a person can send. Anything else in a "message" is a notice of Telegram itself ("bot created", "write access allowed", "pinned"), which nobody
# wrote and nobody expects an answer to. A list of what counts, because Telegram keeps adding notices.
WRITTEN = {"text", "caption", "voice", "audio", "photo", "document", "video", "video_note", "animation", "sticker", "location", "venue", "contact", "poll",
           "dice", "game", "story", "paid_media", "checklist"}


def parse_update(update: dict) -> InboundMessage | None:
    m = update.get("message")
    if not m or not WRITTEN & m.keys():
        return None
    msg = InboundMessage(
        "telegram", f"{m['chat']['id']}:{m['message_id']}", str(m["chat"]["id"]),
        text=m.get("text") or m.get("caption"),
        at=datetime.fromtimestamp(m["date"], timezone.utc),
    )
    msg.username, msg.lang = (m.get("from") or {}).get("username"), (m.get("from") or {}).get("language_code")
    if (rt := m.get("reply_to_message")) and "message_id" in rt:
        msg.reply_text = rt.get("text")
        msg.reply_to = f"{m['chat']['id']}:{rt['message_id']}"  # same shape send_message/send_photo return
    if "voice" in m or "audio" in m:
        msg.media_kind, msg.media_ref = "audio", (m.get("voice") or m["audio"])["file_id"]
    elif "photo" in m:
        msg.media_kind, msg.media_ref = "image", m["photo"][-1]["file_id"]  # largest last
    elif "document" in m:
        msg.media_kind, msg.media_ref = "document", m["document"]["file_id"]
        msg.media_name = m["document"].get("file_name")
    return msg


def bold(words: str) -> str:
    return f"\x02{words}\x03"


def _rich(text: str) -> dict:
    """What bold() marked goes out bold: as places in the text and not as HTML, so that a name or a message with < or * in it stays as it was written."""
    out, places, at = "", [], None
    for part in re.split("([\x02\x03])", text):
        here = len(out.encode("utf-16-le")) // 2  # Telegram counts so
        if part == "\x02":
            at = here
        elif part == "\x03":
            if at is not None and here > at:
                places.append({"type": "bold", "offset": at, "length": here - at})
            at = None
        else:
            out += part
    return {"text": out, **({"entities": places} if places else {})}


def send_message(chat_id, text, *, client=None, token=None, reply_markup=None) -> str:
    r = (client or httpx.Client(timeout=20)).post(
        _api("sendMessage", token), json={"chat_id": chat_id, **_rich(text), **({"reply_markup": reply_markup} if reply_markup else {})}
    )
    _ok(r, "sendMessage")
    res = r.json()["result"]
    return f"{res['chat']['id']}:{res['message_id']}"


def react(chat_id, message_id, emoji, *, client=None, token=None) -> None:
    """One bot reaction per message; setting another replaces it. Raises like send_message; the caller decides if it matters."""
    r = (client or httpx.Client(timeout=10)).post(
        _api("setMessageReaction", token),
        json={"chat_id": chat_id, "message_id": int(message_id), "reaction": [{"type": "emoji", "emoji": emoji}]})
    _ok(r, "setMessageReaction")


def answer_button(query_id, *, client=None, token=None) -> None:
    """A press on a button is received; without this the button goes on turning."""
    _ok((client or httpx.Client(timeout=10)).post(_api("answerCallbackQuery", token), json={"callback_query_id": query_id}), "answerCallbackQuery")


def chat_action(chat_id, action="typing", *, client=None, token=None) -> None:
    """Shows for 5 seconds or until the bot sends a message."""
    r = (client or httpx.Client(timeout=10)).post(_api("sendChatAction", token), json={"chat_id": chat_id, "action": action})
    _ok(r, "sendChatAction")


def send_photo(chat_id, image_bytes, mime, caption, *, client=None, token=None) -> str:
    r = (client or httpx.Client(timeout=30)).post(
        _api("sendPhoto", token), data={"chat_id": str(chat_id), "caption": caption[:1024]},
        files={"photo": ("photo." + ("png" if mime == "image/png" else "jpg"), image_bytes, mime)})
    if r.status_code == 403 or (r.status_code == 400 and "chat not found" in r.text.lower()):
        raise RuntimeError(NOT_STARTED)  # never pressed Start (or blocked the bot); no URL, it carries the token
    _ok(r, "sendPhoto")
    res = r.json()["result"]
    return f"{res['chat']['id']}:{res['message_id']}"


def send_document(chat_id, data: bytes, mime: str, filename: str, caption: str, *, client=None, token=None) -> str:
    r = (client or httpx.Client(timeout=30)).post(
        _api("sendDocument", token), data={"chat_id": str(chat_id), "caption": caption[:1024]}, files={"document": (filename, data, mime)})
    if r.status_code == 403 or (r.status_code == 400 and "chat not found" in r.text.lower()):
        raise RuntimeError("the customer must open the bot and press Start first")  # no URL: it carries the token
    _ok(r, "sendDocument")
    res = r.json()["result"]
    return f"{res['chat']['id']}:{res['message_id']}"


def get_file(file_id, *, client=None, token=None) -> bytes:
    token = token or os.environ["TELEGRAM_BOT_TOKEN"]
    c = client or httpx.Client(timeout=30)
    r = c.get(_api("getFile", token), params={"file_id": file_id})
    _ok(r, "getFile")
    path = r.json()["result"]["file_path"]
    with c.stream("GET", f"https://api.telegram.org/file/bot{token}/{path}") as r:
        _ok(r, "file download")
        return read_capped(r, MAX_MEDIA)


def get_updates(offset=None, timeout=25, *, client=None, token=None, updates=("message",)) -> list[dict]:
    """Long-poll helper; caller passes offset=last update_id+1."""
    params = {"timeout": timeout, "allowed_updates": json.dumps(list(updates)), **({"offset": offset} if offset is not None else {})}
    r = (client or httpx.Client(timeout=timeout + 10)).get(_api("getUpdates", token), params=params, timeout=timeout + 10)
    _ok(r, "getUpdates")
    return r.json()["result"]


def set_webhook(url, secret, *, client=None, token=None, updates=("message",), drop=True) -> dict:
    r = (client or httpx.Client(timeout=20)).post(
        _api("setWebhook", token),
        json={"url": url, "secret_token": secret, "allowed_updates": list(updates), "drop_pending_updates": drop})
    _ok(r, "setWebhook")
    return r.json()


COMMANDS = [{"command": "start", "description": "👋 How to use this bot"}, {"command": "help", "description": "💡 What you can send"},
            {"command": "person", "description": "🙋 Talk to a person"},
            {"command": "ready", "description": "📋 JS-SEZ readiness check (English)"},
            {"command": "siap", "description": "📋 Semakan kesediaan JS-SEZ (Bahasa Melayu)"},
            {"command": "catalog", "description": "📸 Staff: caption a product photo with this"}]
MENUS = {"": COMMANDS, "ms": [{"command": "start", "description": "👋 Cara menggunakan bot ini"}, {"command": "help", "description": "💡 Apa yang boleh dihantar"},
                              {"command": "person", "description": "🙋 Bercakap dengan orang"}, *COMMANDS[3:5], {"command": "catalog", "description": "📸 Staf: jadikan ini kapsyen gambar produk"}]}  # by the language of the reader's Telegram
HELPER_UPDATES = ("message", "managed_bot", "callback_query")  # managed_bot: one-tap creation of a shop's bot; callback_query: a press on a button


def _menu(**names) -> list[dict]:
    return [{"command": c, "description": d} for c, d in names.items()]


HELPER_COMMANDS = {"": _menu(newbot="🤖 Create a Telegram bot for my shop", mybots="📋 My bots", support="💬 Ask the LARIS team", tickets="🎫 My questions and their answers",
                             link="🔗 Link my LARIS account", help="💡 What this bot can do", unlink="🔓 Disconnect my LARIS account"),
                   "ms": _menu(newbot="🤖 Cipta bot Telegram untuk kedai saya", mybots="📋 Bot saya", support="💬 Tanya pasukan LARIS", tickets="🎫 Soalan saya dan jawapannya",
                               link="🔗 Pautkan akaun LARIS saya", help="💡 Apa yang bot ini boleh buat", unlink="🔓 Putuskan akaun LARIS saya")}
# What Telegram shows in the empty chat before Start (512 characters at most), and on the bot's profile (120)
ABOUT = {"": ("👋 Welcome to LARIS!\n\n💬 Ask our team anything\n🤖 Create a Telegram bot for your shop\n📸 Add products by photo\n📄 Forward supplier price lists\n\nPress Start to begin.",
              "Help, and a Telegram bot for your shop. By LARIS, quotes and orders for small businesses. larisniaga.com"),
         "ms": ("👋 Selamat datang ke LARIS!\n\n💬 Tanya pasukan kami apa sahaja\n🤖 Cipta bot Telegram untuk kedai anda\n📸 Tambah produk melalui gambar\n📄 Majukan senarai harga pembekal\n\nTekan Start untuk bermula.",
                "Bantuan, dan bot Telegram untuk kedai anda. Oleh LARIS, sebut harga dan pesanan untuk perniagaan kecil. larisniaga.com")}


def about(*, client=None, token=None) -> None:
    """Fills in ABOUT where BotFather has nothing yet: what somebody wrote there by hand stays."""
    c = client or httpx.Client(timeout=20)
    for lang in sorted(ABOUT, reverse=True):  # the default last: Telegram shows it for every language without words of its own
        for name, key, words in zip(("MyDescription", "MyShortDescription"), ("description", "short_description"), ABOUT[lang]):
            r = c.post(_api("get" + name, token), json={"language_code": lang})
            _ok(r, "get" + name)
            if not (r.json()["result"] or {}).get(key):
                _ok(c.post(_api("set" + name, token), json={key: words, "language_code": lang}), "set" + name)


PROFILE = {"name": ("MyName", "name"), "about": ("MyShortDescription", "short_description"), "description": ("MyDescription", "description")}


def profile(token, *, client=None) -> dict:
    """What people see of a bot in Telegram: its name, the line on its profile, and the text in the empty chat."""
    c, out = client or httpx.Client(timeout=20), {}
    for k, (method, field) in PROFILE.items():
        r = c.post(_api("get" + method, token), json={})
        _ok(r, "get" + method)
        out[k] = (r.json()["result"] or {}).get(field) or ""
    return out


def set_profile(token, *, client=None, **new) -> None:
    for k, v in new.items():
        method, field = PROFILE[k]
        _ok((client or httpx.Client(timeout=20)).post(_api("set" + method, token), json={field: v}), "set" + method)


def menu_button(url, *, client=None, token=None) -> None:
    """The button next to the message box opens this page inside Telegram (a Mini App)."""
    r = (client or httpx.Client(timeout=20)).post(_api("setChatMenuButton", token), json={"menu_button": {"type": "web_app", "text": "LARIS", "web_app": {"url": url}}})
    _ok(r, "setChatMenuButton")


def set_commands(menus=MENUS, *, client=None, token=None) -> None:
    """The blue Menu button next to the message box."""
    for lang, commands in menus.items():
        _ok((client or httpx.Client(timeout=20)).post(_api("setMyCommands", token), json={"commands": commands, "language_code": lang}), "setMyCommands")


def webhook_info(*, client=None, token=None) -> dict:
    r = (client or httpx.Client(timeout=20)).get(_api("getWebhookInfo", token))
    _ok(r, "getWebhookInfo")
    return r.json()["result"]


def get_me(token, *, client=None) -> dict:
    """The bot behind a token: {id, username, first_name, ...}. Raises on a refused token (HTTP 401) like the others."""
    r = (client or httpx.Client(timeout=20)).get(_api("getMe", token))
    _ok(r, "getMe")
    return r.json()["result"]


def managed_bot_token(bot_id, *, client=None, token=None) -> str:
    """The token of a bot created through this (manager) bot, by the managed bot's user id. Raises like the others; never log the result."""
    r = (client or httpx.Client(timeout=20)).post(_api("getManagedBotToken", token), json={"user_id": bot_id})
    _ok(r, "getManagedBotToken")
    return r.json()["result"]


def replace_managed_bot_token(bot_id, *, client=None, token=None) -> str:
    """Revokes the token of a bot created through this (manager) bot -> its new token. Never log the result."""
    r = (client or httpx.Client(timeout=20)).post(_api("replaceManagedBotToken", token), json={"user_id": bot_id})
    _ok(r, "replaceManagedBotToken")
    return r.json()["result"]


def delete_webhook(token, *, client=None, drop=True) -> None:
    r = (client or httpx.Client(timeout=20)).post(_api("deleteWebhook", token), json={"drop_pending_updates": drop})
    _ok(r, "deleteWebhook")
