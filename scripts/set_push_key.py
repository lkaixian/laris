"""Give the LARIS server the Firebase key it needs to send phone notifications. Run it on the computer that downloaded the key:

    python scripts/set_push_key.py pi@<server> [key.json]

Without a file name it takes the newest *firebase-adminsdk*.json in Downloads. The key is tried with Google first and saved only if it works.
It travels over ssh, is never shown, and is in no command line."""
import json
import subprocess
import sys
from pathlib import Path

SERVER = r'''
import json, os, re, subprocess, sys, time
os.chdir(os.path.expanduser("~/LARIS"))
app = ["docker", "compose", "exec", "-T", "app", "python", "-c"]
# a message to a phone that does not exist, for checking only: Google answers 400 when the key may send, 401 or 403 when it may not
TRY = """import sys, os, time, httpx
os.environ["FIREBASE_SERVICE_ACCOUNT"] = sys.stdin.read()
from src import fcm
a = fcm._account()
if not a: sys.exit("The server cannot read the key.")
try: t = fcm._bearer(a, time.time())
except Exception as e: sys.exit("Google refused the key (" + type(e).__name__ + ").")
r = httpx.post(fcm.SEND_URL.format(a["project_id"]), timeout=15, headers={"Authorization": "Bearer " + t}, json={"validate_only": True, "message": {"token": "none", "notification": {"title": "x"}}})
if r.status_code not in (200, 400, 404): sys.exit("Google took the key but does not let it send (" + str(r.status_code) + "). Is Cloud Messaging switched on in the Firebase project?")
"""
r = subprocess.run(app + [TRY], input=KEY, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
if r.returncode:
    sys.exit((r.stderr.strip().splitlines() or ["The check did not run."])[-1] + " Nothing was changed.")
print("Google accepted the key. Saving and restarting LARIS...", flush=True)
old = open(".env", encoding="utf8").read()
line = "FIREBASE_SERVICE_ACCOUNT='" + KEY + "'"
new, n = re.subn(r"^#?[ \t]*FIREBASE_SERVICE_ACCOUNT=.*$", lambda m: line, old, count=1, flags=re.M)

def save(text):
    fd = os.open(".env.new", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf8") as f:
        f.write(text)
    os.replace(".env.new", ".env")
    subprocess.run(["docker", "compose", "up", "-d", "--no-build", "app"], check=True, stdin=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

save(new if n else old.rstrip("\n") + "\n" + line + "\n")
ok = "import urllib.request as u, sys; from src import fcm; u.urlopen('http://127.0.0.1:5000/ready', timeout=3); sys.exit(0 if fcm.enabled() else 3)"
for _ in range(45):
    if subprocess.run(app + [ok], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0:
        sys.exit(print("Done. LARIS is running and can send notifications to phones."))
    time.sleep(2)
save(old)
sys.exit("LARIS did not come back with the new key, so the old settings were put back.")
'''


def main(host: str, name: str = "") -> int:
    found = [Path(name)] if name else sorted((Path.home() / "Downloads").glob("*firebase-adminsdk*.json"), key=lambda p: p.stat().st_mtime)
    if not found:
        sys.exit("No key file in Downloads. Firebase console > Project settings > Service accounts > Generate new private key.")
    acct = json.loads(found[-1].read_text(encoding="utf-8"))
    if acct.get("type") != "service_account" or not acct.get("private_key"):
        sys.exit(f"{found[-1].name} is not a service account key.")
    phone = Path(__file__).parent.parent / "mobile/android/app/google-services.json"
    if phone.is_file() and (want := json.loads(phone.read_text(encoding="utf-8"))["project_info"]["project_id"]) != acct["project_id"]:
        sys.exit(f"This key is for {acct['project_id']}, but the phone app uses {want}.")
    key = json.dumps(acct, separators=(",", ":"))  # one line, line breaks inside the key stay \n
    if "'" in key:
        sys.exit("The key file has an unexpected ' in it.")
    code = subprocess.run(["ssh", host, "python3", "-"], input=f"KEY = {key!r}\n{SERVER}".encode()).returncode
    if code == 0:
        print(f"Now delete {found[-1]}: the server has it, and anyone with that file can send as you.")
    return code


if __name__ == "__main__":
    if len(sys.argv) not in (2, 3):
        sys.exit(__doc__)
    sys.exit(main(*sys.argv[1:]))
