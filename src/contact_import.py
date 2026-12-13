"""Customer import: CSV / XLSX / vCard -> clean rows -> duplicate check. Pure functions, no database, no network.
Phone numbers become +60... (Malaysian default); a number that is not Malaysian keeps its own +country code."""
import csv
import io
import re

from . import tabular

MAX_ROWS = 5000
CTRL = re.compile(r"[\x00-\x1f\x7f]+")
EMAIL = re.compile(r"^[^@\s]{1,64}@[^@\s]+\.[^@\s]{2,}$")
# header text (lower case, letters and digits only) -> field. English and Malay.
HEADERS = {
    "name": "name nama fullname namapenuh customer customername pelanggan namapelanggan contactname",
    "phone": "phone telephone tel mobile mobileno phoneno hp handphone telefon notelefon notel nombortelefon whatsapp bimbit notelefonbimbit contact",
    "email": "email emailaddress emel alamatemel emailaddr",
    "address": "address alamat alamatsurat",
    "company": "company companyname syarikat namasyarikat organization organisation org",
}
FIELD_OF = {h: f for f, hs in HEADERS.items() for h in hs.split()}


class Unreadable(ValueError):
    """The file cannot be read as contacts (message is safe to show)."""


def clean(v) -> str:
    return " ".join(CTRL.sub(" ", str(v or "")).split())


def phone(raw: str) -> str | None:
    """+60123456789 for 012-345 6789, (012) 345 6789, 60123456789, 0060..; None when it is not a usable number."""
    s = clean(raw)
    if not s or not any(ch.isdigit() for ch in s):
        return None
    s = re.sub(r"\(0\)", "", s)  # "+60 (0)12..." writes the trunk zero in brackets
    plus = s.lstrip().startswith("+")
    d = re.sub(r"\D", "", s)
    if plus:
        pass
    elif d.startswith("00"):
        d = d[2:]
    elif d.startswith("0"):
        d = "60" + d[1:]
    elif d.startswith("1") and 9 <= len(d) <= 10:  # 12-345 6789: the leading 0 was lost (Excel does this)
        d = "60" + d
    elif not d.startswith("60"):
        return None
    return f"+{d}" if 8 <= len(d) <= 15 else None


def _row(name="", phones=(), email="", address="", company="") -> dict:
    return {"name": clean(name), "phones": [clean(p) for p in phones if clean(p)], "email": clean(email), "address": clean(address), "company": clean(company)}


def _from_table(rows: list[list[str]]) -> list[dict]:
    rows = [r for r in rows if any(clean(c) for c in r)]
    if not rows:
        raise Unreadable("the file has no rows")
    cols: dict[str, list[int]] = {}
    for i, h in enumerate(rows[0]):
        f = FIELD_OF.get(re.sub(r"[^a-z0-9]", "", clean(h).lower()))
        if f:
            cols.setdefault(f, []).append(i)
    if "name" not in cols:
        raise Unreadable("no Name column found: put a header row first with Name (or Nama), Phone (or No. Telefon), Email (or Emel), Address (or Alamat)")
    get = lambda r, f: [r[i] for i in cols.get(f, []) if i < len(r)]  # noqa: E731
    return [_row((get(r, "name") or [""])[0], get(r, "phone"), (get(r, "email") or [""])[0], (get(r, "address") or [""])[0], (get(r, "company") or [""])[0])
            for r in rows[1:]]


def _unescape(v: str) -> str:
    return v.replace("\\n", " ").replace("\\N", " ").replace("\\,", ",").replace("\\;", ";").replace("\\\\", "\\")


def from_vcard(text: str) -> list[dict]:
    """Several TEL lines are all kept. Folded lines (next line starts with a space or tab) are joined first."""
    text = re.sub(r"\r?\n[ \t]", "", text)
    out, cur = [], None
    for line in text.splitlines():
        u = line.strip().upper()
        if u == "BEGIN:VCARD":
            cur = {"fn": "", "n": "", "tel": [], "email": "", "adr": "", "org": ""}
        elif u == "END:VCARD" and cur is not None:
            name = cur["fn"] or cur["n"]
            out.append(_row(name, cur["tel"], cur["email"], cur["adr"], cur["org"]))
            cur = None
        elif cur is not None and ":" in line:
            key, _, val = line.partition(":")
            k = key.split(";")[0].split(".")[-1].upper()
            val = _unescape(val)
            if k == "FN":
                cur["fn"] = val
            elif k == "N":
                p = [x for x in val.split(";")]
                cur["n"] = " ".join(x for x in (p[3:4] + p[1:2] + p[2:3] + p[0:1]) if x.strip())  # prefix, given, middle, family
            elif k == "TEL":
                cur["tel"].append(val)
            elif k == "EMAIL" and not cur["email"]:
                cur["email"] = val
            elif k == "ADR" and not cur["adr"]:
                cur["adr"] = ", ".join(x for x in val.split(";") if x.strip())
            elif k == "ORG" and not cur["org"]:
                cur["org"] = val.replace(";", " ")
    return out


