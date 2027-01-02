"""The public download pages in Malay, Chinese and Tamil: every piece of text between two tags is looked up in src/page_words.tsv (en, ms, zh, ta).
{} in a line stands for anything (a version, a size). tests/test_page_words.py renders the pages and fails when a piece has no line."""
import re
from functools import lru_cache
from pathlib import Path

LANGS = {"en": "English", "ms": "Bahasa Melayu", "zh": "中文", "ta": "தமிழ்"}
SKIP = re.compile(r"(<(style|script|code|svg)\b.*?</\2>)", re.S)
PIECE = re.compile(r'(?:^|(?<=>))[^<>]+(?=<|$)|(?<=aria-label=")[^"]+(?=")|(?<=alt=")[^"]+(?=")')
SAME = re.compile(r"[\W\d_]*|LARIS|Windows|Linux|macOS|Mac|Android|GitHub|, [\d.]+ MB")


@lru_cache(1)
def _table() -> tuple[dict, list]:
    rows = [x.split("\t") for x in Path(__file__).with_name("page_words.tsv").read_text(encoding="utf-8").splitlines() if x]
    exact = {r[0]: dict(zip(LANGS, r)) for r in rows}
    return exact, [(re.compile(re.escape(k).replace(r"\{\}", "(.+?)")), v) for k, v in exact.items() if "{}" in k]


def _piece(text: str, lang: str, missing: set | None = None) -> str:
    core = " ".join(text.split())
    if not core or SAME.fullmatch(core) or core in LANGS.values():
        return text
    exact, loose = _table()
    if core in exact:
        new = exact[core][lang]
    else:
        m, v = next(((m, v) for rx, v in loose if (m := rx.fullmatch(core))), (None, None))
        if not m:
            if missing is not None:
                missing.add(core)
            return text
        new = v[lang].format(*m.groups())
    lead, tail = text[:len(text) - len(text.lstrip())], text[len(text.rstrip()):]
    return ("" if lang == "zh" else lead) + new + ("" if lang == "zh" else tail)


def pick(request) -> str:
    """?lang= first, then the browser's own first choice."""
    asked = request.query_params.get("lang", "")
    return asked if asked in LANGS else next((x for x in LANGS if request.headers.get("accept-language", "").lower().startswith(x)), "en")


def say(html: str, lang: str, missing: set | None = None, chosen: bool = False, os_: str = "") -> str:
    """The page in that language, with the languages to choose from at its top. `chosen`: by hand, so the links and forms between these pages keep it."""
    keep = f"os={os_}&amp;" if os_ else ""
    if chosen:
        html = re.sub(r'(href|action)="(/download(?:/android|/notify)?)(?:\?([^"]*))?"', lambda m: f'{m[1]}="{m[2]}?lang={lang}{"&amp;" + m[3] if m[3] else ""}"', html)
    choose = '<p class="meta">' + " · ".join(f"<b>{n}</b>" if k == lang else f'<a href="?{keep}lang={k}" hreflang="{k}" lang="{k}">{n}</a>' for k, n in LANGS.items()) + "</p>"
    html = html.replace('<main id="main">', '<main id="main">' + choose, 1)
    if lang == "en":
        return html
    parts = SKIP.split(html)  # text, skipped part, its tag, text, ...
    return "".join(PIECE.sub(lambda m: _piece(m[0], lang, missing), x) if i % 3 == 0 else x if i % 3 == 1 else "" for i, x in enumerate(parts)).replace('<html lang="en">', f'<html lang="{lang}">', 1)
