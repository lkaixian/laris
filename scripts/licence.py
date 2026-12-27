"""Another licence, business owner or both for this own server, by whoever sits at it (docs/ENTERPRISE.md, "Whose LARIS is this"). Run by `licence` of laris.cmd, laris.sh
and laris.ps1, never by hand:
  licence.py                 whose LARIS this is
  licence.py use [OWNER]     the key is in LARIS_LICENCE_KEY. It works for the owner whose address it was issued to; with OWNER, that owner gets the address first."""
import os
import sys
from pathlib import Path

import psycopg

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src import db, license as lic  # noqa: E402
from src.api.deps import Ctx, audit  # noqa: E402
from src.api.license_routes import _activate  # noqa: E402
from src.errors import ApiError  # noqa: E402


def use(key: str, owner: str = "") -> str:
    with db.tx("owner", "system:licence", tenant=db.ALL_TENANTS) as c:
        lic.refresh(c)
        if not lic.configured():
            return "ERROR: this server does not check licences: no licence public key is set."
        p, why = lic.inspect(key)
        if not p:
            return "ERROR: " + ("this key was made for a newer version of LARIS. Update first, then enter it again." if why == "fields" else "that licence key is not valid. Copy the whole key from our email: it starts with LARIS1.")
        owners = c.execute("""select u.id, u.name, u.tenant_id, lower(u.email) email, u.email_verified_at is not null ok, u.past_emails past, coalesce(t.display_name, t.name) business
                              from users u join tenants t on t.id = u.tenant_id where u.role = 'owner' and u.active order by t.name, u.created_at""").fetchall()
    who = [u for u in owners if u["name"] == owner] if owner else [u for u in owners if u["ok"] and p["email"] in (u["email"], *u["past"])]
    if owner and len(who) != 1:
        return f"ERROR: {len(who)} owners are called {owner!r}. The owners here: {', '.join(u['name'] for u in owners)}."
    if not who:
        return f"ERROR: this key was issued to {p['email']}, and no owner here has that address. The owners here: {', '.join(u['name'] for u in owners)}. To give one of them the address, add --owner and the name."
    u = who[0]
    try:
        with db.tx("owner", str(u["id"]), tenant=u["tenant_id"]) as c:  # both or neither: a key that is refused changes no address
            ctx = Ctx(conn=c, role="owner", user_id=u["id"], tenant_id=u["tenant_id"], name=u["name"])
            if owner and not (u["ok"] and p["email"] in (u["email"], *u["past"])):
                c.execute("update users set email = %s, email_verified_at = now() where id = %s", (p["email"], u["id"]))
                audit(ctx, "users", u["id"], "email changed at the server", None, None)
            _activate(ctx, key)
    except ApiError as e:
        return f"ERROR: {e.message}"
    except psycopg.errors.UniqueViolation:
        return f"ERROR: somebody else here already has the address {p['email']}. Take it off that person in LARIS first."
    return f"{u['business']} now uses the {lic.plan_name(p['plan'], p.get('custom'))} licence of {p['email']}" + (f", until {lic.ends(p)[:10]}." if lic.ends(p) else ", with no end date.")


def whose() -> str:
    with db.tx("owner", "system:licence", tenant=db.ALL_TENANTS) as c:
        w = c.execute(Path(__file__).with_name("whose.sql").read_text(encoding="utf-8")).fetchone()
    return f"This LARIS belongs to {next(iter(w.values()))['text']}" if w else "ERROR: there is no business in this LARIS yet."


if __name__ == "__main__":
    out = use(os.environ.get("LARIS_LICENCE_KEY", "").strip(), " ".join(sys.argv[2:])) if sys.argv[1:2] == ["use"] else whose()
    print(out)
    sys.exit(out.startswith("ERROR"))
