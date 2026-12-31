"""Going back from a nightly version to a release (scripts/convert_db.py): the data moves into the older layout, is compared, and what has no place there is named. Two databases of its own."""
import os
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

import psycopg
import pytest

URL = os.environ.get("DATABASE_URL_TEST")
pytestmark = pytest.mark.skipif(not URL, reason="DATABASE_URL_TEST not set")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def at(name):
    return urlunsplit(urlsplit(URL)._replace(path="/" + name))


def go(to="conv_new"):
    return subprocess.run([sys.executable, str(ROOT / "scripts" / "convert_db.py"), "--code", str(ROOT), "--to", to], capture_output=True, text=True, encoding="utf-8",
                          env={k: v for k, v in os.environ.items() if k not in ("DATABASE_URL_OWNER", "LARIS_APP_PASSWORD", "SEED")} | {"DATABASE_URL": at("conv_old")})


@pytest.fixture(scope="module")
def ahead():
    from src import db
    with psycopg.connect(URL, autocommit=True) as c:
        for n in "conv_old", "conv_new":
            c.execute(f"drop database if exists {n} with (force)")
            c.execute(f"create database {n}")
        db.apply_schema(seed=True, at=at("conv_old"))
        yield c
        for n in "conv_old", "conv_new":
            c.execute(f"drop database if exists {n} with (force)")


def new_db(c):
    c.execute("drop database if exists conv_new with (force)")
    c.execute("create database conv_new")


def test_everything_known_is_copied_and_the_rest_is_named(ahead):
    with psycopg.connect(at("conv_old"), autocommit=True) as o:
        o.execute("select set_config('laris.tenant', '*', false)")
        o.execute("alter table tenants add column from_nightly text, add column quiet boolean default false")
        o.execute("create table only_nightly (id int); insert into only_nightly values (1), (2)")
        o.execute("update tenants set from_nightly = 'x', display_name = 'SAMPLE 咖啡 \\ tab\there'")
        o.execute("create sequence if not exists conv_seq")
        seq = o.execute("select quote_ident(relname) from pg_class where relkind = 'S' and relnamespace = 'public'::regnamespace and relname <> 'conv_seq' order by 1 limit 1").fetchone()[0]
        o.execute(f"select setval('public.{seq}', 4711)")
        docs = o.execute("select count(*) from documents").fetchone()[0]
    new_db(ahead)
    r = go()
    assert r.returncode == 0, r.stdout + r.stderr
    assert "STAYS BEHIND tenants.from_nightly: 1 values" in r.stdout and "STAYS BEHIND only_nightly: 2 rows" in r.stdout and "quiet" not in r.stdout
    with psycopg.connect(at("conv_new")) as n:
        assert n.execute("select display_name from tenants").fetchone()[0] == "SAMPLE 咖啡 \\ tab\there"
        assert docs and n.execute("select count(*) from documents").fetchone()[0] == docs
        assert n.execute(f"select nextval('public.{seq}')").fetchone()[0] == 4712
        assert not n.execute("select to_regclass('public.only_nightly')").fetchone()[0]


def test_a_value_the_release_does_not_know_stops_everything(ahead):
    with psycopg.connect(at("conv_old"), autocommit=True) as o:
        o.execute("select set_config('laris.tenant', '*', false)")
        o.execute("alter table tenants drop constraint if exists conv_check")
        names = [x[0] for x in o.execute("select conname from pg_constraint where conrelid = 'users'::regclass and contype = 'c' and pg_get_constraintdef(oid) like '%%language%%'")]
        for x in names:
            o.execute(f'alter table users drop constraint "{x}"')
        o.execute("update users set language = 'xx'")
    assert names
    new_db(ahead)
    r = go()
    assert r.returncode == 1 and "ERROR: users holds something that version does not know" in r.stdout + r.stderr
    assert "'xx'" not in r.stdout + r.stderr  # never a row
