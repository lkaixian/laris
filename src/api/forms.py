"""Builder forms (docs/FORMS.md): the owner's forms and their answers, and the public page /f/<slug>. The page is plain HTML from the
server with no script; the preview and a refused answer are drawn by the same function."""
import csv
import html
import io
import json
import re
import secrets
import time
import unicodedata
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Annotated, Literal
from uuid import UUID, uuid4

import anyio
from fastapi import APIRouter, File, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, Response
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font
from openpyxl.utils import get_column_letter
from psycopg.types.json import Jsonb
from pydantic import AfterValidator, BaseModel, Field, ValidationError, model_validator
from reportlab.lib.units import mm
from starlette.exceptions import HTTPException

from .. import auth, db, duitnow, form_file, mailer, ocr, push, quote_pdf, shop_design, watch
from .. import license as lic
from ..email_layout import contrast
from ..errors import ApiError
from ..pipeline import MAX_QTY
from ..safe import safe
from . import inbox, same_person, storage
from ..site_doc import Colour
from .customer import SHOP_ITEMS, SHOWN
from .deps import Ctx, Depends, audit, hit, read_ctx, reply, require_owner, require_perm, write_ctx

r = APIRouter()
BUILDER = Path(__file__).resolve().parents[2] / "web" / "dist" / "builder.html"
MAX_FORMS, MAX_PICTURES, MAX_PICTURE, PICTURE_SIDE, MAX_STORED = 50, 3, 5_000_000, 1600, 1_000_000
DECODING = anyio.CapacityLimiter(2)  # answers with pictures at once: a picture made to be large would otherwise use up the memory of the whole server
MAX_VERSIONS = 50  # save points of one form
MAX_CARDS = 24  # products shown as cards with their picture; more than this is a list to choose from
MAX_BODY = MAX_PICTURES * MAX_PICTURE + 200_000  # app.py refuses a bigger body before it is parsed
SLUG = re.compile(r"[a-z0-9]{12,32}")
NUMBER = re.compile(r"-?(\d{1,12}(\.\d{0,6})?|\.\d{1,6})")
UNITS = ("mm", "cm", "m", "in", "ft")
LANGS = ("en", "ms", "zh", "ta")

# A form may not ask for these (English, Malay, Chinese, Tamil). re.A: a Chinese character next to "PIN" or "CVV" still ends the word.
_NOT_A_BADGE = r"(?!\s*(badge|button|back|size|location|design))"
SECRET = re.compile("|".join((
    r"pass[\s_-]*(word|code)", r"\botp\b", r"\btac\b(?![\s-]*toe)", r"\bcvv2?\b", r"\bcvc2?\b", r"one[\s_-]*time[\s_-]*(pass|code|pin\b)", r"(verification|security)[\s_-]*code",
    r"(your|my|atm|bank|tac|secret|security|account|card)[\s-]*pin\b" + _NOT_A_BADGE, r"\bpin[\s-]*(code|number|no\b)", r"\d[\s-]*(digit|angka)[\s-]*pin\b",
    r"(enter|type|give|send|share|key in|fill in|provide|masukkan|taip|berikan|beri)\s+(your\s+|the\s+)?pin\b" + _NOT_A_BADGE,
    r"(credit|debit|atm|bank)\s*cards?\s*(number|num\b|no\b|#|details|info)",
    r"(?<!business )(?<!name )(?<!name)(?<!member )(?<!membership )(?<!loyalty )(?<!staff )(?<!id )(?<!ic )card\s*(number|num\b|no\.|#)(?!\s*of\b)",
    r"kata[\s-]*laluan", r"(nombor|no\.)\s*pin\b", r"\bpin\s*(anda|atm|bank|kad|rahsia)\b", r"kod\s*(pin|tac|otp|sekali[\s-]*guna|pengesahan|keselamatan|laluan|rahsia)",
    r"(nombor|no\.)\s*kad\s*(kredit|debit|atm|bank)",
    "密\\s*[码碼]", "验证码|驗證碼|动态码|動態碼|安全码|安全碼", "一次性(密|验证|驗證|代码|代碼|码|碼)", "pin\\s*[码碼]", "(输入|輸入|您的|你的)\\s*pin",
    "(信用卡|借记卡|借記卡|银行卡|銀行卡|提款卡|储蓄卡|儲蓄卡)的?\\s*(号|號)", "(?<![员員片])卡[号號]",
    "கடவுச்\\s*சொல்|கடவுக்\\s*குறியீ|ஒருமுறை\\s*(கடவு|குறியீ)", "(சரிபார்ப்புக்|பாதுகாப்புக்|ரகசியக்)\\s*குறியீ", "(?<![\u0b80-\u0bff])பின்\\s*(எண்|நம்பர்)",
    "(கடன்|பற்று|வங்கி|ஏடிஎம்)\\s*அட்டை\\s*(எண்|நம்பர்)",
)), re.I | re.A)


# ---------- what a form is ----------
def _text(s: str) -> str:
    """No control characters but new lines, and nothing the database cannot keep."""
    return "".join(ch for ch in s if ch == "\n" or (ch >= " " and not "\ud800" <= ch <= "\udfff"))


Long = Annotated[str, AfterValidator(_text)]
Line = Annotated[str, AfterValidator(lambda s: _text(s).replace("\n", " "))]


class Question(BaseModel, extra="forbid"):
    id: str = Field(default_factory=lambda: secrets.token_hex(3), pattern=r"^[a-z0-9]{4,12}$")  # a form written by hand or by an AI tool may leave it out
    type: Literal["short", "long", "choice", "choices", "date", "number", "size", "product", "photo"]
    label: Line = Field("", max_length=200)
    help: Long = Field("", max_length=300)
    required: bool = False
    options: list[Annotated[Line, Field(max_length=100)]] = Field(default_factory=list, max_length=30)
    # what an answer must look like; each only where it makes sense
    check: Literal["", "digits", "email", "phone", "link"] = ""  # short
    must: list[Annotated[Line, Field(max_length=50)]] = Field(default_factory=list, max_length=20)  # short and long: one of these words in it (an email address: at its end)
    min: float | None = Field(None, ge=-1e9, le=1e9)  # number
    max: float | None = Field(None, ge=-1e9, le=1e9)
    many: bool = False  # product: every product and size with a box for how many, instead of choosing one. A quote is made from it without anybody reading text

    @model_validator(mode="after")
    def only_its_own(self):
        if self.type not in ("choice", "choices"):
            self.options = []
        if self.type != "short":
            self.check = ""
        self.must = [x.strip() for x in self.must if x.strip()] if self.type in ("short", "long") and self.check != "phone" else []
        if self.type != "number":
            self.min = self.max = None
        self.many = self.many and self.type == "product"
        said = [x.strip() for x in self.options if x.strip()]
        if len(said) != len(set(said)):
            raise ValueError("the same choice is there twice")
        return self


class Draft(BaseModel, extra="forbid"):
    title: Line = Field("", max_length=120)
    intro: Long = Field("", max_length=1000)
    thanks: Long = Field("", max_length=1000)
    button: Line = Field("", max_length=40)
    lang: Literal["en", "ms", "zh", "ta"] = "en"
    accent: Colour = "#0b6b4a"
    design: str = Field("", max_length=20)  # an online shop design by its id, "shop" (whatever the shop looks like) or "" (plain)
    show_logo: bool = True
    to_enquiry: bool = True
    need: Literal["either", "phone", "email", "both"] = "either"  # what a visitor must give besides the name, when to_enquiry
    code: str = Field("60", pattern=r"^[0-9]{0,4}$")  # the country code already in every phone box; the visitor may change it
    questions: list[Question] = Field(default_factory=list, max_length=40)

    @model_validator(mode="after")
    def own_ids(self):
        if len({q.id for q in self.questions}) != len(self.questions):
            raise ValueError("two questions have the same id")
        if self.design not in ("", "shop", *(x["id"] for x in shop_design.DESIGNS)):
            raise ValueError("no such design")
        return self


def _plain_words(s: str) -> str:
    """Without the invisible characters and odd letter forms that hide a word."""
    return " ".join("".join(ch for ch in unicodedata.normalize("NFKC", s) if unicodedata.category(ch) != "Cf").split())


def asks_secret(q: Question) -> bool:
    said = [_plain_words(s) for s in (q.label, q.help, *q.options, *q.must)]
    return any(SECRET.search(s) for s in said) or bool(re.fullmatch(r"pin\W*", said[0], re.I))  # a choice "Pin" alone is a badge backing


def check_secret(d: Draft) -> None:
    if any(SECRET.search(_plain_words(s)) for s in (d.title, d.intro, d.thanks, d.button)):
        raise ApiError(422, "asks_secret", "A form may not ask for a password, PIN, one-time code or card number. Take it out of the title, introduction, thank-you text or button.")
    for n, q in enumerate(d.questions, 1):
        if asks_secret(q):
            raise ApiError(422, "asks_secret", f"Question {n}: a form may not ask for a password, PIN, one-time code or card number.")


