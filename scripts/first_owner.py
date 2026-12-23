"""Create the first business and its owner on a fresh LARIS server, with no email needed (Enterprise install, docs/ENTERPRISE.md):
  docker compose exec -e FIRST_OWNER_PASSWORD=... app python scripts/first_owner.py "Business name" "Owner name" username [--email owner@company.example] [--template made_to_order]
--email marks that address as verified (you have a shell on this server): a licence key is bound to the owner's verified email, so give
the address the key was issued to. The password comes from FIRST_OWNER_PASSWORD, else it is asked for. Refuses when any business already exists, so it cannot be used to add an
account to a running installation (use Team in the app, or scripts/create_token.py account)."""
import getpass
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src import auth, db  # noqa: E402


def main(argv) -> int:
    a = list(argv)
    template = "made_to_order"
    if "--template" in a:
        i = a.index("--template")
        template = a[i + 1]
        del a[i:i + 2]
    email = None
    if "--email" in a:
        i = a.index("--email")
        email = a[i + 1].strip().lower()
        del a[i:i + 2]
        if "@" not in email or len(email) > 254:
            print("refused: that is not an email address")
            return 1
    if len(a) != 3:
        print(__doc__)
        return 2
    business, owner, username = a
    pw = os.environ.get("FIRST_OWNER_PASSWORD") or getpass.getpass("Owner password: ")
    if why := (auth.weak_password(pw, username) if len(pw) >= auth.MIN_PASSWORD else f"the password needs at least {auth.MIN_PASSWORD} characters"):
        print("refused:", why)
        return 1
    with db.tx("owner", "system:first-owner", tenant=db.ALL_TENANTS) as c:
        if c.execute("select 1 from tenants limit 1").fetchone():
            print("refused: a business already exists on this server")
            return 1
        tid = db.create_tenant(c, business, template)
        c.execute("""insert into users(tenant_id, name, username, email, email_verified_at, role, password_hash, active)
                      values (%s,%s,%s,%s,case when %s::text is null then null else now() end,'owner',%s,true)""", (tid, owner, username, email, email, auth.hash_password(pw)))
    print(f"created {business!r} with owner {username!r}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
