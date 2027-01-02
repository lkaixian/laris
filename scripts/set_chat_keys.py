"""Set what LARIS needs to connect the WhatsApp numbers and Telegram bots of businesses (docs/WHATSAPP.md).

    python scripts/set_chat_keys.py                  checks what you type with Meta and Telegram, changes nothing
    python scripts/set_chat_keys.py pi@<server>      the same, and the server uses it from then on

Leave a line empty to leave that part as it is. Secrets are asked for here, are not shown while you type or paste them, travel over ssh only, and are in no
command line and no file but the server's .env."""
import getpass
import json
import re
import secrets
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request

from set_mail_token import SERVER


def ask(url: str, who: str) -> tuple[int, dict]:
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "laris"}), timeout=20) as r:
            return r.status, json.load(r)
    except urllib.error.HTTPError as e:
        return e.code, {}
    except (OSError, ValueError):
        sys.exit(f"{who} did not answer. Nothing was changed.")


def meta(app: str, conf: str, secret: str) -> dict:
    if not (re.fullmatch(r"\d{5,32}", app) and re.fullmatch(r"\d{5,32}", conf) and re.fullmatch(r"[0-9a-f]{32}", secret)):
        sys.exit("The app ID and the configuration ID have digits only, and the app secret has 32 letters and digits. Nothing was changed.")
    q = urllib.parse.urlencode({"client_id": app, "client_secret": secret, "grant_type": "client_credentials"})
    if ask(f"https://graph.facebook.com/oauth/access_token?{q}", "Meta")[0] != 200:
        sys.exit("Meta does not accept this app secret for this app ID. Nothing was changed.")
    print("Meta accepts the app ID and the app secret.")
    return {"WHATSAPP_APP_ID": app, "WHATSAPP_SIGNUP_CONFIG_ID": conf, "WHATSAPP_APP_SECRET": secret, "WHATSAPP_VERIFY_TOKEN": secrets.token_urlsafe(24)}


def helper(token: str) -> dict:
    if not re.fullmatch(r"\d{5,20}:[A-Za-z0-9_-]{30,64}", token):
        sys.exit("That does not look like a bot token. Nothing was changed.")
    code, got = ask(f"https://api.telegram.org/bot{token}/getMe", "Telegram")
    me = got.get("result") or {}
    if code != 200 or not me.get("username"):
        sys.exit("Telegram does not accept this token. Nothing was changed.")
    print(f"Telegram knows it: @{me['username']}.")
    if not me.get("can_manage_bots"):
        sys.exit("But Bot Management is off for it, so businesses could not make their bot with one tap. Turn it on in @BotFather (your bot, Bot Settings), then run this again. Nothing was changed.")
    return {"LARIS_HELPER_BOT_TOKEN": token}


def main(host: str = "") -> int:
    new: dict = {}
    print("WhatsApp: from your app at developers.facebook.com. Enter alone skips it.")
    if app := input("App ID: ").strip():
        new |= meta(app, input("Configuration ID (Facebook Login for Business, Configurations): ").strip(), getpass.getpass("App secret (App settings, Basic; not shown): ").strip())
    print("Telegram: the one LARIS bot that makes the bots of businesses. Enter alone skips it.")
    if token := getpass.getpass("Bot token (not shown): ").strip():
        new |= helper(token)
    if not new:
        sys.exit("Nothing was typed, so nothing was changed.")
    if not host:
        print("This was only a check. To use it: python scripts/set_chat_keys.py pi@<server>")
        return 0
    if input(f"Shall the server {host} use this from now on? It starts again, which takes about a minute. Type yes: ").strip().lower() != "yes":
        sys.exit("Nothing was changed.")
    code = subprocess.run(["ssh", "--", host, "python3", "-"], input=f"NEW = {new!r}\n{SERVER}".encode()).returncode
    if not code and app:
        print("\nLast step at Meta: your app, WhatsApp, Configuration, Webhook. Enter these two, press Verify and save, then subscribe to: messages, account_update\n"
              f"  Callback URL   the address of your LARIS, then /webhooks/whatsapp\n  Verify token   {new['WHATSAPP_VERIFY_TOKEN']}")
    return code


if __name__ == "__main__":
    if len(sys.argv) > 2 or sys.argv[1:2] in (["-h"], ["--help"]) or sys.argv[1:2] and sys.argv[1].startswith("-"):
        sys.exit(__doc__)
    sys.exit(main(*sys.argv[1:]))