def check_whole(d: Draft) -> None:
    """What a draft may leave unfinished and a published form may not."""
    if not d.questions and not d.to_enquiry:
        raise ApiError(422, "unfinished", "Add a question, or let the form ask for a name and contact.")
    for n, q in enumerate(d.questions, 1):
        if not q.label.strip():
            raise ApiError(422, "unfinished", f"Question {n}: write the question.")
        if q.type in ("choice", "choices") and not q.options:
            raise ApiError(422, "unfinished", f"Question {n}: add at least one choice.")
        if any(not x.strip() for x in q.options):
            raise ApiError(422, "unfinished", f"Question {n}: a choice is empty.")
        if q.min is not None and q.max is not None and q.min > q.max:
            raise ApiError(422, "unfinished", f"Question {n}: the smallest number is above the largest.")
    if sum(q.many for q in d.questions) > 1:  # each has a box for every product and size of the shop
        raise ApiError(422, "unfinished", "Only one question may ask how many of each product.")
    check_secret(d)


# ---------- the page ----------
WORDS = {  # en, ms, zh, ta
    "required": ("(required)", "(wajib)", "（必填）", "(கட்டாயம்)"),
    "send": ("Send", "Hantar", "发送", "அனுப்பு"),
    "choose": ("Choose", "Pilih", "请选择", "தேர்ந்தெடுக்கவும்"),
    "name": ("Name", "Nama", "姓名", "பெயர்"),
    "phone": ("Phone", "Telefon", "电话", "தொலைபேசி"),
    "email": ("Email", "E-mel", "电邮", "மின்னஞ்சல்"),
    "reach": ("Give a phone number or an email so we can reply.", "Beri nombor telefon atau e-mel supaya kami boleh membalas.", "请留下电话号码或电邮，方便我们回复。", "நாங்கள் பதிலளிக்கத் தொலைபேசி எண் அல்லது மின்னஞ்சல் தாருங்கள்."),
    "how_many": ("Type how many beside what you want. Leave the rest empty.", "Taip berapa banyak di sebelah apa yang anda mahu. Biarkan yang lain kosong.", "请在您要的产品旁填写数量，其余留空。", "நீங்கள் விரும்புவதன் அருகில் எத்தனை என்று தட்டச்சு செய்யவும். மற்றவற்றை வெறுமையாக விடவும்."),
    "e_qty": ("Type how many as a number, 0 or more.", "Taip jumlah sebagai nombor, 0 atau lebih.", "请用数字填写数量（0 或以上）。", "எத்தனை என்பதை 0 அல்லது அதற்கு மேற்பட்ட எண்ணாகத் தட்டச்சு செய்யவும்."),
    "e_gone": ("A product you chose is no longer offered. Please choose again.", "Produk yang anda pilih tidak lagi ditawarkan. Sila pilih semula.", "您选择的产品已不再提供，请重新选择。", "நீங்கள் தேர்ந்தெடுத்த பொருள் இனி வழங்கப்படுவதில்லை. மீண்டும் தேர்ந்தெடுக்கவும்."),
    "width": ("Width", "Lebar", "宽", "அகலம்"),
    "height": ("Height", "Tinggi", "高", "உயரம்"),
    "unit": ("Unit", "Unit", "单位", "அலகு"),
    "pictures": ("Up to 3 pictures (PNG, JPEG or WebP), 5 MB each.", "Sehingga 3 gambar (PNG, JPEG atau WebP), 5 MB setiap satu.", "最多 3 张图片（PNG、JPEG 或 WebP），每张 5 MB。", "அதிகபட்சம் 3 படங்கள் (PNG, JPEG அல்லது WebP), ஒவ்வொன்றும் 5 MB."),
    "npics": ("{} picture(s)", "{} gambar", "{} 张图片", "{} படங்கள்"),
    "question": ("Question", "Soalan", "问题", "கேள்வி"),
    "option": ("Choice", "Pilihan", "选项", "தேர்வு"),
    "empty": ("Leave this empty", "Biarkan kosong", "请留空", "இதை வெறுமையாக விடவும்"),
    "fix": ("Please correct these:", "Sila betulkan yang berikut:", "请更正以下内容：", "இவற்றைத் திருத்தவும்:"),
    "again": ("Choose your pictures again: they could not be kept.", "Pilih semula gambar anda: ia tidak dapat disimpan.", "请重新选择图片：图片无法保留。", "படங்களை மீண்டும் தேர்ந்தெடுக்கவும்: அவற்றை வைத்திருக்க முடியவில்லை."),
    "thanks": ("Thank you, your answer has been received.", "Terima kasih, jawapan anda telah diterima.", "谢谢，我们已收到您的回复。", "நன்றி, உங்கள் பதில் கிடைத்தது."),
    "report": ("Report this form", "Laporkan borang ini", "举报此表格", "இந்தப் படிவத்தைப் புகாரளி"),
    "busy": ("The form is busy today. Please contact the business directly.", "Borang ini sibuk hari ini. Sila hubungi perniagaan itu terus.", "此表格今天太繁忙，请直接联系商家。", "இந்தப் படிவம் இன்று நிறைந்துவிட்டது. நிறுவனத்தை நேரடியாகத் தொடர்புகொள்ளவும்."),
    "e_required": ("Fill this in.", "Isikan bahagian ini.", "请填写此项。", "இதை நிரப்பவும்."),
    "e_name": ("Type your name.", "Taip nama anda.", "请输入姓名。", "உங்கள் பெயரைத் தட்டச்சு செய்யவும்."),
    "e_phone": ("Check the phone number.", "Semak nombor telefon.", "请检查电话号码。", "தொலைபேசி எண்ணைச் சரிபார்க்கவும்."),
    "e_email": ("Check the email address.", "Semak alamat e-mel.", "请检查电邮地址。", "மின்னஞ்சல் முகவரியைச் சரிபார்க்கவும்."),
    "e_long": ("This is too long.", "Ini terlalu panjang.", "内容太长。", "இது மிக நீளம்."),
    "e_choice": ("Choose from the list.", "Pilih daripada senarai.", "请从列表中选择。", "பட்டியலிலிருந்து தேர்ந்தெடுக்கவும்."),
    "e_date": ("Give a real date.", "Beri tarikh yang betul.", "请输入有效日期。", "சரியான தேதியைத் தாருங்கள்."),
    "e_number": ("Type a number.", "Taip satu nombor.", "请输入数字。", "ஓர் எண்ணைத் தட்டச்சு செய்யவும்."),
    "e_size": ("Give a width and a height, each a number above 0, and a unit.", "Beri lebar dan tinggi, setiap satu nombor melebihi 0, serta unit.", "请填写大于 0 的宽和高，并选择单位。", "0 ஐ விடப் பெரிய அகலமும் உயரமும், ஓர் அலகும் தாருங்கள்."),
    "e_digits": ("Numbers only.", "Nombor sahaja.", "只能填写数字。", "எண்கள் மட்டும்."),
    "e_link": ("Type a web address, such as example.com.", "Taip alamat web, contohnya example.com.", "请输入网址，例如 example.com。", "இணைய முகவரியைத் தட்டச்சு செய்யவும், எ.கா. example.com."),
    "must_one": ("Must contain: {}", "Mesti mengandungi: {}", "必须包含：{}", "இது இருக்க வேண்டும்: {}"),
    "must_any": ("Must contain one of: {}", "Mesti mengandungi salah satu: {}", "必须包含其中之一：{}", "இவற்றில் ஒன்று இருக்க வேண்டும்: {}"),
    "must_end": ("Must end with: {}", "Mesti berakhir dengan: {}", "必须以此结尾：{}", "இவ்வாறு முடிய வேண்டும்: {}"),
    "least": ("At least {}", "Sekurang-kurangnya {}", "至少 {}", "குறைந்தது {}"),
    "most": ("At most {}", "Paling banyak {}", "最多 {}", "அதிகபட்சம் {}"),
    "between": ("From {} to {}", "Dari {} hingga {}", "从 {} 到 {}", "{} முதல் {} வரை"),
    "tel": ("Start with the country code, such as 60 for Malaysia.", "Mulakan dengan kod negara, contohnya 60 untuk Malaysia.", "请先填国家代码，例如马来西亚为 60。", "நாட்டுக் குறியீட்டுடன் தொடங்கவும், எ.கா. மலேசியாவுக்கு 60."),
    "e_picture": ("Send PNG, JPEG or WebP pictures, up to 5 MB each.", "Hantar gambar PNG, JPEG atau WebP, sehingga 5 MB setiap satu.", "请发送 PNG、JPEG 或 WebP 图片，每张不超过 5 MB。", "PNG, JPEG அல்லது WebP படங்களை அனுப்பவும், ஒவ்வொன்றும் 5 MB வரை."),
    "e_many": ("At most 3 pictures in one answer.", "Paling banyak 3 gambar dalam satu jawapan.", "每次回复最多 3 张图片。", "ஒரு பதிலில் அதிகபட்சம் 3 படங்கள்."),
    "e_full": ("Pictures cannot be received right now. Send your answer without them, or contact the business.", "Gambar tidak dapat diterima buat masa ini. Hantar jawapan anda tanpa gambar, atau hubungi perniagaan itu.",
               "目前无法接收图片。请不带图片提交，或联系商家。", "இப்போது படங்களைப் பெற முடியாது. படங்கள் இல்லாமல் அனுப்பவும், அல்லது நிறுவனத்தைத் தொடர்புகொள்ளவும்."),
}
NOTICE = ('<p class="note" lang="ms">{0} menggunakan maklumat yang anda isi di sini untuk mengurus jawapan anda dan menghubungi anda mengenainya. LARIS menyimpannya untuk {0}. '
          'Untuk melihat atau membetulkannya, hubungi {0}.</p><p class="note" lang="en">{0} uses what you fill in here to handle your answer and to contact you about it. '
          'LARIS stores it for {0}. To see or correct it, contact {0}.</p>')