def parse(data: bytes, filename: str | None = None, declared: str | None = None) -> tuple[list[dict], bool]:
    """(rows, truncated). Raises Unreadable. Binary garbage is refused before any parsing."""
    head = data[:4096]
    if data.lstrip().upper().startswith(b"BEGIN:VCARD"):
        rows, cut = from_vcard(tabular._decode(data)), False
    else:
        mime = tabular.sniff(data, filename, declared)
        if mime == tabular.XLSX:
            try:
                text = tabular.to_text(data, mime)
            except Exception as e:
                raise Unreadable("could not read that Excel file") from e
            cut = "[truncated" in text
            first = text.split("\n## sheet:")[0]  # the first sheet only: a later sheet's header row would become a customer
            rows = _from_table([x.split("\t") for x in first.split("\n") if x and not x.startswith(("## sheet:", "[truncated"))])
        elif mime == "text/csv" and b"\x00" not in head:
            try:
                rows, cut = _from_table(list(csv.reader(io.StringIO(tabular._decode(data)), _dialect(data)))), False
            except csv.Error as e:  # a cell over the reader's field limit
                raise Unreadable("could not read that CSV file") from e
        else:
            raise Unreadable("send a CSV, Excel (.xlsx) or vCard (.vcf) file")
    rows = [r for r in rows if r["name"] or r["phones"] or r["email"]]
    if not rows:
        raise Unreadable("no contacts found in that file")
    return rows[:MAX_ROWS], cut or len(rows) > MAX_ROWS


def _dialect(data: bytes):
    try:
        return csv.Sniffer().sniff(tabular._decode(data)[:4096], delimiters=",;\t")
    except csv.Error:
        return csv.excel


def prepare(rows: list[dict], existing: list[dict]) -> list[dict]:
    """Validate each row and find duplicates. `existing` are the business's customers (id, name, contact, email).
    A duplicate is the same phone or e-mail (or exact name) as an existing customer or as an earlier row of the same file."""
    by_phone, by_mail, by_name = {}, {}, {}
    for x in existing:
        p = None if re.search(r"[A-Za-z]", x["contact"] or "") else phone(x["contact"] or "")  # "tg:123456789" is a chat id, not a number
        if p:
            by_phone.setdefault(p, x)
        if x["email"]:
            by_mail.setdefault(x["email"].lower(), x)
        by_name.setdefault(x["name"], x)
    seen_phone, seen_mail, seen_name = {}, {}, {}
    out = []
    for n, r in enumerate(rows, 1):
        given = clean(r.get("notes"))  # a row sent back from the preview already carries its notes
        r = _row(r.get("name"), r.get("phones") or ([r["phone"]] if r.get("phone") else []), r.get("email"), r.get("address"), r.get("company"))
        errors, warnings = [], []
        phones = []
        for raw in r["phones"]:
            p = phone(raw)
            if p and p not in phones:
                phones.append(p)
            elif not p:
                warnings.append(f"phone '{raw[:30]}' not recognised")
        email = r["email"]
        if email and not EMAIL.match(email):
            warnings.append(f"email '{email[:40]}' looks wrong and was left out")
            email = ""
        if not r["name"]:
            errors.append("no name")
        elif len(r["name"]) > 120:
            errors.append("name is over 120 characters")
        if len(r["address"]) > 400:
            warnings.append("address cut to 400 characters")
        notes = []
        if given:
            notes.append(given)
        if r["company"]:
            notes.append(f"Company: {r['company']}")
        if len(phones) > 1:
            notes.append("Other numbers: " + ", ".join(phones[1:]))
        dup = None
        if not errors:
            hit = next(((k, v) for k, v in (("phone", by_phone.get(phones[0]) if phones else None), ("email", by_mail.get(email.lower()) if email else None),
                                             ("name", by_name.get(r["name"]))) if v), None)
            if hit:
                dup = {"kind": hit[0], "existing_id": str(hit[1]["id"]), "with": hit[1]["name"]}
            else:
                first = next(((k, v) for k, v in (("phone", seen_phone.get(phones[0]) if phones else None), ("email", seen_mail.get(email.lower()) if email else None),
                                                  ("name", seen_name.get(r["name"]))) if v), None)
                if first:
                    dup = {"kind": first[0], "in_file": first[1]}
            if phones:
                seen_phone.setdefault(phones[0], n)
            if email:
                seen_mail.setdefault(email.lower(), n)
            seen_name.setdefault(r["name"], n)
        out.append({"n": n, "name": r["name"], "phone": phones[0] if phones else "", "email": email, "address": r["address"][:400],
                    "notes": "; ".join(notes)[:2000], "errors": errors, "warnings": warnings, "dup": dup})
    return out
