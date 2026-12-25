"""scripts/overview.py: what the Overview page of an own server says."""
import sys
from pathlib import Path

from support.fixtures import env, pg_url  # noqa: F401

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import overview  # noqa: E402

BASE = {"enforced": True, "status": "active", "plan": "enterprise", "custom": None, "seats": 50, "seats_used": 3, "expires_at": "2028-01-03T00:00:00+00:00", "days_left": 739}


def test_the_licence_in_words():
    assert overview.licence(BASE) == ("ok", "Enterprise, until 3 Jan 2028, 739 days left. 3 of 50 people.")
    assert overview.licence({**BASE, "expires_at": None, "custom": {"name": "SPARK"}})[1] == "SPARK, with no end date. 3 of 50 people."
    assert overview.licence({**BASE, "status": "expiring"})[0] == "warn"
    for s in "expired", "invalid", "check_required", "clock_unverified":
        level, text = overview.licence({**BASE, "status": s})
        assert level == "bad" and "changes are paused" in text
    level, text = overview.licence({**BASE, "status": "missing", "plan": None, "seats": None})
    assert level == "warn" and "paste the key" in text


def test_facts_from_the_database(env, tmp_path, monkeypatch):
    monkeypatch.setenv("BACKUP_DIR", str(tmp_path))
    rows = overview.rows()
    names = {r["name"]: r for r in rows}
    assert names["Database"]["text"].split()[1].startswith(("MB", "GB")) and any(n.startswith("Licence") for n in names)
    assert names["Backups"]["level"] == "bad" and names["Backups"]["go"] == "Backups"
    assert all(set(r) == {"level", "name", "text", "go"} for r in rows)