SHELL = """<!doctype html><html lang="{lang}"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex"><title>{title}</title>
<style>*{{box-sizing:border-box}}body{{margin:0;padding:1rem;font:16px/1.5 {font};background:{page};color:{ink}}}
main{{max-width:34rem;margin:0 auto;background:{bg};border-radius:{big};padding:1.25rem;border-top:.4rem solid {accent};box-shadow:0 1px 4px #0002;overflow-wrap:anywhere}}
img{{max-height:4rem;max-width:100%}}h1{{font-size:1.5rem;line-height:1.25;margin:.5rem 0}}.pre{{white-space:pre-line}}
.q{{margin:1.25rem 0 0;padding:0;border:0;min-width:0}}label,legend{{display:block;font-weight:600;padding:0}}.req,.help,.note{{font-weight:400;color:{soft};font-size:.9rem}}
.help{{margin:.1rem 0 .4rem}}
input,textarea,select{{display:block;width:100%;min-height:44px;font:inherit;padding:.5rem;border:1px solid {line};border-radius:{small};background:{bg};color:{ink};color-scheme:{scheme}}}
.opt{{display:flex;gap:.6rem;align-items:center;min-height:44px;font-weight:400}}.opt input,.pick input{{width:1.25rem;height:1.25rem;min-height:0;flex:none;accent-color:{accent}}}
.picks{{display:grid;grid-template-columns:repeat(auto-fill,minmax(8.5rem,1fr));gap:.6rem;margin-top:.4rem}}
.pick{{display:grid;grid-template-columns:auto minmax(0,1fr);gap:.5rem;align-content:start;padding:.5rem;border:1px solid {line};border-radius:{small};font-weight:400;font-size:.95rem;line-height:1.3;cursor:pointer}}
.pick>span:first-child{{grid-column:1/-1;display:grid;place-items:center;height:6.5rem;overflow:hidden;border-radius:{small};background:{page};color:{soft};font-size:2rem}}.pick img{{width:100%;height:6.5rem;max-height:none;object-fit:contain}}
.pick:has(:checked){{outline:3px solid {ring};outline-offset:-1px}}
.many{{display:flex;align-items:center;gap:.75rem;padding:.4rem 0;border-bottom:1px solid {line};font-weight:400;line-height:1.3}}.many>span{{flex:1;min-width:0}}.many img{{width:3rem;height:3rem;object-fit:contain;flex:none}}.many input{{width:5.5rem;flex:none}}
.size{{display:flex;flex-wrap:wrap;gap:.5rem}}.size>div{{flex:1 1 5rem;min-width:0}}:focus-visible{{outline:3px solid {ring};outline-offset:2px}}
button{{width:100%;min-height:44px;margin-top:1.25rem;font:inherit;font-weight:600;padding:.5rem 1rem;border:1px solid {on};border-radius:{small};background:{accent};color:{on}}}
.tel{{display:flex;align-items:center;gap:.35rem}}.tel span{{font-weight:600}}.tel input{{flex:1;min-width:0}}
.err{{color:{bad};font-weight:600;margin:.25rem 0}}.sum{{border:2px solid {bad};border-radius:{small};padding:0 .75rem;margin:1rem 0}}a{{color:inherit}}
footer{{margin-top:1.5rem}}footer a{{display:inline-block;min-height:44px;font-size:.9rem}}.hp{{position:absolute;left:-9999px}}</style>
<main>{body}</main></html>"""
FONTS = {"modern": "system-ui,sans-serif", "classic": 'Georgia,"Noto Serif","Noto Serif CJK SC","Songti SC",SimSun,"Noto Serif Tamil",serif'}  # as in web/src/shop.css
CORNERS = {"square": ("0", "0"), "soft": (".4rem", ".75rem"), "round": (".75rem", "1.25rem")}
PLAIN = {"colors": {"background": "#ffffff", "text": "#111111"}, "look": {}}
E = html.escape


def _say(lang: str, key: str) -> str:
    return WORDS[key][LANGS.index(lang)]


def _mix(a: str, b: str, part: float) -> str:
    """Colour a with this part of b in it."""
    return "#" + "".join(f"{round(int(a[i:i + 2], 16) * (1 - part) + int(b[i:i + 2], 16) * part):02x}" for i in (1, 3, 5))


def _dress(d: Draft, shop_page: dict | None) -> dict:
    """The colours, letters and corners of a form: its own design, the online shop's as it is today, or plain."""
    if d.design == "shop":
        page = shop_page or {}
        x = {"colors": page.get("colors") or shop_design.DESIGNS[0]["colors"], "look": page.get("look") or {}}
    else:
        x = {**next((x for x in shop_design.DESIGNS if x["id"] == d.design), PLAIN)}
        x["colors"] = {**x["colors"], "accent": d.accent}
    return x


def _shell(title: str, body: str, lang: str = "en", dress: dict | None = None) -> str:
    dress = dress or PLAIN
    c = dress["colors"]
    bg, ink, accent = c["background"], c["text"], c.get("accent", "#0b6b4a")
    small, big = CORNERS.get(dress["look"].get("corners"), CORNERS["soft"])
    return SHELL.format(lang=lang, title=E(title), body=body, accent=accent, bg=bg, ink=ink, small=small, big=big, font=FONTS.get(dress["look"].get("font"), FONTS["modern"]),
                        page=_mix(bg, ink, .05), soft=_mix(ink, bg, .25), line=_mix(ink, bg, .45), scheme="light" if contrast(bg, "#000000") > contrast(bg, "#ffffff") else "dark",
                        on=max(("#ffffff", "#000000"), key=lambda x: contrast(accent, x)), ring=accent if contrast(accent, bg) >= 3 else ink,
                        bad="#b91c1c" if contrast("#b91c1c", bg) >= 4.5 else "#ffb4ab" if contrast("#ffb4ab", bg) >= 4.5 else ink)


def _input(kind: str, name: str, ident: str, value: str, extra: str = "") -> str:
    return f'<input type="{kind}" id="{ident}" name="{name}" value="{E(value)}"{extra}>'


def _select(name: str, ident: str, options, chosen: str, first: str | None, extra: str = "") -> str:
    rows = "".join(f'<option value="{E(o)}"{" selected" if o == chosen else ""}>{E(o)}</option>' for o in options)
    blank = "" if first is None else f'<option value="">{E(first)}</option>'
    return f'<select id="{ident}" name="{name}"{extra}>{blank}{rows}</select>'


def _tel(name: str, ident: str, value: str | None, code: str, extra: str) -> str:
    """The + is always there; what follows starts as the form's country code, which the visitor may take out and type another."""
    return f'<div class="tel"><span aria-hidden="true">+</span>{_input("tel", name, ident, f"{code or 60} " if value is None else value.lstrip("+ "), " maxlength=\"24\"" + extra)}</div>'


def _phone(typed: str, code: str) -> str | None:
    """"60 12-345 6789", "012-345 6789" or "0065 9123 4567" -> +60123456789. Only the country code left in the box is nothing at all: "". None: not a phone number."""
    n, code = re.sub(r"[ ()./+-]", "", typed), code or "60"
    if n in ("", code):
        return ""
    if not re.fullmatch(r"[0-9]+", n):
        return None
    n = n[2:] if n.startswith("00") else code + n[1:] if n[0] == "0" else n
    if n.startswith(code + "0") and code != "39":  # "60 012...": the 0 is only for calls inside the country (Italy keeps it)
        n = code + n[len(code) + 1:]
    # a Malaysian number typed without 60 and without its 0 looks like +1, where a whole number has 11 digits
    return "+" + n if 9 <= len(n) <= 15 and not (n[0] == "1" and len(n) != 11) else None


def _num(x: float) -> str:
    return f"{x:f}".rstrip("0").rstrip(".")


def _rule(lang: str, q: Question) -> str:
    """What the owner asks of an answer, in words: told before, and said again when it is not so."""
    if q.must:
        return _say(lang, "must_end" if q.check == "email" else "must_any" if len(q.must) > 1 else "must_one").format(", ".join(q.must))
    if q.min is not None and q.max is not None:
        return _say(lang, "between").format(_num(q.min), _num(q.max))
    return _say(lang, "least").format(_num(q.min)) if q.min is not None else _say(lang, "most").format(_num(q.max)) if q.max is not None else ""


def _against(lang: str, q: Question, value: str) -> str:
    """What is wrong with a typed answer (short, long or number), in words, or "". """
    if q.check == "digits" and not re.fullmatch(r"[0-9 ]+", value):
        return _say(lang, "e_digits")
    if q.check == "email" and not inbox.EMAIL.fullmatch(value):
        return _say(lang, "e_email")
    if q.check == "link" and not re.fullmatch(r"(https?://)?[^\s/@.]+(\.[^\s/@.]+)+(/\S*)?", value, re.I):
        return _say(lang, "e_link")
    low = value.casefold()
    if q.must and not any(low.endswith(x.casefold()) if q.check == "email" else x.casefold() in low for x in q.must):
        return _rule(lang, q)
    if q.type == "number" and (q.min is not None and Decimal(value) < Decimal(str(q.min)) or q.max is not None and Decimal(value) > Decimal(str(q.max))):
        return _rule(lang, q)
    return ""


