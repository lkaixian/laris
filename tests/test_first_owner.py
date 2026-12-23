"""scripts/first_owner.py: the first business and owner of an Enterprise install, only on an empty server."""
import sys
from pathlib import Path

import pytest

from src import db
from support.fixtures import env, pg_url  # noqa: F401

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import first_owner  # noqa: E402


def test_refuses_a_server_that_already_has_a_business(env, monkeypatch, capsys):
    monkeypatch.setenv("FIRST_OWNER_PASSWORD", "a-long-unusual-passphrase-42")
    assert first_owner.main(["Shop", "Aminah", "aminah"]) == 1
    assert "already exists" in capsys.readouterr().out


def test_a_weak_password_is_refused_before_anything_is_created(env, monkeypatch, capsys):
    monkeypatch.setenv("FIRST_OWNER_PASSWORD", "short")
    assert first_owner.main(["Shop", "Aminah", "aminah"]) == 1
    assert "at least" in capsys.readouterr().out


def test_creates_the_business_and_a_working_owner_on_an_empty_server(env, monkeypatch):
    monkeypatch.setenv("FIRST_OWNER_PASSWORD", "a-long-unusual-passphrase-42")
    with db.tx("owner", "test", tenant=db.ALL_TENANTS) as c:
        for t in c.execute("select id from tenants").fetchall():  # the test database comes with demo data
            c.execute("update tenants set delete_after = now() - interval '1 day' where id=%s", (t["id"],))
            c.execute("select laris_purge_tenant(%s)", (t["id"],))
    assert first_owner.main(["Kedai Baru", "Aminah", "aminah"]) == 0
    r = env.c.post("/api/login", json={"username": "aminah", "password": "a-long-unusual-passphrase-42"})
    assert r.status_code == 200 and r.json()["token"]


def test_the_owner_email_is_verified_so_a_licence_key_can_be_activated(env, monkeypatch):
    monkeypatch.setenv("FIRST_OWNER_PASSWORD", "a-long-unusual-passphrase-42")
    with db.tx("owner", "test", tenant=db.ALL_TENANTS) as c:
        for t in c.execute("select id from tenants").fetchall():
            c.execute("update tenants set delete_after = now() - interval '1 day' where id=%s", (t["id"],))
            c.execute("select laris_purge_tenant(%s)", (t["id"],))
    assert first_owner.main(["Kedai Baru", "Aminah", "aminah", "--email", "Aminah@Kedai.test"]) == 0
    with db.tx("owner", "test", tenant=db.ALL_TENANTS) as c:
        u = c.execute("select email, email_verified_at is not null v from users where username='aminah'").fetchone()
    assert u["email"] == "aminah@kedai.test" and u["v"] is True
    assert first_owner.main(["X", "Y", "yy", "--email", "nope"]) == 1
