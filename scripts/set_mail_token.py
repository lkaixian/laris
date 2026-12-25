"""Change the Mailtrap token and the sender address LARIS sends email with.

    python scripts/set_mail_token.py                  sends one test email from this computer, changes nothing
    python scripts/set_mail_token.py pi@<server>      the same, and when it was accepted the server uses it from then on

The token is asked for here, is not shown while you type or paste it, travels over ssh only, and is in no command line and no file but the server's .env."""
import getpass
import json
import re
import subprocess
import sys
import urllib.error
import urllib.request

SERVER = r'''
import os, re, subprocess, sys, time
os.chdir(os.path.expanduser(os.environ.get("LARIS_DIR", "~/LARIS")))
old = new = open(".env", encoding="utf8").read()
for k, v in NEW.items():
    new, n = re.subn(rf"^#?[ \t]*{k}=.*$", lambda m: f"{k}={v}", new, count=1, flags=re.M)
    if not n:
        new = new.rstrip("\n") + f"\n{k}={v}\n"

def save(text):
    fd = os.open(".env.new", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf8") as f:
        f.write(text)
    os.replace(".env.new", ".env")
    subprocess.run(["docker", "compose", "up", "-d", "--no-build", "app"], check=True, stdin=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

save(new)
ok = "import urllib.request as u; u.urlopen('http://127.0.0.1:5000/ready', timeout=3)"
for _ in range(45):
    if subprocess.run(["docker", "compose", "exec", "-T", "app", "python", "-c", ok], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0:
        sys.exit(print("Done. LARIS is running and sends email with the new settings."))
    time.sleep(2)
save(old)
sys.exit("LARIS did not come back with the new settings, so the old ones were put back.")
'''
EMAIL = re.compile(r"[A-Za-z0-9._+-]{1,64}@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)+")


def try_it(token: str, sender: str, to: str) -> None:
    body = {"from": {"email": sender, "name": "LARIS"}, "to": [{"email": to}], "subject": "LARIS test email", "text": f"Email from {sender} works."}
    q = urllib.request.Request("https://send.api.mailtrap.io/api/send", json.dumps(body).encode(), {"Authorization": f"Bearer {token}", "Content-Type": "application/json", "User-Agent": "laris"})
    try:
        urllib.request.urlopen(q, timeout=20).close()
    except urllib.error.HTTPError as e:
        why = {401: "the token is wrong or was switched off", 403: f"this token may not send from {sender.split('@')[1]}. Is the domain verified in Mailtrap?"}.get(e.code, f"answer {e.code}")
        sys.exit(f"Mailtrap refused the test email: {why}. Nothing was changed.")
    except OSError:
        sys.exit("Mailtrap did not answer. Nothing was changed.")


def main(host: str = "") -> int:
    sender = input("Sender address, for example noreply@larisniaga.com: ").strip()
    to = input("Send the test email to: ").strip()
    token = getpass.getpass("Mailtrap token (not shown): ").strip()
    if not (EMAIL.fullmatch(sender) and EMAIL.fullmatch(to) and re.fullmatch(r"[A-Za-z0-9_-]{16,200}", token)):
        sys.exit("One of these does not look right. Nothing was changed.")
    try_it(token, sender, to)
    print(f"Mailtrap accepted it. Look for the test email at {to}, also in spam.")
    if not host:
        return 0
    if input("Did it arrive, and shall the server use it from now on? Type yes: ").strip().lower() != "yes":
        sys.exit("Nothing was changed.")
    return subprocess.run(["ssh", "--", host, "python3", "-"], input=f"NEW = { {'MAILTRAP_API_TOKEN': token, 'MAILTRAP_SENDER_EMAIL': sender}!r}\n{SERVER}".encode()).returncode


if __name__ == "__main__":
    if len(sys.argv) > 2 or sys.argv[1:2] in (["-h"], ["--help"]):
        sys.exit(__doc__)
    sys.exit(main(*sys.argv[1:]))
