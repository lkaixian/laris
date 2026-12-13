"""Sector packs: short lists of checks a business can aim at for one JS-SEZ buyer sector (config/sector_packs.yaml).
The loader refuses any check without a filled source (a reference and a retrieved date): a check nobody can trace is not shipped.
Evaluation is fixed rules over stored rows. No model is called. Document types match the CHECK on permits.doc_type (db/migrations/0023)."""
from datetime import date
from pathlib import Path

import re

import yaml

from . import readiness

PATH = Path(__file__).resolve().parent.parent / "config" / "sector_packs.yaml"
DOC_TYPES = ("ssm_certificate", "sst_registration", "bank_letter", "insurance", "iso_certificate", "safety_certificate", "other")
MAX_TARGETS = 3
ID = re.compile(r"[a-z_]{1,40}")  # the same rule as the CHECK on pack_answers, so a pack the loader accepts can always be stored
READINESS_KEYS = ("sst", "einvoice", "quote_speed", "on_time", "chain", "terms", "pdpa", "waste", "esg", "sgd")


class PackError(ValueError):
    pass


def _bi(x, where):
    if not isinstance(x, dict) or not str(x.get("en") or "").strip() or not str(x.get("ms") or "").strip():
        raise PackError(f"{where}: needs a non-empty en and ms")
    return {"en": str(x["en"]).strip(), "ms": str(x["ms"]).strip()}


def parse(text: str) -> dict[str, dict]:
    """Validate the YAML and return {pack id: pack}. Raises PackError on the first problem."""
    doc = yaml.safe_load(text) or {}
    packs: dict[str, dict] = {}
    for p in doc.get("packs") or []:
        pid = str(p.get("id") or "")
        if not ID.fullmatch(pid) or pid in packs:
            raise PackError(f"pack id {pid!r} is missing, not lower-case letters and underscores, or repeated")
        checks, seen = [], set()
        for c in p.get("checks") or []:
            k, where = str(c.get("key") or ""), f"{pid}.{c.get('key')}"
            if not ID.fullmatch(k) or k in seen:
                raise PackError(f"{where}: key missing or repeated")
            seen.add(k)
            src = c.get("source") or {}
            if not str(src.get("ref") or "").strip() or not isinstance(src.get("retrieved"), date):
                raise PackError(f"{where}: a check needs a source with a ref and a retrieved date")
            ev = c.get("eval") or {}
            kind = ev.get("kind")
            if kind == "readiness" and ev.get("key") not in READINESS_KEYS or kind == "document" and ev.get("type") not in DOC_TYPES or kind not in ("readiness", "document", "declared"):
                raise PackError(f"{where}: unknown eval {ev}")
            checks.append({"key": k, "label": _bi(c.get("label"), where + ".label"), "why": _bi(c.get("why"), where + ".why"), "eval": ev,
                           "source": {"ref": str(src["ref"]).strip(), "retrieved": str(src["retrieved"])}})
        if not checks:
            raise PackError(f"{pid}: no checks")
        packs[pid] = {"id": pid, "name": _bi(p.get("name"), pid + ".name"), "sector": _bi(p.get("sector"), pid + ".sector"), "checks": checks}
    return packs


_cache: dict[str, dict] | None = None


def packs() -> dict[str, dict]:
    global _cache
    if _cache is None:
        _cache = parse(PATH.read_text(encoding="utf-8"))
    return _cache


def evaluate(pack: dict, report: dict, docs: list[dict], answers: dict[str, dict], today: date) -> dict:
    """One pack against the readiness report (readiness.checks()), the documents on file and the owner's yes/no answers {check key: {answer, answered_at}}.
    A check that does not apply yet (state info) is left out of the count, as in readiness."""
    by = {x["key"]: x for x in report["checks"]}
    out = []
    for c in pack["checks"]:
        e = c["eval"]
        if e["kind"] == "readiness":
            st = by[e["key"]]["state"]
        elif e["kind"] == "document":
            st = "ok" if any(d["doc_type"] == e["type"] and (d["expires_on"] is None or d["expires_on"] >= today) for d in docs) else "todo"
        else:
            a = answers.get(c["key"])
            st = "ok" if a and a["answer"] else "todo"
        out.append({"key": c["key"], "label": c["label"], "why": c["why"], "source": c["source"], "kind": e["kind"], "state": st, "ref": e.get("key") or e.get("type"),
                    "answered_at": (answers.get(c["key"]) or {}).get("answered_at") if e["kind"] == "declared" else None,
                    "answer": (answers.get(c["key"]) or {}).get("answer") if e["kind"] == "declared" else None})
    counted = [x for x in out if x["state"] != "info"]
    return {"id": pack["id"], "name": pack["name"], "sector": pack["sector"], "done": sum(x["state"] == "ok" for x in counted), "total": len(counted), "checks": out}


def evaluate_targets(c, tenant_id, today: date, f: dict | None = None) -> list[dict]:
    """The packs the business chose, evaluated against its own records."""
    targets = c.execute("select target_sectors from tenants where id=%s", (tenant_id,)).fetchone()["target_sectors"]
    known = packs()
    chosen = [known[t] for t in targets if t in known]
    if not chosen:
        return []
    report = readiness.checks(f or readiness.facts(c, tenant_id, today))
    docs = [{"doc_type": x["doc_type"], "expires_on": x["expires_on"]} for x in c.execute("select doc_type, expires_on from permits where tenant_id=%s", (tenant_id,))]
    ans: dict[str, dict] = {}
    for x in c.execute("select pack_id, check_key, answer, answered_at from pack_answers where tenant_id=%s", (tenant_id,)):
        ans.setdefault(x["pack_id"], {})[x["check_key"]] = {"answer": x["answer"], "answered_at": x["answered_at"].isoformat(timespec="seconds")}
    return [evaluate(p, report, docs, ans.get(p["id"], {}), today) for p in chosen]
