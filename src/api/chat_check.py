"""JS-SEZ readiness check inside the customer Telegram bot, no account needed. /ready (English) or /siap (Malay), or the button on the /start
keyboard, starts ten yes / no / not-sure questions and one optional district question. Scored by fixed rules, no model: yes = 1, anything else 0.
Answers in progress live in this process only (30 minutes); a finished check is stored with no name, number or chat id."""
import re
import time

from psycopg.types.json import Jsonb

from .. import mailer
from ..flags import on
from .bot_text import CHECK, Reply

# question order: the nine record-based checks of src/readiness.py, then the vendor documents
KEYS = ("sst", "einvoice", "quote_speed", "on_time", "chain", "terms", "pdpa", "waste", "sgd", "docs")
# which gaps are named first: what stops a buyer registering you, then tax and paperwork, then speed and the rest
GAPS = ("docs", "sst", "einvoice", "chain", "terms", "on_time", "quote_speed", "pdpa", "sgd", "waste")
SHOWN = 3
DISTRICTS = ("johor_bahru", "kulai", "pontian", "kota_tinggi", "batu_pahat", "muar", "other")
START = re.compile(r"\s*/(siap|ready)(@\w+)?\s*$", re.I)
SITE = "https://larisniaga.com"  # used when APP_PUBLIC_URL is not set
TTL, CAP = 1800, 1000
# ponytail: per process like availability._LAST (run.sh forces 1 worker); a restart drops the checks in progress, move to a table if we scale out
_S = {}  # (tenant, bot token, chat) -> {"lang", "answers", "t", "last"}


def score(answers: dict) -> tuple[int, list[str]]:
    """-> (yes count, the gaps to name first). A gap is any answer but yes, in GAPS order."""
    return sum(answers.get(k) == "yes" for k in KEYS), [k for k in GAPS if answers.get(k) != "yes"][:SHOWN]


def _plain(words: str) -> str:
    """A button's words without the icon in front: typed answers count, and so do buttons that were sent before they had icons."""
    return re.sub(r"^[\W_]+", "", words).strip().casefold()


def _key(tid, m):
    return str(tid), m.to or "", m.sender


def _session(k):
    s = _S.get(k)
    if s and time.monotonic() - s["t"] > TTL:
        del _S[k]
        return None
    return s


def _start_lang(text: str) -> str | None:
    if c := START.match(text):
        return "ms" if c.group(1).lower() == "siap" else "en"
    t = _plain(text)
    return next((lang for lang, c in CHECK.items() if t == _plain(c["button"])), None)


def wants(tid, m) -> bool:
    """Is this message part of a check (a start, or an answer while one runs)? Such messages get the check's own rate limit."""
    return on("CHATCHECK") and (bool(m.text and not m.media_kind and _start_lang(m.text)) or _session(_key(tid, m)) is not None)


def drop(tid, m) -> str | None:
    """/forget: discard the unfinished answers. -> the check's language when one was running."""
    s = _S.pop(_key(tid, m), None)
    return s["lang"] if s else None


def _kb(rows) -> dict:
    return {"keyboard": [[{"text": t} for t in row] for row in rows], "resize_keyboard": True}


def _ask(lang, i, before="") -> Reply:
    c = CHECK[lang]
    out = Reply(f"{before}{c['n'].format(n=i + 1, total=len(KEYS))}\n\n{c['q_' + KEYS[i]]}")
    out.markup = _kb([[c["yes"], c["no"]], [c["unsure"]]])
    return out


def _ask_district(lang, before="") -> Reply:
    c = CHECK[lang]
    out = Reply(before + c["district"])
    names = [c["d_" + d] for d in DISTRICTS] + [c["skip"]]
    out.markup = _kb([names[i:i + 2] for i in range(0, len(names), 2)])
    return out


def _finish(conn, tid, m, s, district) -> Reply:
    total, gaps = score(s["answers"])
    conn.execute("insert into chat_readiness_checks(tenant_id, bot_id, lang, answers, score, district) values (%s, %s, %s, %s, %s, %s)",
                 (tid, m.bot_id, s["lang"], Jsonb(s["answers"]), total, district))
    c = CHECK[s["lang"]]
    parts = [c["score"].format(score=total, total=len(KEYS))]
    parts.append("\n".join([c["gaps"]] + [f"{n}. {c['fix_' + g]}" for n, g in enumerate(gaps, 1)]) if gaps else c["none"])
    parts.append(c["signup"].format(url=f"{mailer.base_url() or SITE}/?src=chatcheck#/register"))
    out = Reply("\n\n".join(parts))
    out.markup = {"remove_keyboard": True}
    return out


def step(conn, tid, m) -> Reply | str | None:
    """The check's answer to this message, "" for a provider retry (nothing to send), or None when the message is not part of a check."""
    if not on("CHATCHECK"):
        return None
    k = _key(tid, m)
    if m.text and not m.media_kind and (lang := _start_lang(m.text)):  # starting again mid-check begins from question 1
        if k not in _S and len(_S) >= CAP:
            _S.pop(next(iter(_S)))
        _S[k] = {"lang": lang, "answers": {}, "t": time.monotonic(), "last": m.external_id}
        return _ask(lang, 0, CHECK[lang]["intro"] + "\n\n")
    if (s := _session(k)) is None:
        return None
    if s["last"] == m.external_id:
        return ""
    if m.media_kind or not m.text:  # a voice note or photo is no answer: leave the check, let the normal bot handle it
        del _S[k]
        return None
    s["last"] = m.external_id  # the 30 minutes run from the last valid answer, so a customer who types something else is never held
    c, word, i = CHECK[s["lang"]], _plain(m.text), len(s["answers"])
    if i < len(KEYS):  # only the three buttons of this check's language count; anything else asks the same question again
        v = {_plain(c["yes"]): "yes", _plain(c["no"]): "no", _plain(c["unsure"]): "not_sure"}.get(word)
        if v is None:
            return _ask(s["lang"], i, c["tap"] + "\n\n")
        s["answers"][KEYS[i]], s["t"] = v, time.monotonic()
        return _ask(s["lang"], i + 1) if i + 1 < len(KEYS) else _ask_district(s["lang"])
    pick = {_plain(c["d_" + d]): d for d in DISTRICTS} | {_plain(c["skip"]): None}
    if word not in pick:
        return _ask_district(s["lang"], c["tap_district"] + "\n\n")
    del _S[k]  # (a valid district also ends the check)
    return _finish(conn, tid, m, s, pick[word])
