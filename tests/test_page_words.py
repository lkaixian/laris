"""The public download pages in Malay, Chinese and Tamil (src/page_words.py): no piece of text without a line in src/page_words.tsv."""
import re

import pytest

from src import download_notify, downloadpage as d, page_words as w

APP = {"version": "2026.4.1", "size": 30_000_000, "sha256": "b" * 64, "name": "x.apk"}
FILES = {"version": "2026.3.4-beta", "prerelease": True, "files": [{"name": n, "size": 9_000_000, "sha256": "a" * 64} for n in (
    "LARIS-Desktop-Setup.exe", "LARIS-Desktop.exe", "laris-desktop-linux.tar.gz", "SHA256SUMS.txt")]}


@pytest.fixture
def pages(monkeypatch):
    monkeypatch.setattr(download_notify, "on", lambda: True)
    monkeypatch.setattr(d, "android_url", lambda m: "/download/android/x.apk")
    out = []
    for files in (FILES, None):
        monkeypatch.setattr(d, "manifest", lambda f=files: f)
        for app in (APP, None):
            monkeypatch.setattr(d, "android", lambda a=app: a)
            rels = None if files else []
            out += [d.render(rels, o) for o in ("windows", "linux", "mac", "phone", "other")]
            out += [d.render(rels, "mac", bad="That does not look like an email address. Check it and try again."), d.render(rels, "mac", bad="Too many tries. Wait an hour, then try again."),
                    d.render(rels, "mac", note="Almost done: open the email we just sent and press the button in it. Nothing there after a few minutes? Look in spam.")]
            out += [d.android_page(o, "https://larisniaga.com/download/android", True) for o in ("phone", "other")]
    return out


def test_every_text_of_the_download_pages_has_three_translations(pages):
    missing = set()
    for p in pages:
        for lang in ("ms", "zh", "ta"):
            w.say(p, lang, missing)
    assert not missing, sorted(missing)
    for line in w.Path(w.__file__).with_name("page_words.tsv").read_text(encoding="utf-8").splitlines():
        cells = line.split("\t")
        assert len(cells) == 4 and all(cells) and len({c.count("{}") for c in cells}) == 1 and "<" not in line, line


def test_the_links_and_commands_stay_and_a_chosen_language_is_kept(pages):
    links = lambda h: sorted(re.findall(r'href="([^"?]*)', h))  # noqa: E731
    for p in pages:
        assert links(w.say(p, "zh")) == links(w.say(p, "en")) and p.count("<") == w.say(p, "ta").count("<") - w.say("<main id=\"main\">", "ta").count("<") + 1
    linux = w.say(d.render([], "mac"), "ms", chosen=True, os_="mac")
    assert '<html lang="ms">' in linux and "/download?lang=ms&amp;os=linux" in linux and 'action="/download/notify?lang=ms"' in linux and 'href="?os=mac&amp;lang=zh"' in linux
    assert "Muat turun" in linux and "2026.3.4.BETA" in w.say(pages[0], "zh")
