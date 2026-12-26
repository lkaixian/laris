"""Two-step sign-in and approved devices on a freshly installed LARIS, with any authenticator app: the codes are worked out here from RFC 6238, not with LARIS's own code.
  PW=... python tests/enterprise_2fa.py [http://127.0.0.1:5000] [user]      Switches two-step off again and
leaves "only approved devices" on: `laris devices off`, the way back in on the server, is the next thing to try. Used by the installation tests on GitHub."""
import base64
import hashlib
import hmac
import json
import os
import struct
import sys
import time
import urllib.error
import urllib.request

API, USER, PW = (sys.argv[1:] + ["http://127.0.0.1:5000"])[0], (sys.argv[2:] + ["ciowner"])[0], os.environ["PW"]


def call(path, body=None, token="", method="POST", **headers):
    q = urllib.request.Request(API + path, None if method == "GET" else json.dumps(body or {}).encode(),
                               {"Content-Type": "application/json", **({"Authorization": f"Bearer {token}"} if token else {}), **headers}, method=method)
    try:
        with urllib.request.urlopen(q, timeout=60) as r:
            return r.status, json.load(r)
    except urllib.error.HTTPError as e:
        return e.code, json.load(e)["error"]


def code(secret, steps=0):
    """What Google Authenticator, Microsoft Authenticator, Aegis and the others show."""
    h = hmac.new(base64.b32decode(secret + "=" * (-len(secret) % 8)), struct.pack(">Q", int(time.time()) // 30 + steps), hashlib.sha1).digest()
    at = h[-1] & 15
    return f"{(struct.unpack('>I', h[at:at + 4])[0] & 0x7fffffff) % 10 ** 6:06d}"


def must(what, ok, seen=""):
    if not ok:
        sys.exit(f"WRONG: {what} {seen}")
    print("ok  ", what, flush=True)


def main():
    login = {"username": USER, "password": PW}
    token = call("/api/login", login)[1]["token"]
    s, made = call("/api/me/2fa/setup", {"password": PW}, token)
    must("this LARIS gives a picture for an authenticator app", s == 200 and "<svg" in made["svg"], s)
    if time.time() % 30 > 25:
        time.sleep(6)  # the code must not run out on its way
    s, on = call("/api/me/2fa/enable", {"code": code(made["secret"])}, token)
    must("a code from another maker's app switches it on, with 8 recovery codes", s == 200 and len(on["recovery_codes"]) == 8, s)
    s, r = call("/api/login", login)
    must("the password alone no longer signs in", s == 401 and r["code"] == "totp_required", (s, r.get("code")))
    s, r = call("/api/login", login | {"code": "000000"})
    must("a wrong code is refused", s in (401, 403) and r["code"] == "bad_code", (s, r.get("code")))
    s, r = call("/api/login", login | {"code": code(made["secret"], 1)})  # the one after: each code works once
    must("password and code sign in", s == 200, (s, r.get("code")))
    s, off = call("/api/me/2fa/disable", {"password": PW, "code": on["recovery_codes"][0]}, r["token"])
    must("a recovery code switches it off again", s == 200 and off == {"enabled": False}, s)
    s, r = call("/api/login/qr")
    must("signing in by QR code waits for an https address", s == 409 and r["code"] == "no_https", (s, r.get("code")))
    token, mine = call("/api/login", login)[1]["token"], {"X-Laris-Device": "new"}
    s, r = call("/api/settings/devices", {"on": True}, token, "PUT", **mine)
    must("only approved devices: on, and this device gets its key", s == 200 and r["device_key"], s)
    key = r["device_key"]
    here = call("/api/settings/devices", None, token, "GET")[1]["main_computer"]
    print("     the server's own computer:", here)
    far = {**mine, "X-Forwarded-For": "203.0.113.9"} if here else mine  # as a tunnel or proxy says it
    s, r = call("/api/login", login, **far)
    must("the right password on a new device waits", s == 403 and r["code"] == "device_waiting" and r["device_key"], (s, r.get("code")))
    s, r = call("/api/login", login, **{**far, "X-Laris-Device": key})
    must("the approved device signs in", s == 200, (s, r.get("code")))
    s, r = call("/api/login", login)
    must("the server's own computer is always let in, any other is not", s == (200 if here else 403), (s, r.get("code")))


if __name__ == "__main__":
    main()
