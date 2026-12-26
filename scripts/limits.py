"""What LARIS may use on an own server, and whom to tell when it comes near (docs/ENTERPRISE.md, "Limits and alerts"). Run by `limits` of laris.cmd, laris.sh and laris.ps1,
never by hand. A line "SET NAME=value" is for the tool: it saves it in .env and starts LARIS again, because Docker and Windows keep the limits on processor and memory.
  limits.py                                                       what it uses, the limits, whom it tells
  limits.py --cores 2 --memory 4 --disk 50 --at 80                0 takes a limit away; memory and disk in GB; at = percent
  limits.py tell telegram | whatsapp --number N | email --to A | hook    the address of a chat channel comes in LARIS_VALUE
  limits.py tell telegram off                                     the same for the others
  limits.py test                                                  send a message to all of them now"""
import argparse
import json
import os
import re
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src import db, mailer, watch  # noqa: E402
from src.own import businesses  # noqa: E402

GB = watch.GB
MEMORY = {"APP_MEM": 0.5, "DB_MEM": 0.25, "BACKUP_MEM": 0.125, "TUNNEL_MEM": 0.0625, "CADDY_MEM": 0.0625}  # how docker-compose.yml shares it


class Problem(Exception):
    pass


def number(text: str, what: str, low: float, high: float) -> float:
    try:
        n = float(text)
    except ValueError:
        raise Problem(f"{what} is a number.") from None
    if n and not low <= n <= high:
        raise Problem(f"{what} can be {low:g} to {high:g}, or 0 for no limit.")
    return n


def change(a, r: dict, m: dict) -> list[str]:
    """Keeps --disk and --at here; gives back what the tool has to save for --cores and --memory."""
    out, s, docker = [], dict(r["settings"]), os.name != "nt"
    if a.cores is not None:
        n = number(a.cores, "The number of processor cores", 1, m["cores"])
        if n != int(n):
            raise Problem("Processor cores are whole: 1, 2, 3.")
        out += [f"LIMIT_CORES={int(n) or ''}"] + ([f"CPU_SET={f'0-{int(n) - 1}' if n else ''}"] if docker else [])
    if a.memory is not None:
        n = number(a.memory, "The memory in GB", 1, round(m["memory"] / GB, 1))
        out += [f"LIMIT_MEMORY={f'{n:g}' if n else ''}"] + ([f"{k}={f'{int(n * 1024 * part)}m' if n else ''}" for k, part in MEMORY.items()] if docker else [])
    if a.disk is not None:
        s["disk"] = number(a.disk, "The storage in GB", 1, 100_000)
    if a.at is not None:
        s["at"] = number(a.at, "The percent", 50, 99) or watch.AT
    if s != r["settings"]:
        with db.tx("owner", "system:watch", tenant=db.ALL_TENANTS) as c:
            watch.save(c, settings=s)
    return out


def place(a, to: dict) -> dict:
    if a.off:
        return {k: v for k, v in to.items() if k != a.place}
    who = [b for b in businesses() if not a.business or b["name"].casefold() == a.business.casefold()]
    if not who:
        raise Problem("There is no business of that name in this LARIS." if a.business else "There is no business in this LARIS yet.")
    if a.place == "telegram":
        v = str(who[0]["tenant_id"])
    elif a.place == "whatsapp":
        n = re.sub(r"\D", "", a.number)
        if not 8 <= len(n) <= 15:
            raise Problem("Give the whole WhatsApp number with its country code: --number 60123456789")
        v = {"tenant": str(who[0]["tenant_id"]), "number": n}
    elif a.place == "email":
        v = [x.strip() for x in a.to.split(",") if x.strip()]
        if not v or len(v) > 5 or not all(re.fullmatch(r"[^@\s,<>\"']+@[^@\s,<>\"']+\.[^@\s,<>\"']+", x) for x in v):
            raise Problem("Give one to five email addresses: --to you@example.com")
        if not mailer.enabled():
            raise Problem("Email is not set up on this server yet, so nothing could be sent.")
    else:
        v = os.environ.get("LARIS_VALUE", "").strip()
        if not v or len(v) > 1000 or not watch.allowed_hook(v):
            raise Problem("Give the https address of the channel: in Slack, Discord, Google Chat or Mattermost it is called an incoming webhook.")
    got = watch.tell("LARIS\n\nThis is where alerts of your LARIS server will come.", {a.place: v})
    if got[a.place]:
        raise Problem("Nothing was changed: " + got[a.place])
    return to | {a.place: v}


