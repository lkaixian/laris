"""Opportunity board rules: the fixed lists, the free-text check, and the ranking of matched SMEs. No model is called; a rank comes from stored facts only."""
import re

CATEGORIES = {
    "signage": "Signage and printing", "metal": "Metal fabrication and cable trays", "packaging": "Packaging", "fitout": "Woodwork and fit-out",
    "electrical": "Electrical and cabling", "prototyping": "3D printing and prototyping", "labels": "Labels and stickers", "textiles": "Uniforms and textiles",
    "food": "Food and catering", "cleaning": "Cleaning and facility supplies", "logistics": "Delivery and logistics", "other": "Other",
}
LOCATIONS = {"johor_bahru": "Johor Bahru", "kulai": "Kulai", "pontian": "Pontian", "kota_tinggi": "Kota Tinggi", "batu_pahat": "Batu Pahat", "muar": "Muar",
             "kluang": "Kluang", "segamat": "Segamat", "mersing": "Mersing", "tangkak": "Tangkak", "other_johor": "Elsewhere in Johor"}
MAX_TAGS = 10
MAX_MATCHES = 20
POST_DAYS = 60           # a posting may ask up to 60 days ahead, so the buyer's manage link (MANAGE_DAYS) outlives it
VERIFY_HOURS = 48        # the email link works for two days
MANAGE_DAYS = 60         # the buyer's private link
# no markup, no links or bare domains (wa.me, t.me, bit.ly), no email address, no phone-length digit run, no control or bidi characters:
# contact details reach a business only through a sent quote
BAD_TEXT = re.compile(r"<|>|&[a-z#0-9]+;|https?:|www\.|@|\w\.[a-z]{2,}\b|\d[\d\s-]{6,}\d|[\x00-\x08\x0b-\x1f\x7f​-‏‪-‮⁦-⁩]", re.I)


def clean(value: str) -> str:
    """One line of plain words. Markup, links and control characters are refused (a post is shown to other businesses and in emails)."""
    v = " ".join(value.split())
    if BAD_TEXT.search(v):
        raise ValueError("no links, contact details, tags or special characters, please")
    if len(v) < 2:
        raise ValueError("too short")
    return v


def rank(post: dict, cands: list[dict]) -> list[dict]:
    """cands: {tenant_id, msic, sgd (bool), score (int|None), quote_minutes (int|None)}. Best first, at most MAX_MATCHES:
    exact MSIC match, then SGD capability when the buyer accepts SGD, then the readiness score, then the faster quote turnaround, then the id (a fixed tie-break)."""
    wants_sgd = "SGD" in post["currencies"]
    key = lambda c: (not (post.get("msic") and c["msic"] == post["msic"]), not (wants_sgd and c["sgd"]), -(c["score"] or 0),
                     c["quote_minutes"] is None, c["quote_minutes"] or 0, str(c["tenant_id"]))
    return sorted(cands, key=key)[:MAX_MATCHES]
