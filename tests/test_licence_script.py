"""scripts/licence.py: another licence or another owner for an own server, by whoever sits at it."""
import json
import sys
from pathlib import Path

from src import db
from src import license as lic
from support.fixtures import env, pg_url  # noqa: F401
from test_license import fresh, on, token  # noqa: F401

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import licence  # noqa: E402


def one(q, *a):
    with db.tx("owner", "test", tenant=db.ALL_TENANTS) as c:
        return c.execute(q, a).fetchone()


def test_another_key_and_another_owner(env, on):
    with db.tx("owner", "test", tenant=db.ALL_TENANTS) as c:
        o = c.execute("select id, name, tenant_id from users where role='owner' and active order by created_at limit 1").fetchone()
        c.execute("update users set email='old@shop.test', email_verified_at=now() where id=%s", (o["id"],))
        c.execute("update tenants set license_token=null, license_id=null where id=%s", (o["tenant_id"],))
    assert "No licence key yet" in licence.whose()
    assert "is not valid" in licence.use("LARIS1.nonsense")
    # the key of somebody who is not here changes nothing, and says who could take the address
    new = token("new@shop.test")
    said = licence.use(new)
    assert said.startswith("ERROR") and "new@shop.test" in said and o["name"] in said
    assert licence.use(new, "Nobody").startswith("ERROR: 0 owners")
    # a key that has ended leaves the owner's address alone, too
    assert licence.use(token("late@shop.test", days=1, now=1_600_000_000), o["name"]).startswith("ERROR")
    assert one("select email from users where id=%s", o["id"])["email"] == "old@shop.test"
    assert "licence of new@shop.test" in licence.use(new, o["name"])
    got = one("select license_token k, license_email e from tenants where id=%s", o["tenant_id"])
    assert got == {"k": new, "e": "new@shop.test"} and one("select email from users where id=%s", o["id"])["email"] == "new@shop.test"
    w = licence.whose()
    assert "new@shop.test" in w and w.endswith(f"key ending in {new[-6:]}.") and new not in w
    # the next key for the same address needs no name
    assert "Standard licence" in licence.use(token("new@shop.test")) and lic.inspect(one("select license_token k from tenants where id=%s", o["tenant_id"])["k"])[0]
