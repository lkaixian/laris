"""A save is in the database before the answer leaves. FastAPI's own default ends a `yield` dependency after the answer is sent, so the next
request (another tab, a customer's phone) could still read the old data, and a save that failed at the very end had already said it worked."""
import asyncio
import inspect
import json
from contextlib import contextmanager

from src import db
from src.app import app

from support.fixtures import env, pg_url  # noqa: F401


def test_the_answer_leaves_after_the_save(env, monkeypatch):  # noqa: F811
    seen, tx = [], db.tx

    @contextmanager
    def watched(*a, **k):
        with tx(*a, **k) as c:
            yield c
        seen.append("saved")
    monkeypatch.setattr(db, "tx", watched)
    body = json.dumps({"enabled": True}).encode()

    async def call():
        async def receive():
            return {"type": "http.request", "body": body, "more_body": False}

        async def send(m):
            if m["type"] == "http.response.start":
                seen.append(m["status"])
        head = {**env.O, "content-type": "application/json", "content-length": str(len(body)), "host": "testserver"}
        await app({"type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1", "method": "PUT", "scheme": "http", "path": "/api/settings/shop", "raw_path": b"/api/settings/shop",
                   "query_string": b"", "root_path": "", "headers": [(k.lower().encode(), v.encode()) for k, v in head.items()], "client": ("127.0.0.1", 1), "server": ("testserver", 80)}, receive, send)
    asyncio.run(call())
    assert 200 in seen and "saved" in seen[:seen.index(200)], seen


def test_every_route_ends_its_database_work_before_the_answer():
    """Import Depends from src/api/deps.py, never from fastapi."""
    def late(d):
        for x in d.dependencies:
            if inspect.isgeneratorfunction(x.call) and x.scope != "function":
                yield x.call.__name__
            yield from late(x)
    routes = [y for x in app.routes for y in (x.original_router.routes if hasattr(x, "original_router") else [x]) if hasattr(y, "dependant")]
    assert len(routes) > 400
    assert not {(y.path, n) for y in routes for n in late(y.dependant)}
