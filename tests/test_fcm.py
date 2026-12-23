"""The Firebase Cloud Messaging sender: its access-token request, the message it sends, and how failures read."""
import json

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from src import fcm

KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
PEM = KEY.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()).decode()
ACCT = {"project_id": "laris-test", "client_email": "push@laris-test.iam.gserviceaccount.com", "private_key": PEM, "token_uri": "https://evil.example/token"}


class Resp:
    def __init__(self, status=200, body=None):
        self.status_code, self._b = status, body or {}
        self.text = json.dumps(self._b)

    def json(self):
        return self._b

    def raise_for_status(self):
        pass


@pytest.fixture(autouse=True)
def account(monkeypatch):
    monkeypatch.setenv("FIREBASE_SERVICE_ACCOUNT", json.dumps(ACCT))
    fcm._access.update(token="", until=0.0)


def test_off_without_an_account(monkeypatch):
    monkeypatch.delenv("FIREBASE_SERVICE_ACCOUNT")
    assert fcm.enabled() is False and fcm.send("t" * 30, "a", "b") == "failed"


def test_it_asks_google_for_a_token_then_sends(monkeypatch):
    calls = []

    def post(url, **kw):
        calls.append((url, kw))
        return Resp(200, {"access_token": "ya29.t", "expires_in": 3600}) if "oauth2" in url else Resp(200, {"name": "m"})
    monkeypatch.setattr(fcm.httpx, "post", post)
    assert fcm.send("t" * 30, "LARIS", "A sign-in is waiting.", {"kind": "signin"}) == "sent"
    assert fcm.send("u" * 30, "LARIS", "again") == "sent"
    token_calls = [c for c in calls if "oauth2" in c[0]]
    assert len(token_calls) == 1, "the access token is kept"
    assert token_calls[0][0] == "https://oauth2.googleapis.com/token", "the token address in the key file is never used"
    sends = [c for c in calls if "fcm.googleapis.com" in c[0]]
    assert sends[0][0] == "https://fcm.googleapis.com/v1/projects/laris-test/messages:send"
    assert sends[0][1]["headers"]["Authorization"] == "Bearer ya29.t"
    assert sends[0][1]["json"]["message"]["data"] == {"kind": "signin"}


@pytest.mark.parametrize("status,text,expect", [(404, "", "gone"), (410, "", "gone"), (400, "INVALID_ARGUMENT bad registration token", "gone"), (500, "", "failed"), (403, "", "failed")])
def test_failures_are_named_and_never_raise(monkeypatch, status, text, expect):
    def post(url, **kw):
        if "oauth2" in url:
            return Resp(200, {"access_token": "a", "expires_in": 3600})
        r = Resp(status)
        r.text = text
        return r
    monkeypatch.setattr(fcm.httpx, "post", post)
    assert fcm.send("t" * 30, "a", "b") == expect


def test_a_network_error_is_a_failed_push_not_an_exception(monkeypatch):
    def boom(*a, **k):
        raise OSError("down")
    monkeypatch.setattr(fcm.httpx, "post", boom)
    assert fcm.send("t" * 30, "a", "b") == "failed"