def _called(x: dict, size: str | None) -> str:
    return " ".join((x["description"] + (f" ({size})" if size else "")).split())


def _field(lang, ident, part: str | None, label, help, error, required, control, group=False) -> str:
    """One question: the words, the help, what is wrong, then the control(s). `control` gets the aria attributes to put on itself."""
    told = " ".join(x for x, y in ((f"h_{ident}", help), (f"e_{ident}", error)) if y)
    aria = (f' aria-describedby="{told}"' if told else "") + (' aria-invalid="true"' if error else "")
    head = E(label) + (f' <span class="req">{_say(lang, "required")}</span>' if required else "")
    inner = (f'<p class="help pre" id="h_{ident}">{E(help)}</p>' if help else "") + (f'<p class="err" id="e_{ident}">{E(error)}</p>' if error else "")
    if group:
        return f'<fieldset class="q" id="{ident}" data-part="{part}"{aria}><legend>{head}</legend>{inner}{control(aria)}</fieldset>'
    mark = f' data-part="{part}"' if part else ""
    return f'<div class="q"{mark}><label for="{ident}">{head}</label>{inner}{control(aria)}</div>'


def _names(shop: list) -> dict:
    """To choose one: name and sizes -> the product when it has a picture, else None. Never a price."""
    out = {}
    for x in shop:
        out.setdefault(" ".join((x["description"] + (f" ({', '.join(x['sizes'])})" if x["sizes"] else "")).split()), x if x["picture"] else None)
    return out


def _rows(shop: list) -> dict:
    """To say how many: one row for every size of every product. The key -> (product, size or None).
    ponytail: one long list of at most 400 rows; a search box needs a script on the page."""
    return dict([(f"{x['id']}:{s or ''}", (x, s)) for x in shop for s in ([s for s in dict.fromkeys(x["sizes"] or []) if s] or [None])][:400])


def _question(d: Draft, n: int, q: Question, got: dict, error: str, shop: list, slug: str | None) -> str:
    products = _names(shop) if q.type == "product" else {}
    many = _rows(shop) if q.many else {}
    name = ident = f"q_{q.id}"
    typed = got.get(name, [])
    one = typed[0] if typed else ""
    req = " required" if q.required else ""
    cards = q.type == "product" and not many and any(products.values()) and len(products) <= MAX_CARDS
    group, help = q.type in ("choice", "choices", "size") or cards or bool(many), q.help
    # the preview has no address of its own yet: Builder fills in the picture from data-src, as the signed-in owner
    image = lambda x: f'<img alt="" loading="lazy" ' + (f'src="/f/{slug}/item/{x["id"]}">' if slug else f'data-src="/api/listings/{x["listing_id"]}/items/{x["id"]}/{"cutout" if x["cut"] else "crop"}">')  # noqa: E731
    help = "\n".join(x for x in (help, _say(d.lang, "how_many") if many else "", _say(d.lang, "e_digits") if q.check == "digits" else _say(d.lang, "tel") if q.check == "phone" else "", _rule(d.lang, q)) if x)
    if q.type in ("choice", "choices"):
        kind, need = ("radio", req) if q.type == "choice" else ("checkbox", "")  # "required" on every box would ask for all of them
        options = q.options or [f"{_say(d.lang, 'option')} 1"]
        control = lambda aria: "".join(f'<label class="opt"><input type="{kind}" name="{name}" value="{E(o)}"{" checked" if o in typed else ""}{need}>{E(o)}</label>' for o in options)  # noqa: E731
    elif q.type == "size":
        part = lambda key, word, aria: (f'<div><label for="{ident}_{key}">{_say(d.lang, word)}</label>' +  # noqa: E731
                                        _input("number", f"{name}_{key}", f"{ident}_{key}", got.get(f"{name}_{key}", [""])[0], f' step="any" min="0" inputmode="decimal"{req}{aria}') + "</div>")
        control = lambda aria: ('<div class="size">' + part("w", "width", aria) + part("h", "height", aria) + f'<div><label for="{ident}_u">{_say(d.lang, "unit")}</label>'  # noqa: E731
                                + _select(f"{name}_u", f"{ident}_u", UNITS, got.get(f"{name}_u", ["cm"])[0], None) + "</div></div>")
    elif q.type == "long":
        control = lambda aria: f'<textarea id="{ident}" name="{name}" rows="5" maxlength="2000"{req}{aria}>{E(one)}</textarea>'  # noqa: E731
    elif many:
        control = lambda aria: "".join(  # noqa: E731
            f'<label class="many">{image(x) if x["picture"] else ""}<span>{E(_called(x, s))}</span>'
            + _input("number", f"{name}:{k}", f"{ident}_{i}", got.get(f"{name}:{k}", [""])[0], ' step="any" min="0" inputmode="decimal"') + "</label>" for i, (k, (x, s)) in enumerate(many.items()))
    elif cards:
        control = lambda aria: '<div class="picks">' + "".join(  # noqa: E731
            f'<label class="pick"><span>{image(x) if x else E(o[:1].upper())}</span><input type="radio" name="{name}" value="{E(o)}"{" checked" if o == one else ""}{req}><span>{E(o)}</span></label>' for o, x in products.items()) + "</div>"
    elif q.type == "product" and products:
        control = lambda aria: _select(name, ident, products, one, _say(d.lang, "choose"), req + aria)  # noqa: E731
    elif q.type == "photo":
        help = "\n".join(x for x in (help, _say(d.lang, "pictures")) if x)
        control = lambda aria: f'<input type="file" id="{ident}" name="{name}" accept="image/png,image/jpeg,image/webp" multiple{req}{aria}>'  # noqa: E731
    elif q.check == "phone":
        control = lambda aria: _tel(name, ident, typed[0] if typed else None, d.code, req + aria)  # noqa: E731
    else:
        ends = "".join(f' {k}="{_num(v)}"' for k, v in (("min", q.min), ("max", q.max)) if v is not None)
        kind, extra = {"date": ("date", ""), "number": ("number", ' step="any" inputmode="decimal"' + ends), "digits": ("text", ' maxlength="200" inputmode="numeric"'),
                       "email": ("email", ' maxlength="200"'), "link": ("text", ' maxlength="200" inputmode="url"')}.get(q.check or q.type, ("text", ' maxlength="200"'))
        control = lambda aria: _input(kind, name, ident, one, extra + req + aria)  # noqa: E731
    return _field(d.lang, ident, q.id, q.label.strip() or f"{_say(d.lang, 'question')} {n}", help, error, q.required, control, group)


def _head(d: Draft, business: str, logo: str | None) -> str:
    return ('<header data-part="top">' + (f'<img src="{E(logo)}" alt="{E(business)}">' if d.show_logo and logo else "") + f"<h1>{E(d.title.strip() or business)}</h1>"
            + (f'<p class="pre">{E(d.intro)}</p>' if d.intro else "") + "</header>")


def _foot(lang: str, slug: str | None) -> str:
    about = f"&amp;ref=/f/{slug}" if slug else ""
    return f'<footer><a href="/#/report?app=web{about}" target="_blank" rel="noreferrer">{_say(lang, "report")}</a></footer>'


def draw(d: Draft, t: dict, products: list, slug: str | None = None, got: dict | None = None, errors: dict | None = None) -> str:
    """The form. No slug = the preview: nothing to send to, and a button that does nothing. `errors` maps a field to what is wrong with it, in words."""
    got, wrong, business = got or {}, errors or {}, t["business"]
    parts, links = [], []
    if d.to_enquiry:
        rows = ""
        for key, kind, extra, needed in (("name", "text", ' required minlength="2" maxlength="80" autocomplete="name"', True), ("phone", "tel", ' autocomplete="tel"', d.need in ("phone", "both")),
                                         ("email", "email", ' maxlength="254" autocomplete="email"' + (" required" if d.need in ("email", "both") else ""), d.need in ("email", "both"))):
            rows += _field(d.lang, f"c_{key}", None, _say(d.lang, key), _say(d.lang, "tel") if key == "phone" else "", wrong.get(f"c_{key}", ""), needed,
                           lambda aria, key=key, kind=kind, extra=extra: _tel(key, "c_phone", got.get(key, [None])[0], d.code, extra + aria) if key == "phone"
                           else _input(kind, key, f"c_{key}", got.get(key, [""])[0], extra + aria))
            if f"c_{key}" in wrong:
                links.append((f"c_{key}", _say(d.lang, key), wrong[f"c_{key}"]))
        parts.append(f'<div data-part="contact">{rows}{f'<p class="note">{_say(d.lang, "reach")}</p>' if d.need == "either" else ""}</div>')
    for n, q in enumerate(d.questions, 1):
        parts.append(_question(d, n, q, got, wrong.get(q.id, ""), products, slug))
        if q.id in wrong:
            links.append((f"q_{q.id}", q.label, wrong[q.id]))
    summary = ""
    if links:
        again = f"<p>{_say(d.lang, 'again')}</p>" if any(q.type == "photo" for q in d.questions) else ""
        summary = (f'<div class="sum" role="alert"><p>{_say(d.lang, "fix")}</p><ul>' + "".join(f'<li><a href="#{i}">{E(x)}: {E(y)}</a></li>' for i, x, y in links) + f"</ul>{again}</div>")
    button = f"<button{'' if slug else ' disabled'}>{E(d.button.strip() or _say(d.lang, 'send'))}</button>"
    send = f' method="post" action="/api/public/form/{slug}" enctype="multipart/form-data"' if slug else ""
    trap = f'<div class="hp" aria-hidden="true"><label>{_say(d.lang, "empty")}<input name="website" tabindex="-1" autocomplete="off"></label></div>'
    body = _head(d, business, t["logo"]) + summary + f"<form{send}>" + "".join(parts) + trap + NOTICE.format(E(business)) + button + "</form>" + _foot(d.lang, slug)
    return _shell(d.title.strip() or business, body, d.lang, _dress(d, t["page"]))


