"""Lists every English string the desktop draws (the first of each (en, ms) pair, the second of each label triple), and fills in the
Chinese where the web app already has the same English text. Usage: python tools/zh_extract.py > zh_todo.json"""
import json, pathlib, re, sys

LIT = r'"((?:[^"\\]|\\.)*)"'
PAIR, TRIPLE = re.compile(r'\(\s*' + LIT + r'\s*,\s*' + LIT + r'\s*\)'), re.compile(r'\(\s*' + LIT + r'\s*,\s*' + LIT + r'\s*,\s*' + LIT + r'\s*\)')
ROOT = pathlib.Path(__file__).resolve().parent.parent


def decode(s: str) -> str:
    return re.sub(r'\\(n|t|"|\\|\')', lambda m: {"n": "\n", "t": "\t"}.get(m.group(1), m.group(1)), s)


def english():
    out = set()
    for f in sorted((ROOT / "src").glob("*.rs")):
        text = f.read_text(encoding="utf8")
        text = text[: text.index("#[cfg(test)]")] if "#[cfg(test)]" in text else text
        for m in TRIPLE.finditer(text):
            if re.fullmatch(r"[a-z_0-9]+", m.group(1)):
                out.add(decode(m.group(2)))
        for m in PAIR.finditer(text):
            en, ms = decode(m.group(1)), decode(m.group(2))
            if en != ms or len(en) > 3:
                out.add(en)
    return sorted(x for x in out if re.search(r"[A-Za-z]", x))


def web_pairs():
    pairs = {}
    for f in (ROOT.parent / "web" / "src").rglob("*.ts*"):
        text = f.read_text(encoding="utf8", errors="ignore")
        for m in re.finditer(r"en: '((?:[^'\\]|\\.)*)'.{0,400}?zh: '((?:[^'\\]|\\.)*)'", text, re.S):
            en, zh = m.group(1).replace("\\'", "'"), m.group(2).replace("\\'", "'")
            if "{0}" not in en and "\n" not in en:
                pairs.setdefault(en, zh)
    return pairs


if __name__ == "__main__":
    en, web = english(), web_pairs()
    have = {e: web[e] for e in en if e in web}
    json.dump({"matched": have, "todo": [e for e in en if e not in web]}, sys.stdout, ensure_ascii=False, indent=1)
    print(f"{len(en)} strings, {len(have)} already in the web app, {len(en) - len(have)} to translate", file=sys.stderr)
