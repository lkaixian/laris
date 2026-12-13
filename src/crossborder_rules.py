"""Rule cards (config/crossborder_rules.yaml): every legal or tax statement the import guide shows. Data, not code, so a person can verify and correct them.
A card is VERIFIED only with a person's initials and the date they read the official source; anything else is TO VERIFY. Cards older than the limit say so."""
from datetime import date
from functools import lru_cache
from pathlib import Path

import yaml

from . import pipeline

FILE = Path(__file__).resolve().parent.parent / "config" / "crossborder_rules.yaml"
FOOTER = {"en": "Guidance, not legal or tax advice. Confirm with Royal Malaysian Customs, LHDN or a licensed customs agent.",
          "ms": "Panduan, bukan nasihat undang-undang atau cukai. Sahkan dengan Jabatan Kastam Diraja Malaysia, LHDN atau ejen kastam berlesen."}
STALE = {"en": "Check this is still current", "ms": "Semak ia masih terkini"}


@lru_cache(maxsize=1)
def _load() -> dict:
    return yaml.safe_load(FILE.read_text(encoding="utf-8"))


def params() -> dict:
    return _load()["params"]


def card(cid: str, today: date | None = None) -> dict:
    """One card as the API shows it. status is VERIFIED only when verified_by and last_checked are both present."""
    c = _load()["cards"][cid]
    today = today or pipeline.today_my()
    ok = c.get("status") == "VERIFIED" and c.get("verified_by") and c.get("last_checked")
    seen = c.get("last_checked") or c.get("drafted_on") or params()["drafted_on"]
    stale = (today - seen).days > params()["stale_after_days"]
    return {"id": cid, "jurisdiction": c["jurisdiction"], "authority": c["authority"], "source_url": c["source_url"], "text": {k: c[k] for k in ("en", "ms", "zh") if k in c},
            "status": "VERIFIED" if ok else "TO VERIFY", "verified_by": c.get("verified_by") if ok else None, "last_checked": c.get("last_checked") if ok else None,
            "stale": bool(stale), "stale_note": STALE if stale else None}


def all_cards(today: date | None = None) -> list[dict]:
    return [card(k, today) for k in _load()["cards"]]