# ---------- the public side ----------
def _plain(title: str, text: str, status: int) -> HTMLResponse:
    return HTMLResponse(_shell(title, f"<h1>{E(title)}</h1><p>{E(text)}</p>"), status_code=status)


def _gone() -> HTMLResponse:
    return _plain("Form not available / Borang tidak tersedia", "This form is closed or the address is wrong. Borang ini ditutup atau alamatnya salah.", 404)


def _wait() -> HTMLResponse:
    return _plain("Please wait / Sila tunggu", "Too many tries from this connection. Try again later, or contact the business directly. Terlalu banyak cubaan. Cuba lagi nanti, atau hubungi perniagaan itu terus.", 429)


def _find(c, slug: str):
    """The open, published form at this address, leaving the connection narrowed to its business. None otherwise."""
    if not SLUG.fullmatch(slug):
        return None
    f = c.execute("""select f.id, f.tenant_id, f.published, f.version, f.day_max, coalesce(t.display_name, t.name) as business, t.logo_data_url as logo, t.shop_page as page from forms f join tenants t on t.id = f.tenant_id
                     where f.slug=%s and f.open and f.published is not null""", (slug,)).fetchone()
    if f:
        db.enter(c, f["tenant_id"])
    return None if f and lic.shut(c, f["tenant_id"]) else f


def _products(c, tid, d: Draft) -> list:
    """What the online shop shows, when the form asks for a product. Never a price."""
    return c.execute(SHOP_ITEMS, (tid,)).fetchall() if any(q.type == "product" for q in d.questions) else []


@r.get("/f/{slug}", response_class=HTMLResponse, include_in_schema=False)
def show(slug: str, request: Request):
    if not hit(f"form-get:{auth.caller(request)}", 60, 60):
        return _wait()
    with db.tx("staff", "public:web", tenant=db.ALL_TENANTS) as c:
        f = _find(c, slug)
        if not f:
            return _gone()
        d = Draft.model_validate(f["published"])
        products = _products(c, f["tenant_id"], d)
    return HTMLResponse(draw(d, f, products, slug), headers={"Cache-Control": "no-cache"})


@r.get("/f/{slug}/item/{item_id}", include_in_schema=False)
def item_picture(slug: str, item_id: UUID, request: Request):
    """The picture of a product the form offers: only while the form is open, asks for a product, and the product is shown to customers."""
    if not hit(f"form-img:{auth.caller(request)}", 600, 600):
        return Response(status_code=429)
    with db.tx("staff", "public:web", tenant=db.ALL_TENANTS) as c:
        f = _find(c, slug)
        x = c.execute(f"select i.cutout, i.crop, i.crop_mime from listing_items i where i.id=%s and i.tenant_id=%s and {SHOWN}", (item_id, f["tenant_id"])).fetchone() \
            if f and any(q["type"] == "product" for q in f["published"]["questions"]) else None
    if not x or not (x["cutout"] or x["crop"]):
        return Response(status_code=404)
    return Response(bytes(x["cutout"] or x["crop"]), media_type="image/png" if x["cutout"] else x["crop_mime"], headers={"Cache-Control": "public, max-age=3600"})


def _picture(data: bytes) -> bytes | None:
    """The picture made smaller and written again as WebP: whatever else was in the file (a phone's location) is gone. None = not a picture we take."""
    from PIL import Image, ImageOps
    try:
        im = ocr.open_picture(data)
        if im.format != "JPEG" and im.width * im.height > 12_000_000:
            return None
        im.draft("RGB", (PICTURE_SIDE, PICTURE_SIDE))  # a large JPEG is read at a smaller size from the start
        im = ImageOps.exif_transpose(im)
        im.thumbnail((PICTURE_SIDE, PICTURE_SIDE))
        im = im.convert("RGBA" if "A" in im.getbands() or "transparency" in im.info else "RGB")
        for quality in (80, 55, 30):
            out = io.BytesIO()
            im.save(out, "WEBP", quality=quality)  # no exif= given, so none is written
            if out.tell() <= MAX_STORED:
                return out.getvalue()
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError):
        pass
    return None


def _plan_max(c, tid) -> int | None:
    """Answers the plan allows in 24 hours, all forms together. None = no limit (an own server, Enterprise, a custom licence)."""
    return (lic.limits(lic.status(c, tid)) or lic.PLANS["free"]).get("forms_day") if lic.configured() else None


def _full(c, tid) -> bool:
    """No room for pictures: the server owner's limit, or the plan's storage (measured at most every few minutes, as on the Storage page)."""
    if watch.full:
        return True
    room = storage.limit(lic.status(c, tid)) if lic.configured() else None
    if room is None:
        return False
    at, m = storage._SEEN.get(tid, (0, None))
    if m is None or time.time() - at > storage.KEEP:
        at, m = storage._SEEN[tid] = (time.time(), storage.measure(c, tid))
    return sum(m["parts"].values()) + MAX_PICTURES * MAX_STORED > room


def _amounts(q: Question, got: dict, shop: list) -> tuple[list, str]:
    """-> (what was picked, with how many of each; what is wrong)."""
    offered, picks = _rows(shop), []
    for k, typed in got.items():
        n = typed[0].strip()
        if not k.startswith(f"q_{q.id}:") or not n:
            continue
        if not NUMBER.fullmatch(n) or not 0 <= Decimal(n) <= MAX_QTY:
            return [], "e_qty"
        if Decimal(n) and (key := k.split(":", 1)[1]) not in offered:  # taken out of the shop while the customer was filling in: said, never dropped
            return [], "e_gone"
        if Decimal(n):
            x, size = offered[key]
            picks.append({"item": str(x["id"]), "name": " ".join(x["description"].split()), "size": size, "qty": f"{Decimal(n).normalize():f}"})
    return picks, ""


def _read(d: Draft, got: dict, files: dict, shop: list, full: bool):
    """What the visitor sent -> (contact, items, pictures, errors). Every choice must be one that was offered."""
    errors, items, pictures, waiting, sent = {}, [], [], [], 0
    contact = {k: got.get(k, [""])[0] for k in ("name", "phone", "email")}
    if d.to_enquiry:
        name, phone, email = " ".join(inbox._clean(contact["name"], 81).split()), _phone(inbox._clean(contact["phone"], 25), d.code), inbox._clean(contact["email"], 255).lower()
        if not 2 <= len(name) <= 80:
            errors["c_name"] = "e_name"
        if phone is None or not phone and d.need in ("phone", "both"):
            errors["c_phone"] = "e_phone"
        if email and (len(email) > 254 or not inbox.EMAIL.fullmatch(email)) or not email and d.need in ("email", "both"):
            errors["c_email"] = "e_email"
        if phone == "" and not email and d.need == "either":
            errors["c_phone"] = "reach"
        contact = {"name": name, "phone": phone, "email": email}
    for q in d.questions:
        typed, value, ids, error, picks = got.get(f"q_{q.id}", []), "", [], "", []
        products = _names(shop) if q.type == "product" and not q.many else {}
        if q.type == "choices":
            error = "e_choice" if set(typed) - set(q.options) else ""
            value = ", ".join(o for o in q.options if o in typed)
        elif q.many and shop:
            picks, error = _amounts(q, got, shop)
            value = "\n".join(f"{p['qty']} x {p['name']}" + (f" ({p['size']})" if p["size"] else "") for p in picks)
        elif q.type == "choice" or (q.type == "product" and products):
            value = typed[0] if typed else ""
            error = "e_choice" if value and value not in (q.options if q.type == "choice" else products) else ""
        elif q.type == "size":
            w, h, u = (got.get(f"q_{q.id}_{k}", [""])[0].strip() for k in "whu")
            if w or h:
                error = "" if u in UNITS and all(NUMBER.fullmatch(x) and float(x) > 0 for x in (w, h)) else "e_size"
                value = f"{w} x {h} {u}"
        elif q.type == "photo":
            mine = files.get(f"q_{q.id}", [])
            sent += len(mine)
            if mine and full:
                error = "e_full"
            elif sent > MAX_PICTURES:
                error = "e_many"
            else:
                ids = [str(uuid4()) for _ in mine]
                waiting += [(q.id, i, f) for i, f in zip(ids, mine)]
        else:
            one = (typed[0] if typed else "").replace("\r\n", "\n")
            cap = 2000 if q.type == "long" else 200
            value = inbox._clean(one, cap + 1)
            value = value if q.type == "long" else " ".join(value.split())
            if len(one) > cap:
                error = "e_long"
            elif q.check == "phone":
                value = _phone(value, d.code)
                value, error = (value, "") if value is not None else ("", "e_phone")
            elif value and q.type == "number" and not NUMBER.fullmatch(value):
                error = "e_number"
            elif value and q.type == "date":
                try:
                    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
                        raise ValueError
                    date.fromisoformat(value)
                except ValueError:
                    error = "e_date"
            if value and not error:
                error = _against(d.lang, q, value)
        if not error and q.required and not value and not ids and not (q.type == "photo" and full):
            error = "e_required"
        if error:
            errors[q.id] = error
        items.append({"id": q.id, "label": q.label, "type": q.type, "value": value, "files": ids, **({"picks": picks} if picks else {})})
    for qid, i, f in waiting if not errors else ():  # the heavy part last, and only for an answer that is otherwise right
        data = f.file.read(MAX_PICTURE + 1)
        kept = _picture(data) if len(data) <= MAX_PICTURE else None
        if kept is None:
            errors[qid] = "e_picture"
            break
        pictures.append((i, kept))
    errors = {k: _say(d.lang, v) if v in WORDS else v for k, v in errors.items()}
    return contact, items, pictures, errors


