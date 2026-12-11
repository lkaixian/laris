"""The customer bot's fixed texts: Chinese and Tamil exist, the language follows the customer's script, and every text keeps its placeholders."""
import re
from src.api.bot_text import NO_ROW, T, _lang

AUTO = {**NO_ROW, "language": "auto"}


def test_language_follows_the_script_the_customer_writes_in():
    assert _lang(AUTO, "我要两张横幅") == "zh"
    assert _lang(AUTO, "எனக்கு இரண்டு பதாகைகள் வேண்டும்") == "ta"
    assert _lang(AUTO, "nak 2 banner, berapa harga?") == "ms"
    assert _lang(AUTO, "2 banners please") == "en" and _lang(AUTO, None) == "en"
    assert _lang({**AUTO, "language": "ms"}, "我要") == "ms"  # the owner's choice wins over the customer's script


def test_every_language_has_every_text_with_the_same_placeholders():
    fields = lambda s: sorted(re.findall(r"{(\w+)}", s))
    for lang in ("ms", "zh", "ta"):
        assert set(T[lang]) == set(T["en"]), lang
        for key, text in T[lang].items():
            assert fields(text) == fields(T["en"][key]), (lang, key)
    assert "4 x 2 ft" in T["zh"]["ask_info"] and "4 x 2 ft" in T["ta"]["ask_info"]
    assert T["zh"]["notice"] == T["en"]["notice"]  # the privacy notice is not machine-translated; it goes out in English and Malay
