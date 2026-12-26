"""Approved devices on an own server (docs/ENTERPRISE.md, "Only devices you approved"): the way back in when no approved device is left. Run by `devices` of
laris.cmd, laris.sh and laris.ps1, never by hand. Whoever can run it owns the server already.
  devices.py                       the switch and the list, each device with a short code
  devices.py approve | refuse | remove CODE
  devices.py off                   any device may sign in again; switching it on is done in LARIS, by an owner on the device to keep"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src import db, devices  # noqa: E402
from src.own import businesses  # noqa: E402
from src.push import _label  # noqa: E402


def name(d: dict) -> str:
    ua = d["device"]
    return "LARIS Desktop" if ua.startswith("laris-desktop/") else f"phone {ua}" if d["phone"] else _label(ua)


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(prog="devices", description="Which devices may sign in, when only approved ones may.")
    p.add_argument("what", nargs="?", choices=["approve", "refuse", "remove", "off"])
    p.add_argument("code", nargs="?", default="", help="the code in front of the device in the list")
    p.add_argument("--business", default="", help="which business, when this LARIS has several")
    a = p.parse_args(argv)
    who = [b for b in businesses() if a.business.casefold() in ("", b["name"].casefold())]
    with db.tx("owner", "system:devices", tenant=db.ALL_TENANTS) as c:
        if a.what == "off":
            if len(who) != 1:
                print("ERROR: say which business with --business NAME: " + ", ".join(b["name"] for b in businesses()))
                return 1
            devices.switch(c, who[0]["tenant_id"], who[0]["user_id"], False)
            devices.audit(c, who[0]["tenant_id"], "server", "only approved devices: off")
        elif a.what:
            hit = [(b, d) for b in who for d in devices.listed(c, b["tenant_id"]) if a.code and str(d["id"]).startswith(a.code.lower())]
            if len(hit) != 1:
                print("ERROR: " + (f"more than one device begins with {a.code}: write more of its code." if hit else "no such device. The list shows a code in front of each."))
                return 1
            b, d = hit[0]
            if a.what == "remove":
                c.execute("delete from known_devices where id=%s", (d["id"],))
            else:
                devices.decide(c, d["id"], a.what == "approve", "server")
            devices.audit(c, b["tenant_id"], "server", {"approve": "device approved", "refuse": "device refused", "remove": "device removed"}[a.what])
        for b in who:
            on = c.execute("select devices_only from tenants where id=%s", (b["tenant_id"],)).fetchone()["devices_only"]
            print(f"{b['name']}: " + ("only approved devices may sign in" if on else "any device may sign in"))
            rows = devices.listed(c, b["tenant_id"])
            for d in rows:
                print(f"  {str(d['id'])[:8]}  {d['status']:<9} {name(d)[:28]:<28} {d['person'][:20]:<20} {d['created_at']:%d %b %Y %H:%M}  {d['ip'] or ''}".rstrip())
            if not rows:
                print("  no device has asked yet")
    if a.what == "approve":
        print("Approved. They can sign in on that device now.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