def _answer(slug: str, ip: str, sent: list) -> HTMLResponse:
    got, files = {}, {}
    for k, v in sent:
        if isinstance(v, str):
            got.setdefault(k, []).append(v)
        elif v.filename or v.size:  # an untouched file box sends an empty part
            files.setdefault(k, []).append(v)
    with db.tx("staff", "public:web", tenant=db.ALL_TENANTS) as c:
        f = _find(c, slug)
        if not f:
            return _gone()
        tid, d = f["tenant_id"], Draft.model_validate(f["published"])
        thanks = HTMLResponse(_shell(d.title or f["business"], _head(d.model_copy(update={"intro": ""}), f["business"], f["logo"])
                                     + f'<p class="pre" role="status">{E(d.thanks.strip() or _say(d.lang, "thanks"))}</p>' + _foot(d.lang, slug), d.lang, _dress(d, f["page"])))
        if any(got.get("website", [])):  # the hidden field only a script fills in: same answer, nothing stored
            return thanks
        products = _products(c, tid, d)
        full = any(q.type == "photo" and (q.required or files.get(f"q_{q.id}")) for q in d.questions) and _full(c, tid)
        contact, items, pictures, errors = _read(d, got, files, products, full)
        if errors:
            return HTMLResponse(draw(d, f, products, slug, got, errors), status_code=422)
        if not hit(f"form-ip:{ip}", 30, 3600):  # people in one shop share its Wi-Fi, and phones share their network's address
            return _wait()
        today = c.execute("select count(*) as every, count(*) filter (where form_id=%s) as this from form_answers where tenant_id=%s and at > now() - interval '24 hours'", (f["id"], tid)).fetchone()
        most = _plan_max(c, tid)
        spent = most is not None and today["every"] >= most
        if spent or (f["day_max"] and today["this"] >= f["day_max"]):
            if spent and hit(f"form-told:{tid}", 1, 86400):
                push.notify(tid, "form_busy")
            return _plain(f["business"], _say(d.lang, "busy"), 429)
        name, enquiry = None, None
        if d.to_enquiry:
            name = contact["name"]
            lines = "\n".join(f"{x['label']}: {x['value'].replace(chr(10), ', ') if x.get('picks') else x['value'] or _say(d.lang, 'npics').format(len(x['files']))}" for x in items if x["value"] or x["files"])
            enquiry = inbox._store(c, tid, name, contact["phone"], contact["email"], (lines or d.title or "-")[:4000])
            items = [{"id": k, "label": _say(d.lang, k), "type": "short", "value": contact[k], "files": []} for k in ("phone", "email")] + items
        aid = c.execute("insert into form_answers(tenant_id, form_id, enquiry_id, answers, name, version) values (%s,%s,%s,%s,%s,%s) returning id",
                        (tid, f["id"], enquiry, Jsonb(items), name, f["version"])).fetchone()["id"]
        for fid, data in pictures:
            c.execute("insert into form_files(id, tenant_id, answer_id, data) values (%s,%s,%s,%s)", (fid, tid, aid, data))
        if tid in storage._SEEN:  # the cached figure grows with what was just kept
            storage._SEEN[tid][1]["parts"]["files"] += sum(len(x) for _, x in pictures)
    if enquiry:
        push.notify(tid, "enquiry", name=name)
    return thanks


@r.post("/api/public/form/{slug}", response_class=HTMLResponse)
async def submit(slug: str, request: Request):
    ip = auth.caller(request)
    if not hit(f"form-try:{ip}", 60, 3600):  # before the body is read: refused answers cost work too
        return _wait()
    # an empty file box per picture question, and a tick box per choice, are all parts
    async with request.form(max_files=45, max_fields=1700, max_part_size=16_384) as form:
        sent = form.multi_items()
        heavy = any(not isinstance(v, str) and v.size for _, v in sent)
        return await anyio.to_thread.run_sync(_answer, slug, ip, sent, limiter=DECODING if heavy else None)  # database and picture work off the event loop


# ---------- the owner's side ----------
class DraftIn(BaseModel, extra="forbid"):
    draft: Draft


class OpenIn(BaseModel, extra="forbid"):
    open: bool


class PointIn(BaseModel, extra="forbid"):
    name: Line = Field(min_length=1, max_length=80, pattern=r"\S")


class RulesIn(BaseModel, extra="forbid"):
    keep_days: int | None = Field(ge=1, le=3650)
    day_max: int | None = Field(ge=1, le=1_000_000)


ROW = """select f.id, f.slug, f.draft, f.open, f.published is not null as published, f.draft is distinct from f.published as changed, f.updated_at, f.version, f.keep_days, f.day_max,
         (select count(*) from form_answers a where a.form_id = f.id) as answers from forms f where f.tenant_id=%s """


def _url(request: Request, slug: str) -> str:
    return f"{mailer.base_url() or str(request.base_url).rstrip('/')}/f/{slug}"


def mine(ctx: Ctx, fid: UUID) -> dict:
    f = ctx.conn.execute(ROW + "and f.id=%s", (ctx.tenant_id, fid)).fetchone()
    if not f:
        raise ApiError(404, "not_found", "form not found")
    return f


def _one(ctx: Ctx, fid: UUID, request: Request, status: int = 200):
    f = mine(ctx, fid)
    url = _url(request, f["slug"])
    return reply(ctx, {**f, "designs": [{k: x[k] for k in ("id", "name", "colors")} for x in shop_design.DESIGNS], "plan_max": _plan_max(ctx.conn, ctx.tenant_id), "url": url, "embed": f'<iframe src="{url}" title="Form" width="100%" height="720" style="border:0"></iframe>', "qr_svg": duitnow.svg(url)}, status)


@r.get("/api/forms")
def forms(request: Request, ctx: Ctx = Depends(read_ctx)):
    require_perm(ctx, "manage_contacts")  # whoever reads answers needs to find the form
    rows = ctx.conn.execute(ROW + "order by f.updated_at desc", (ctx.tenant_id,)).fetchall()
    return reply(ctx, {"forms": [{**{k: f[k] for k in ("id", "slug", "open", "published", "changed", "answers", "updated_at")}, "title": f["draft"]["title"],
                                  "url": _url(request, f["slug"])} for f in rows]})


def add(ctx: Ctx, d: Draft, event: str = "form made") -> UUID:
    check_secret(d)
    if ctx.conn.execute("select count(*) as n from forms where tenant_id=%s", (ctx.tenant_id,)).fetchone()["n"] >= MAX_FORMS:
        raise ApiError(422, "too_many", f"At most {MAX_FORMS} forms in a business. Delete one you no longer use.")
    fid = ctx.conn.execute("insert into forms(tenant_id, slug, draft) values (%s,%s,%s) returning id", (ctx.tenant_id, secrets.token_hex(8), Jsonb(d.model_dump()))).fetchone()["id"]
    audit(ctx, "forms", fid, event)
    return fid


@r.post("/api/forms")
def create(body: DraftIn, request: Request, ctx: Ctx = Depends(write_ctx)):
    require_owner(ctx)
    return _one(ctx, add(ctx, body.draft), request, 201)


# ---------- a form as a file ----------
FileKind = Literal["json", "yaml", "xlsx"]
MAX_FILE = 1_000_000


def _file(d: Draft, kind: str, name: str) -> Response:
    plain = Draft().model_dump()
    out = {"title": d.title, **{k: v for k, v in d.model_dump(exclude={"questions", "title"}).items() if v != plain[k] or k == "lang"}, "questions": [
        {"id": q.id, "type": q.type, **{k: v for k, v in q.model_dump(exclude={"id", "type"}).items() if v not in ("", None, [], False)}} for q in d.questions]}
    return Response(form_file.write(out, kind), media_type=form_file.KINDS[kind], headers={"Content-Disposition": f'attachment; filename="{name}.{kind}"'})


