"""The business's own Telegram bot and WhatsApp Business account on an own server (docs/ENTERPRISE.md, "Telegram and WhatsApp"). Run by `chats` of laris.cmd, laris.sh and
laris.ps1, never by hand. The secrets come in LARIS_VALUE (bot token or access token) and LARIS_VALUE2 (app secret), never in the arguments.
  chats.py                                      what is connected
  chats.py telegram | whatsapp --number ID      connect it
  chats.py telegram off | whatsapp off          take it away"""
import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src import db, tgbots  # noqa: E402
from src.api import telegram_bots, whatsapp_account  # noqa: E402
from src.api.deps import Ctx  # noqa: E402
from src.channels import telegram  # noqa: E402
from src.errors import ApiError  # noqa: E402


def businesses() -> list[dict]:
    with db.tx("owner", "system:chats", tenant=db.ALL_TENANTS) as c:  # its first owner acts for it, as in licence.py
        return c.execute("""select distinct on (t.id) t.id as tenant_id, coalesce(t.display_name, t.name) as name, u.id as user_id, u.name as owner
                            from tenants t join users u on u.tenant_id = t.id and u.role = 'owner' and u.active order by t.id, u.created_at""").fetchall()


def look(c, b: dict) -> dict:
    row = c.execute("select username, token_enc from tenant_telegram_bots where tenant_id=%s", (b["tenant_id"],)).fetchone()
    tg = {"connected": bool(row), "username": row and row["username"], "works": None, "error": None}
    if row:
        try:
            telegram.get_me(tgbots.decrypt(row["token_enc"]))
            tg["works"] = True
        except Exception as e:  # noqa: BLE001  no text of it: it can hold the address with the token
            tg.update(works=False, error="Telegram refused the token. Connect the bot again." if str(e).endswith(("401", "404"))
                      else "The saved token cannot be read. Connect the bot again." if "decrypted" in str(e) else "Telegram could not be reached.")
    wa = whatsapp_account.view(Ctx(conn=c, role="owner", user_id=b["user_id"], tenant_id=b["tenant_id"], name=b["owner"]))
    return {"name": b["name"], "telegram": tg, "whatsapp": {**wa, "heard_at": str(wa["heard_at"])[:16] if wa.get("heard_at") else None}}


def show(x: dict) -> None:
    t, w = x["telegram"], x["whatsapp"]
    print(f"{x['name']}\n  Telegram:  " + (f"@{t['username']}, " + ("works" if t["works"] else t["error"]) if t["connected"] else "not connected"))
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
    p.add_argument("off", nargs="?", choices=["off"])
    p.add_argument("--number", default="", help="the phone number ID of WhatsApp, from your app at Meta")
    p.add_argument("--business", default="", help="which business, when this LARIS has several")
    p.add_argument("--json", action="store_true")
    a = p.parse_args(argv)
    all_ = businesses()
    who = [b for b in all_ if b["name"].casefold() == a.business.casefold()] if a.business else all_
    if not who or a.what and len(who) > 1:
        print("ERROR: " + ("say which business with --business NAME: " + ", ".join(b["name"] for b in all_) if all_ else "there is no business in this LARIS yet.") )
        return 1
    if a.what:
        b, one = who[0], os.environ.get("LARIS_VALUE", "")
        try:
            with db.tx("owner", str(b["user_id"]), tenant=b["tenant_id"]) as c:
                ctx = Ctx(conn=c, role="owner", user_id=b["user_id"], tenant_id=b["tenant_id"], name=b["owner"])
                if a.what == "telegram":
                    if a.off:
                        telegram_bots.drop_bot(ctx, None)
                    else:
                        telegram_bots.connect_bot(ctx, one, None)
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