def shown(to: dict) -> dict:
    """Without what is secret: of a chat channel only the host."""
    return {"telegram": bool(to.get("telegram")), "whatsapp": to["whatsapp"]["number"] if to.get("whatsapp") else None, "email": to.get("email") or [],
            "hook": re.sub(r"^https?://([^/]+).*", r"\1", to["hook"]) if to.get("hook") else None}


def words(x: dict) -> list[str]:
    n, k, m, z = x["now"], x["limits"], x["machine"], watch.size
    out = [f"{'':<11}{'uses now':<16}{'limit':<16}this computer has"]
    out.append(f"{'Processor':<11}{'not measured' if n.get('cpu') is None else '%.1f cores' % n['cpu']:<16}{'%g cores' % k['cores'] if k['cores'] else 'none':<16}{m['cores']} cores")
    out.append(f"{'Memory':<11}{'not measured' if n.get('memory') is None else z(n['memory']):<16}{'%g GB' % k['memory'] if k['memory'] else 'standard' if os.name != 'nt' else 'none':<16}{z(m['memory'])}")
    out.append(f"{'Storage':<11}{z(n.get('disk') or 0):<16}{'%g GB' % k['disk'] if k['disk'] else 'none':<16}{z(m['free'])} free of {z(m['disk'])}")
    if n.get("at"):
        out.append(f"Measured {datetime.fromisoformat(n['at']).astimezone():%d %b %Y, %H:%M}. Storage is the database and the backups on this computer.")
    to = x["to"]
    names = [*(["Telegram"] if to["telegram"] else []), *([f"WhatsApp {to['whatsapp']}"] if to["whatsapp"] else []), *to["email"], *([to["hook"]] if to["hook"] else [])]
    out.append(f"You are told from {k['at']:g} % of a limit" + (": " + ", ".join(names) + "." if names else ", but no place is set yet: limits tell telegram"))
    return out + [f"NOW: {o['text']}" for o in x["open"]]


def view(r: dict, m: dict) -> dict:
    s = r["settings"]
    return {"now": r["seen"], "machine": m, "limits": {"cores": watch.limit("LIMIT_CORES"), "memory": watch.limit("LIMIT_MEMORY"), "disk": s.get("disk") or 0, "at": s.get("at") or watch.AT},
            "to": shown(watch.targets(r)), "open": [{"what": k, "text": v["text"].replace("\n", " "), "since": v["since"]} for k, v in r["open"].items()]}


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(prog="limits", description="What LARIS may use on this computer, and whom it tells when it comes near.")
    p.add_argument("what", nargs="?", choices=["tell", "test"])
    p.add_argument("place", nargs="?", choices=["telegram", "whatsapp", "email", "hook"])
    p.add_argument("off", nargs="?", choices=["off"])
    p.add_argument("--cores", help="processor cores LARIS may use; 0: all")
    p.add_argument("--memory", help="GB of memory LARIS may use; 0: the standard")
    p.add_argument("--disk", help="GB LARIS may store; 0: no limit")
    p.add_argument("--at", help="tell from this percent of a limit, 50 to 99")
    p.add_argument("--number", default="", help="the WhatsApp number to tell")
    p.add_argument("--to", default="", help="the email address to tell, or several with commas")
    p.add_argument("--business", default="", help="whose bot or WhatsApp account sends it, when this LARIS has several businesses")
    p.add_argument("--json", action="store_true")
    a = p.parse_args(argv)

    def read():
        with db.tx("owner", "system:watch", tenant=db.ALL_TENANTS) as c:
            return watch.row(c)
    r, m, keep = read(), watch.machine(), []
    try:
        if a.what == "tell":
            if not a.place:
                raise Problem("Say where: telegram, whatsapp, email or hook.")
            to = place(a, watch.targets(r))
            with db.tx("owner", "system:watch", tenant=db.ALL_TENANTS) as c:
                watch.save(c, to=to)
        elif a.what == "test":
            to = watch.targets(r)
            if not to:
                raise Problem("No place is set yet: limits tell telegram")
            bad = {k: v for k, v in watch.tell("LARIS\n\nThis is a test of the alerts of your LARIS server.", to).items() if v}
            if bad:
                raise Problem("; ".join(f"{k}: {v}" for k, v in bad.items()))
            if not a.json:
                print("Sent: " + ", ".join(to))
                return 0
        else:
            keep = change(a, r, m)
    except Problem as e:
        print(f"ERROR: {e}")
        return 1
    if keep:
        print("Saved.\n" + "\n".join(f"SET {x}" for x in keep))
        return 0
    x = view(read(), m)
    print(json.dumps(x) if a.json else "\n".join(words(x)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