@r.get("/api/public/form-sample")
def sample(format: FileKind = "xlsx"):
    """A form to start from in each kind of file, for whoever writes forms in another program. Nothing of a business is in it."""
    return Response(form_file.write(form_file.SAMPLE, format), media_type=form_file.KINDS[format], headers={"Content-Disposition": f'attachment; filename="laris-form-sample.{format}"'})


@r.get("/api/forms/{fid}/file")
def as_file(fid: UUID, format: FileKind = "json", ctx: Ctx = Depends(read_ctx)):
    """The draft without any answer: to keep, to change in another program, or to take to another LARIS."""
    require_owner(ctx)
    f = mine(ctx, fid)
    return _file(Draft.model_validate(f["draft"]), format, f"form-{f['slug']}")


@r.post("/api/forms/import")
def take_in(request: Request, file: UploadFile = File(...), ctx: Ctx = Depends(write_ctx)):
    """One form or a list of them from a JSON, YAML or Excel file: new drafts, all of them or none. Nothing is published."""
    require_owner(ctx)
    data, made = file.file.read(MAX_FILE + 1), []
    if len(data) > MAX_FILE:
        raise ApiError(413, "too_large", "A file with forms may be up to 1 MB.")
    try:
        for n, x in enumerate(form_file.read(data), 1):
            made.append(Draft.model_validate(x))
    except ValidationError as e:
        bad = e.errors()[0]
        at = ("question {} ".format(bad["loc"][1] + 1) if len(bad["loc"]) > 1 and bad["loc"][0] == "questions" and isinstance(bad["loc"][1], int) else "") + str(bad["loc"][-1] if bad["loc"] else "")
        raise ApiError(422, "bad_form_file", f"Form {n} in the file, {at.strip() or 'the form'}: {bad['msg']}") from None
    except ValueError as e:
        raise ApiError(422, "bad_form_file", f"The file could not be read as a form: {e}") from None
    return reply(ctx, {"forms": [{"id": add(ctx, d, "form made from a file"), "title": d.title} for d in made]}, 201)


@r.post("/api/forms/preview")
def preview(body: DraftIn, ctx: Ctx = Depends(read_ctx)):
    require_owner(ctx)
    t = ctx.conn.execute("select coalesce(display_name, name) as business, logo_data_url as logo, shop_page as page from tenants where id=%s", (ctx.tenant_id,)).fetchone()
    return reply(ctx, {"html": draw(body.draft, t, _products(ctx.conn, ctx.tenant_id, body.draft))})


@r.get("/api/forms/{fid}")
def one(fid: UUID, request: Request, ctx: Ctx = Depends(read_ctx)):
    require_perm(ctx, "manage_contacts")
    return _one(ctx, fid, request)


@r.put("/api/forms/{fid}")
def save(fid: UUID, body: DraftIn, request: Request, ctx: Ctx = Depends(write_ctx)):
    require_owner(ctx)
    mine(ctx, fid)
    check_secret(body.draft)
    ctx.conn.execute("update forms set draft=%s, updated_at=now() where id=%s and tenant_id=%s", (Jsonb(body.draft.model_dump()), fid, ctx.tenant_id))
    # not in the activity log: the editor saves by itself all the time, and customers see nothing of it before publishing
    return _one(ctx, fid, request)


@r.post("/api/forms/{fid}/publish")
def publish(fid: UUID, request: Request, ctx: Ctx = Depends(write_ctx)):
    require_owner(ctx)
    check_whole(Draft.model_validate(mine(ctx, fid)["draft"]))
    n = keep(ctx, fid)
    ctx.conn.execute("update form_versions set published_at=now() where form_id=%s and number=%s and tenant_id=%s", (fid, n, ctx.tenant_id))
    ctx.conn.execute("update forms set published=draft, published_at=now(), version=%s, open=true, updated_at=now() where id=%s and tenant_id=%s", (n, fid, ctx.tenant_id))
    audit(ctx, "forms", fid, "form published")
    return _one(ctx, fid, request)


# ---------- save points ----------
def keep(ctx: Ctx, fid: UUID, name: str = "") -> int:
    """The draft as it is now becomes a version -> its number. The newest one is used again when nothing has changed since."""
    f = ctx.conn.execute("select draft, version from forms where id=%s and tenant_id=%s for update", (fid, ctx.tenant_id)).fetchone()  # one at a time: the next number is worked out here
    last = ctx.conn.execute("select number, name, draft from form_versions where form_id=%s and tenant_id=%s order by number desc limit 1", (fid, ctx.tenant_id)).fetchone()
    if last and last["draft"] == f["draft"] and not (name and last["name"]):
        if name:
            ctx.conn.execute("update form_versions set name=%s where form_id=%s and number=%s and tenant_id=%s", (name, fid, last["number"], ctx.tenant_id))
        return last["number"]
    if ctx.conn.execute("select count(*) as n from form_versions where form_id=%s and tenant_id=%s", (fid, ctx.tenant_id)).fetchone()["n"] >= MAX_VERSIONS:
        # the oldest one nobody named makes room, never a named one and never what customers see; publishing goes on even without room
        if not ctx.conn.execute("""delete from form_versions where form_id=%(f)s and tenant_id=%(t)s and number = (select min(number) from form_versions
                                   where form_id=%(f)s and tenant_id=%(t)s and name='' and number is distinct from %(v)s) returning number""",
                                {"f": fid, "t": ctx.tenant_id, "v": f["version"]}).fetchone() and name:
            raise ApiError(422, "too_many", f"At most {MAX_VERSIONS} save points in a form. Delete one you no longer need.")
    n = (last["number"] if last else 0) + 1
    ctx.conn.execute("insert into form_versions(form_id, tenant_id, number, name, draft, made_by) values (%s,%s,%s,%s,%s,%s)", (fid, ctx.tenant_id, n, name, Jsonb(f["draft"]), ctx.user_id))
    return n


def _differs(old: dict | None, new: dict) -> dict:
    """What a version changed, in the words of its questions."""
    was, now = ({q["id"]: q for q in (d or {}).get("questions", [])} for d in (old, new))
    name = lambda q: q["label"] or q["type"]  # noqa: E731
    return {"added": [name(q) for i, q in now.items() if i not in was], "removed": [name(q) for i, q in was.items() if i not in now], "changed": [name(q) for i, q in now.items() if i in was and was[i] != q],
            "moved": [i for i in was if i in now] != [i for i in now if i in was], "other": bool(old) and any(new.get(k) != v for k, v in old.items() if k != "questions")}


def _versions(ctx: Ctx, fid: UUID):
    f = mine(ctx, fid)
    rows = ctx.conn.execute("""select v.number, v.name, v.draft, v.at, v.published_at, coalesce(u.name, '') as by from form_versions v left join users u on u.id = v.made_by and u.tenant_id = v.tenant_id
                               where v.form_id=%s and v.tenant_id=%s order by v.number""", (fid, ctx.tenant_id)).fetchall()
    return reply(ctx, {"versions": [{**{k: x[k] for k in ("number", "name", "at", "by", "published_at")}, "live": x["number"] == f["version"], **_differs(old and old["draft"], x["draft"])}
                                    for old, x in zip([None, *rows], rows)][::-1],
                       "current": next((x["number"] for x in reversed(rows) if x["draft"] == f["draft"]), None)})


@r.get("/api/forms/{fid}/versions")
def versions(fid: UUID, ctx: Ctx = Depends(read_ctx)):
    require_owner(ctx)
    return _versions(ctx, fid)


@r.post("/api/forms/{fid}/versions")
def save_point(fid: UUID, body: PointIn, ctx: Ctx = Depends(write_ctx)):
    require_owner(ctx)
    mine(ctx, fid)
    n = keep(ctx, fid, " ".join(body.name.split()))
    audit(ctx, "forms", fid, f"form save point {n} made")
    return _versions(ctx, fid)


@r.get("/api/forms/{fid}/versions/{number}")
def version(fid: UUID, number: int, ctx: Ctx = Depends(read_ctx)):
    """To go back to: the editor takes it as its next change, so that too can be undone."""
    require_owner(ctx)
    x = ctx.conn.execute("select draft from form_versions where form_id=%s and number=%s and tenant_id=%s", (fid, number, ctx.tenant_id)).fetchone()
    if not x:
        raise ApiError(404, "not_found", "save point not found")
    return reply(ctx, {"draft": Draft.model_validate(x["draft"]).model_dump()})


@r.delete("/api/forms/{fid}/versions/{number}")
def drop_version(fid: UUID, number: int, ctx: Ctx = Depends(write_ctx)):
    require_owner(ctx)
    if mine(ctx, fid)["version"] == number:
        raise ApiError(409, "live_version", "Customers see this version now. Publish another one first.")
    if not ctx.conn.execute("delete from form_versions where form_id=%s and number=%s and tenant_id=%s returning number", (fid, number, ctx.tenant_id)).fetchone():
        raise ApiError(404, "not_found", "save point not found")
    audit(ctx, "forms", fid, f"form save point {number} deleted")
    return _versions(ctx, fid)


