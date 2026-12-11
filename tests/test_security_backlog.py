"""One small check per item of the security and reliability backlog (docs/IMPROVEMENTS.md)."""
import threading
import time
from concurrent.futures import ThreadPoolExecutor

from src import auth


def peak_concurrency(fn, calls=6):
    """-> (wrapped stand-in that records how many ran at once, [peak])."""
    lock, now, peak = threading.Lock(), [0], [0]

    def fake(*a, **k):
        with lock:
            now[0] += 1
            peak[0] = max(peak[0], now[0])
        time.sleep(0.05)
        with lock:
            now[0] -= 1
        return fn()
    return fake, peak


def test_at_most_two_scrypt_runs_at_once(monkeypatch):
    fake, peak = peak_concurrency(lambda: b"x" * 32)
    monkeypatch.setattr(auth.hashlib, "scrypt", fake)
    with ThreadPoolExecutor(6) as ex:
        list(ex.map(auth.hash_password, ["a long password"] * 6))
    assert peak[0] == 2
