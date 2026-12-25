"""Error messages in the reader's language. The words live in error_words.tsv, keyed by the English text; {} stands for a value.
A message that is not in the list stays in English (so does everything in Tamil, which the list does not have yet)."""
import csv
import re
from functools import cache
from pathlib import Path


@cache
def _table():
    with open(Path(__file__).with_name("error_words.tsv"), encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE))
    whole = {r["en"]: r for r in rows}
    shapes = [(re.compile(re.escape(r["en"]).replace(r"\{\}", "(.+?)"), re.S), r) for r in rows if "{}" in r["en"]]
    shapes.sort(key=lambda s: -len(s[1]["en"].replace("{}", "")))  # the most exact shape first
    return whole, shapes


def say(text: str, lang: str) -> str:
    if lang not in ("ms", "zh") or not text:
        return text
    whole, shapes = _table()
    if text in whole:
        return whole[text][lang]
    if len(text) > 600:
        return text
    fits = [(m.groups(), r) for shape, r in shapes if (m := shape.fullmatch(text))]
    fits.sort(key=lambda f: any("; " in v for v in f[0]))  # a value that swallows a second sentence is the last choice
    if fits and not any("; " in v for v in fits[0][0]):
        return fits[0][1][lang].format(*(say(v, lang) for v in fits[0][0]))
    a, two, b = text.partition("; ")
    if two and say(a, lang) != a and say(b, lang) != b:  # several problems in one message
        return f"{say(a, lang)}; {say(b, lang)}"
    if fits:
        return fits[0][1][lang].format(*(say(v, lang) for v in fits[0][0]))
    a, two, b = text.partition(": ")
    return f"{say(a, lang)}: {say(b, lang)}" if two and say(b, lang) != b else text  # "field: what is wrong"