@r.post("/api/forms/{fid}/open")
def set_open(fid: UUID, body: OpenIn, request: Request, ctx: Ctx = Depends(write_ctx)):
    require_owner(ctx)
    if not mine(ctx, fid)["published"]:
        raise ApiError(409, "not_published", "Publish the form first.")
    ctx.conn.execute("update forms set open=%s, updated_at=now() where id=%s and tenant_id=%s", (body.open, fid, ctx.tenant_id))
    audit(ctx, "forms", fid, f"form {'opened' if body.open else 'closed'}")
    return _one(ctx, fid, request)


@r.put("/api/forms/{fid}/rules")
def set_rules(fid: UUID, body: RulesIn, request: Request, ctx: Ctx = Depends(write_ctx)):
    """How long answers stay and how many a day may come. They count at once, without publishing."""
    require_owner(ctx)
    old, most = mine(ctx, fid), _plan_max(ctx.conn, ctx.tenant_id)
    if body.day_max and most is not None and body.day_max > most:
        raise ApiError(422, "over_plan", f"Your plan allows {most} answers a day. Choose a smaller number.")
    ctx.conn.execute("update forms set keep_days=%s, day_max=%s where id=%s and tenant_id=%s", (body.keep_days, body.day_max, fid, ctx.tenant_id))
    audit(ctx, "forms", fid, "form rules changed", {k: old[k] for k in ("keep_days", "day_max")}, body.model_dump())
    return _one(ctx, fid, request)


@r.delete("/api/forms/{fid}")
def remove(fid: UUID, ctx: Ctx = Depends(write_ctx)):
    require_owner(ctx)
    n = mine(ctx, fid)["answers"]
    ctx.conn.execute("delete from forms where id=%s and tenant_id=%s", (fid, ctx.tenant_id))
    storage.forget(ctx.tenant_id)
    audit(ctx, "forms", fid, f"form deleted with {n} answers")
    return reply(ctx, {"id": fid})


# ---------- answers ----------
@r.get("/api/forms/{fid}/answers")
def answers(fid: UUID, before: datetime | None = None, ctx: Ctx = Depends(read_ctx)):
    require_perm(ctx, "manage_contacts")
    mine(ctx, fid)
    now = ctx.conn.execute("select coalesce(published, draft) as form from forms where id=%s and tenant_id=%s", (fid, ctx.tenant_id)).fetchone()["form"]
    rows = ctx.conn.execute("""select a.id, a.at, a.enquiry_id, coalesce(a.name, '') as name, a.version, a.answers, p.id as party_id, p.name as customer from form_answers a
                               left join enquiries e on e.id = a.enquiry_id left join parties p on p.id = e.party_id
                               where a.form_id=%(f)s and a.tenant_id=%(t)s and (%(b)s::timestamptz is null or a.at < %(b)s) order by a.at desc, a.id limit 51""",
                            {"f": fid, "t": ctx.tenant_id, "b": before}).fetchall()
    ask = same_person.asked(ctx.conn, ctx.tenant_id, list({x["party_id"] for x in rows if x["party_id"]}))
    return reply(ctx, {"answers": [{**{k: x[k] for k in ("id", "at", "enquiry_id", "name", "version", "party_id", "customer")}, "ask_same": x["party_id"] in ask, "items": [{k: i[k] for k in ("id", "label", "type", "value", "files")} for i in x["answers"]]}
                                   for x in rows[:50]], "more": len(rows) > 50,
                       # a question that is not among an answer's items was not in the form yet: "not asked", which is something else than left empty
                       "questions": [{k: q[k] for k in ("id", "label")} for q in now["questions"]]})


MAX_PDF_ROWS = 4000  # a page of paper is drawn row by row; the spreadsheets always hold everything


def _sheet(head: list[str], table: list[list]) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Answers"
    for n, row in enumerate([head, *table], 1):
        for k, v in enumerate(row, 1):
            cell = ws.cell(n, k, v)
            if isinstance(v, str):
                cell.data_type = "s"  # words, never a formula, whatever they start with
            cell.alignment = Alignment(vertical="top", wrap_text=True)
            if n == 1:
                cell.font = Font(bold=True)
    for k, name in enumerate(head, 1):
        ws.column_dimensions[get_column_letter(k)].width = min(45, max(16, len(name) + 2))
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


@r.get("/api/forms/{fid}/export")
def export_answers(fid: UUID, format: Literal["csv", "xlsx", "pdf", "json"] = "csv", ctx: Ctx = Depends(read_ctx)):
    """All answers: one row each in a spreadsheet (csv, xlsx), one under the other to read or print (pdf), or as they are kept for another program (json)."""
    require_perm(ctx, "manage_contacts")
    form = mine(ctx, fid)
    rows = ctx.conn.execute("""select a.at at time zone t.time_zone as at, a.name, a.version, a.answers from form_answers a join tenants t on t.id = a.tenant_id
                               where a.form_id=%s and a.tenant_id=%s order by a.at desc, a.id""", (fid, ctx.tenant_id)).fetchall()
    said = lambda i: i["value"] or (f"{len(i['files'])} picture(s)" if i["files"] else "")  # noqa: E731
    if format == "json":
        data, kind = json.dumps({"form": {"id": str(fid), "title": form["draft"]["title"]}, "answers": [{"at": f"{x['at']:%Y-%m-%dT%H:%M:%S}", "name": x["name"], "version": x["version"], "answers": [
            {"question_id": i["id"], "question": i["label"], "type": i["type"], "value": i["value"], "pictures": len(i["files"]), **({"picks": i["picks"]} if i.get("picks") else {})} for i in x["answers"]]}
            for x in rows]}, ensure_ascii=False, indent=2).encode(), "application/json"
    elif format == "pdf":
        lines, shown = [], 0
        for x in rows:
            if len(lines) + len(x["answers"]) > MAX_PDF_ROWS:
                break
            shown += 1
            who = f"{x['at']:%Y-%m-%d %H:%M}\n{x['name'] or ''}".strip()
            # a very long answer goes on in the next row: one row cannot be taller than the page
            parts = [(i["label"] if not n else "", part) for i in x["answers"] for n, part in enumerate(_pages(said(i)))]
            lines += [[who if not n else "", *p] for n, p in enumerate(parts)] or [[who, "", ""]]
        about = f"{len(rows)} answers" if shown == len(rows) else f"The newest {shown} of {len(rows)} answers. Export to Excel or CSV for all of them."
        data, kind = quote_pdf.table_pdf(form["draft"]["title"] or "Form", about, ["Date and name", "Question", "Answer"], lines, [45 * mm, 80 * mm, None]), "application/pdf"
    else:
        cols, table = {}, []  # a column is a question, by its id: with its newest words, whatever version it was answered in
        for x in rows:
            row = {}
            for i in x["answers"]:
                key = i["id"]
                cols.setdefault(key, i["label"])
                row[key] = float(i["value"]) if format == "xlsx" and i["type"] == "number" and i["value"] else said(i)
            table.append((x, row))
        head, table = ["Date", "Name", "Version", *cols.values()], [[x["at"].replace(microsecond=0), x["name"] or "", x["version"], *(row.get(k, "(not asked)") for k in cols)] for x, row in table]
        if format == "xlsx":
            data, kind = _sheet(head, table), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        else:
            out = io.StringIO()
            csv.writer(out).writerows([[f"{v:%Y-%m-%d %H:%M}" if isinstance(v, datetime) else safe(v) for v in row] for row in [head, *table]])
            data, kind = out.getvalue().encode("utf-8-sig"), "text/csv; charset=utf-8"
    audit(ctx, "forms", fid, f"{len(rows)} form answers exported as {format}")
    return Response(data, media_type=kind, headers={"Content-Disposition": f'attachment; filename="form-{form["slug"]}.{format}"'})


def _pages(text: str) -> list[str]:
    """Pieces of at most 30 lines and 1200 characters."""
    out = [""]
    for line in text.split("\n"):
        if out[-1].count("\n") >= 29 or out[-1] and len(out[-1]) + len(line) > 1200:
            out.append("")
        out[-1] += ("\n" if out[-1] else "") + line
    return out


@r.delete("/api/forms/answers/{aid}")
def remove_answer(aid: UUID, ctx: Ctx = Depends(write_ctx)):
    require_perm(ctx, "manage_contacts")
    if not ctx.conn.execute("delete from form_answers where id=%s and tenant_id=%s returning id", (aid, ctx.tenant_id)).fetchone():
        raise ApiError(404, "not_found", "answer not found")
    storage.forget(ctx.tenant_id)
    audit(ctx, "form_answers", aid, "form answer deleted")
    return reply(ctx, {"id": aid})


@r.get("/api/forms/files/{file_id}")
def picture(file_id: UUID, ctx: Ctx = Depends(read_ctx)):
    require_perm(ctx, "manage_contacts")
    x = ctx.conn.execute("select data from form_files where id=%s and tenant_id=%s", (file_id, ctx.tenant_id)).fetchone()
    if not x:
        raise ApiError(404, "not_found", "no picture")
    return Response(bytes(x["data"]), media_type="image/webp")


# ---------- the editor's page ----------
@r.get("/builder", include_in_schema=False)
@r.get("/builder/", include_in_schema=False)
def builder():
    if not BUILDER.is_file():
        raise HTTPException(404, "Not Found")
    return FileResponse(BUILDER, headers={"Cache-Control": "no-cache"})
