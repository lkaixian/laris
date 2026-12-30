"""Every address that only reads, asked on a bare server (no public address, no mail, nothing connected), for something that does not exist: an answer, never "Something went wrong"."""
import re
from uuid import uuid4

from fastapi.routing import APIRoute

from src.app import app
from support.fixtures import env, pg_url  # noqa: F401


def test_no_address_breaks(env):
    broken, asked = [], 0
    for x in app.routes:
        for y in x.original_router.routes if hasattr(x, "original_router") else [x]:
            if not isinstance(y, APIRoute) or "GET" not in y.methods:
                continue
            for who in (env.O, env.S, {}):
                url = re.sub(r"\{[^}]+\}", str(uuid4()), y.path)
                r = env.c.get(url, headers=who, follow_redirects=False)
                asked += 1
                if r.status_code == 500:
                    broken.append((url, "owner" if who is env.O else "staff" if who else "nobody"))
    assert not broken and asked > 500, broken


def test_a_null_character_is_refused_not_a_crash(env):
    for path, body in (("/api/login", {"username": "a\0b", "password": "x"}), ("/api/permits", {"name": "a\0b"})):
        r = env.c.post(path, json=body, headers=env.O)
        assert r.status_code == 422 and r.json()["error"]["code"] == "bad_value", r.text
