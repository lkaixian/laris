"""The business's own Telegram bot and WhatsApp Business account on an own server (docs/ENTERPRISE.md, "Telegram and WhatsApp"). Run by `chats` of laris.cmd, laris.sh and
laris.ps1, never by hand. The secrets come in LARIS_VALUE (bot token or access token) and LARIS_VALUE2 (app secret), never in the arguments.
  chats.py                                      what is connected
  chats.py telegram | whatsapp --number ID      connect it (a second Telegram bot, up to 10, goes beside the first)
  chats.py telegram new                         let the LARIS bot make one: prints OPEN and a link for Telegram, then waits
  chats.py telegram off [--bot NAME] | whatsapp off          take it away"""
import argparse
import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src import db, tgbots  # noqa: E402
from src.api import telegram_bots, whatsapp_account  # noqa: E402
from src.api.deps import Ctx  # noqa: E402
from src.channels import telegram  # noqa: E402
from src.errors import ApiError  # noqa: E402
from src.own import businesses  # noqa: E402


def works(row: dict) -> dict:
    tg = {"connected": True, "username": row["username"], "works": None, "error": None}
    try:
        telegram.get_me(tgbots.decrypt(row["token_enc"]))
        tg["works"] = True
    except Exception as e:  # noqa: BLE001  no text of it: it can hold the address with the token
        tg.update(works=False, error="Telegram refused the token. Connect the bot again." if str(e).endswith(("401", "404"))
                  else "The saved token cannot be read. Connect the bot again." if "decrypted" in str(e) else "Telegram could not be reached.")
    return tg


def ctx_of(c, b: dict) -> Ctx:
    return Ctx(conn=c, role="owner", user_id=b["user_id"], tenant_id=b["tenant_id"], name=b["owner"])


def make(b: dict) -> None:
    """The LARIS bot makes it (src/own_bots.py): a person confirms in Telegram, and we ask until it is there."""
    with db.tx("owner", str(b["user_id"]), tenant=b["tenant_id"]) as c:
        x = telegram_bots.start_bot(ctx_of(c, b), None)
    print(f"OPEN {x['link']}", flush=True)
    print("Press Start in Telegram, then the button, and confirm the bot. Waiting for you, up to 30 minutes.", flush=True)
    end = time.monotonic() + 1800
    while time.monotonic() < end:
        time.sleep(3)
        print(".", end="", flush=True)  # shows that it goes on; and when the window that started this is gone, writing fails and this ends too
        try:
            with db.tx("owner", str(b["user_id"]), tenant=b["tenant_id"]) as c:
                if telegram_bots.finish_bot(ctx_of(c, b), x["code"], None):
                    return print()
        except ApiError as e:
            if e.status != 503:  # no answer this time: ask again
                raise
    raise ApiError(410, "link_over", "That link is no longer good. Start again.")


def look(c, b: dict) -> dict:
    bots = [works(x) for x in c.execute(f"select username, token_enc from {tgbots.EVERY} where tenant_id=%s order by main desc, created_at", (b["tenant_id"],)).fetchall()]
    tg = {**(bots[0] if bots else {"connected": False, "username": None, "works": None, "error": None}), "bots": bots, "most": tgbots.MOST}
    wa = whatsapp_account.view(ctx_of(c, b))
    return {"name": b["name"], "telegram": tg, "whatsapp": {**wa, "heard_at": str(wa["heard_at"])[:16] if wa.get("heard_at") else None}}


def show(x: dict) -> None:
    t, w = x["telegram"], x["whatsapp"]
    print(f"{x['name']}\n  Telegram:  " + ("\n             ".join(f"@{b['username']}, " + ("works" if b["works"] else b["error"]) for b in t["bots"]) or "not connected"))
    print("  WhatsApp:  " + (f"{w['number']}" + (f" ({w['name']})" if w["name"] else "") if w["connected"] else "not connected"))
    if w["connected"] and not w["readable"]:
        print("             The saved token cannot be read. Connect the account again.")
    elif w["connected"] and not w["can_receive"]:
        print("             It can send, but not receive: Meta delivers messages to a public web address only. Give this LARIS one first (laris domain, or laris anywhere).")
    elif w["connected"]:
        print(f"             Last heard from Meta: {w['heard_at'] or 'never. Enter these two at Meta: your app, WhatsApp, Configuration, and subscribe to messages'}")
        print(f"             Callback URL:  {w['callback']}\n             Verify token:  {w['verify_token']}")


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(prog="chats", description="Your own Telegram bot and WhatsApp Business account.")
    p.add_argument("what", nargs="?", choices=["telegram", "whatsapp"])
    p.add_argument("off", nargs="?", choices=["off", "new"])
    p.add_argument("--bot", default="", help="which Telegram bot, when there are several")
    p.add_argument("--number", default="", help="the phone number ID of WhatsApp, from your app at Meta")
    p.add_argument("--business", default="", help="which business, when this LARIS has several")
    p.add_argument("--json", action="store_true")
    a = p.parse_args(argv)
    all_ = businesses()
    who = [b for b in all_ if b["name"].casefold() == a.business.casefold()] if a.business else all_
    if not who or a.what and len(who) > 1:
        print("ERROR: " + ("say which business with --business NAME: " + ", ".join(b["name"] for b in all_) if all_ else "there is no business in this LARIS yet.") )
        return 1
    if a.off == "new":
        if a.what != "telegram":
            print("ERROR: only a Telegram bot can be made this way.")
            return 1
        try:
            make(who[0])
        except ApiError as e:
            print(f"ERROR: {e.message}")
            return 1
    elif a.what:
        b, one = who[0], os.environ.get("LARIS_VALUE", "")
        try:
            with db.tx("owner", str(b["user_id"]), tenant=b["tenant_id"]) as c:
                ctx = ctx_of(c, b)
                if a.what == "telegram":
                    if a.off:
                        mine = c.execute(f"select bot_id, username, main from {tgbots.EVERY} where tenant_id=%s", (b["tenant_id"],)).fetchall()
                        it = [x for x in mine if x["username"].casefold() == a.bot.strip().lstrip("@").casefold()] if a.bot else mine
                        if len(it) != 1 and mine:
                            print("ERROR: say which bot with --bot NAME: " + ", ".join(f"@{x['username']}" for x in mine))
                            return 1
                        for x in it:
                            telegram_bots.drop_bot(ctx, None, None if x["main"] else x["bot_id"])
                    else:
                        telegram_bots.connect_bot(ctx, one, None, more=True)
                elif a.off:
                    whatsapp_account.disconnect(ctx)
                else:
                    whatsapp_account.connect(ctx, whatsapp_account.Account(phone_number_id=a.number, token=one, app_secret=os.environ.get("LARIS_VALUE2", "")), None)
        except ApiError as e:
            print(f"ERROR: {e.message}")
            return 1
    out = []
    with db.tx("owner", "system:chats", tenant=db.ALL_TENANTS) as c:
        out = [look(c, b) for b in who]
    if a.json:
        print(json.dumps({"businesses": out}))
    else:
        for x in out:
            show(x)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
