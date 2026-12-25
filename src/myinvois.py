"""LHDN MyInvois e-invoice: build the UBL 2.1 JSON document (version 1.0, unsigned) from an issued invoice or credit note, check it for what the tax
authority rejects, and talk to the MyInvois API (login, submit, status, cancel). Pure builders; the HTTP client takes an injectable httpx client, so tests
never touch the network.

What is built: invoice (type 01) and credit note (02) documents, consolidated e-invoices for walk-in sales (buyer EI00000000010, one line per sale),
a pre-submission check that names every missing field in plain words, document hash and base64 packing as the submission API wants them, login as an
intermediary on behalf of the taxpayer's TIN, submit, poll and cancel.
Limits stated plainly:
  * Version 1.0 is unsigned and still accepted: LHDN will announce a date to retire it (sdk.myinvois.hasil.gov.my/types and /faq, read 2026-12-25). Version 1.1
    (digital signature with an organisation certificate from a Malaysian CA) is NOT built; one certificate of ours could sign for every business.
  * An invoice's lines are frozen without a per-line SST rate (only the document's SST total), so the SST is spread over the lines in proportion to their
    value, to the cent, and the lines add up to the frozen SST total exactly. A document with different rates on different lines is therefore sent with
    one blended rate per line.
  * Run against LHDN's pre-production (sandbox) environment first. The code lists below (states, units, classification) are the common ones; a rarely used
    value must be added.
Money is Decimal rounded half up to the cent; numbers go into the JSON as numbers, never strings."""
import base64
import hashlib
import json
import logging
import re
import time
from collections import deque
from datetime import datetime, timezone
from decimal import ROUND_HALF_UP, Decimal

import httpx

SANDBOX = "https://preprod-api.myinvois.hasil.gov.my"
PRODUCTION = "https://api.myinvois.hasil.gov.my"
PORTAL, PORTAL_SANDBOX = "https://myinvois.hasil.gov.my", "https://preprod.myinvois.hasil.gov.my"
CANCEL_HOURS = 72   # after LHDN marks a document valid
GENERAL_PUBLIC_TIN = "EI00000000010"   # a consolidated e-invoice for buyers who did not ask for their own
FOREIGN_BUYER_TIN = "EI00000000020"
CENT = Decimal("0.01")
MAX_DOC_BYTES = 300_000
TYPE_CODES = {"invoice": "01", "credit_note": "02", "refund_note": "04", "self_billed": "11"}  # 11 = self-billed invoice (to verify with LHDN, config/crossborder_rules.yaml)
STATES = {"01": "Johor", "02": "Kedah", "03": "Kelantan", "04": "Melaka", "05": "Negeri Sembilan", "06": "Pahang", "07": "Pulau Pinang", "08": "Perak", "09": "Perlis",
          "10": "Selangor", "11": "Terengganu", "12": "Sabah", "13": "Sarawak", "14": "Kuala Lumpur", "15": "Labuan", "16": "Putrajaya", "17": "Not Applicable"}
UNITS = {"pcs": "C62", "pc": "C62", "unit": "C62", "lot": "C62", "kg": "KGM", "g": "GRM", "m": "MTR", "cm": "CMT", "sqft": "FTK", "sqm": "MTK", "sheet": "SHT", "set": "SET",
         "box": "BX", "roll": "RO", "hour": "HUR", "day": "DAY", "month": "MON", "l": "LTR", "litre": "LTR", "pack": "PA"}
TAX_TYPES = {"01": "Sales Tax", "02": "Service Tax"}
CLASS_OTHERS, CLASS_CONSOLIDATED = "022", "004"


ID_TYPES = ("BRN", "NRIC", "PASSPORT", "ARMY")
VALIDATE_PER_MINUTE = 50  # LHDN's SDK limits "Validate Taxpayer's TIN" to 60 calls a minute per client id; stay under it (integration-practices page, 2026-12-25)
TIN_URL = re.compile(r"(/taxpayer/validate/)([^/?\s\"]+)\?idType=([A-Z]+)&idValue=([^&\s\"]+)")


def mask(value) -> str:
    """All but the last four characters hidden, for logs and screens: a TIN or an ID number is never written out in full."""
    v = str(value or "")
    return "*" * max(0, len(v) - 4) + v[-4:]


class _MaskUrls(logging.Filter):
    """httpx logs every request URL at INFO. A taxpayer check carries the TIN and the ID number in the URL, so mask them before any handler sees them."""
    def filter(self, record: logging.LogRecord) -> bool:
        try:
            msg = record.getMessage()
        except Exception:
            return True
        if "/taxpayer/validate/" in msg:
            record.msg, record.args = TIN_URL.sub(lambda m: f"{m[1]}{mask(m[2])}?idType={m[3]}&idValue={mask(m[4])}", msg), ()
        return True


logging.getLogger("httpx").addFilter(_MaskUrls())


class EInvoiceError(RuntimeError):
    """Raised by the client; `code` is stable for the screen, message is safe to show."""
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def clean_tin(value) -> str:
    """A TIN the way LHDN's FAQ wants it: capitals, no spaces; IG for a person (it replaced OG and SG); no zeros straight after a company's letters."""
    v = re.sub(r"[\s-]", "", str(value or "")).upper()
    v = re.sub(r"^[OS]G(?=\d)", "IG", v)
    return re.sub(r"^(CS|FA|PT|TA|TC|TN|TR|TP|LE|C|D|F|J)0+(?=\d)", r"\1", v)


def share_url(uuid: str | None, long_id: str | None, production: bool) -> str | None:
    """LHDN's own public page for a valid document: what the QR on the invoice opens. LHDN gives the long id only to valid documents."""
    return f"{PORTAL if production else PORTAL_SANDBOX}/{uuid}/share/{long_id}" if uuid and long_id else None


def q(x) -> Decimal:
    return Decimal(str(x)).quantize(CENT, ROUND_HALF_UP)


def num(x) -> float:
    return float(q(x))


def _v(value, **attrs):
    return {"_": value, **attrs}


def _one(value, **attrs):
    return [_v(value, **attrs)]


def unit_code(uom: str | None) -> str:
    return UNITS.get((uom or "").strip().lower(), "C62")


def allocate_tax(amounts: list[Decimal], tax_total: Decimal) -> list[Decimal]:
    """Split tax_total over lines in proportion to their value, to the cent, so the parts add up to tax_total exactly (the last line takes the rounding)."""
    amounts = [q(a) for a in amounts]
    base = sum(amounts, Decimal(0))
    if not amounts or not tax_total or base <= 0:
        return [Decimal("0.00")] * len(amounts)
    out = [q(a * tax_total / base) for a in amounts]
    out[-1] = q(tax_total - sum(out[:-1], Decimal(0)))
    return out


# ---------------------------------------------------------------- the pre-submission check
def problems(supplier: dict, buyer: dict, *, consolidated: bool = False) -> list[str]:
    """Everything LHDN would reject for a missing or malformed party field, as sentences for the owner. Empty = ready."""
    out = []

    def need(p, key, label, who):
        if not (str(p.get(key) or "").strip()):
            out.append(f"{who}: {label} is missing")
    for key, label in (("name", "registered name"), ("tin", "Tax Identification Number (TIN)"), ("brn", "business registration number (SSM)"), ("msic", "MSIC business activity code"),
                       ("address", "address"), ("postcode", "postcode"), ("city", "city"), ("phone", "phone number")):
        need(supplier, key, label, "Your business")
    if supplier.get("msic") and not re.fullmatch(r"\d{5}", str(supplier["msic"]).strip()):
        out.append("Your business: the MSIC code is five digits, like 47911")
    if supplier.get("state") and str(supplier["state"]) not in STATES:
        out.append("Your business: the state code is not one LHDN knows (01 to 17)")
    elif not supplier.get("state"):
        out.append("Your business: state is missing")
    if supplier.get("tin") and not re.fullmatch(r"[A-Z0-9]{6,20}", str(supplier["tin"]).strip().upper()):
        out.append("Your business: the TIN should be letters and digits only, like C1234567890")
    # State 17 has been refused outside consolidated e-invoices and foreign parties since 30 April 2026
    if str(supplier.get("state")) == "17" and not consolidated:
        out.append("Your business: choose the state your business is in. LHDN no longer takes \"Not Applicable\" here")
    for p, who in ((supplier, "Your business"), ({} if consolidated else buyer, "The customer")):
        if re.fullmatch(r"(CS|FA|PT|TA|TC|TN|TR|TP|LE|C|D|F|J)\d*[1-9]", str(p.get("tin") or "").strip().upper()):
            out.append(f"{who}: a company's TIN ends with 0. Check it against the LHDN letter")
    if not consolidated:
        need(buyer, "name", "name", "The customer")
        if not (str(buyer.get("tin") or "").strip()):
            out.append("The customer: TIN is missing (ask them for it, or issue a consolidated e-invoice at month end if they are a walk-in)")
        elif not re.fullmatch(r"[A-Z0-9]{6,20}", str(buyer["tin"]).strip().upper()):
            out.append("The customer: the TIN should be letters and digits only")
        need(buyer, "address", "address", "The customer")
        for key, label in (("postcode", "postcode"), ("city", "city")):
            need(buyer, key, label, "The customer")
        if not buyer.get("state") or str(buyer["state"]) not in STATES:
            out.append("The customer: state is missing or not a valid code (01 to 17)")
        elif str(buyer["state"]) == "17" and str(buyer.get("country3") or "MYS") == "MYS":
            out.append("The customer: choose their state. LHDN no longer takes \"Not Applicable\" for a customer in Malaysia")
    return out


# ---------------------------------------------------------------- the document
def _party(p: dict, *, supplier: bool, general: bool = False) -> list:
    tin = GENERAL_PUBLIC_TIN if general else str(p.get("tin") or "").strip().upper()
    ids = [{"ID": _one(tin, schemeID="TIN")},
           {"ID": _one("NA" if general else str(p.get("brn") or "NA").strip(), schemeID="BRN")},
           {"ID": _one(str(p.get("sst_no") or "NA").strip() or "NA", schemeID="SST")},
           {"ID": _one("NA", schemeID="TTX")}]
    addr_lines = [{"Line": _one(l)} for l in (str(p.get("address") or "NA").strip() or "NA").replace("\r", "").split("\n")[:3]] or [{"Line": _one("NA")}]
    party = {"PartyIdentification": ids,
             "PostalAddress": [{"CityName": _one(str(p.get("city") or "NA")), "PostalZone": _one(str(p.get("postcode") or "NA")),
                                "CountrySubentityCode": _one(str(p.get("state") or "17")), "AddressLine": addr_lines,
                                "Country": [{"IdentificationCode": [_v(str(p.get("country3") or "MYS"), listID="ISO3166-1", listAgencyID="6")]}]}],
             "PartyLegalEntity": [{"RegistrationName": _one("General Public" if general else str(p.get("name") or "NA"))}],
             "Contact": [{"Telephone": _one(str(p.get("phone") or "NA")), "ElectronicMail": _one(str(p.get("email") or "NA"))}]}
    if supplier:
        party = {"IndustryClassificationCode": [_v(str(p.get("msic") or ""), name=str(p.get("msic_desc") or "Business activity"))], **party}
    return [{"Party": [party]}]


def build(*, kind: str, doc_no: str, supplier: dict, buyer: dict | None, lines: list[dict], tax_total, tax_type: str = "01", currency: str = "MYR",
          now: datetime | None = None, consolidated: bool = False, original: dict | None = None, note: str | None = None,
          classification: str | None = None, fx_rate=None) -> dict:
    """The MyInvois document. lines: [{description, qty, uom, unit_price, discount_pct, amount}] as frozen on the invoice (amount is the line total before SST).
    tax_total: the SST of the whole document (None or 0 = none). original: {uuid, no} of the invoice a credit note is against. now: the issue time (UTC)."""
    if kind not in TYPE_CODES:
        raise ValueError(f"unknown document kind {kind!r}")
    if kind in ("credit_note", "refund_note") and not (original and original.get("uuid") and original.get("no")):
        raise EInvoiceError("no_original", "a credit note needs the LHDN reference of the invoice it is against (submit that invoice first)")
    now = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    real = [l for l in lines if not l.get("is_header")]
    if not real:
        raise EInvoiceError("no_lines", "the document has no lines")
    amounts = [q(l["amount"]) for l in real]
    tax = q(tax_total or 0)
    taxes = allocate_tax(amounts, tax)
    net = sum(amounts, Decimal(0))
    cur = (currency or "MYR").upper()
    cat = tax_type if tax > 0 else "06"
    if cat not in ("06", *TAX_TYPES):
        raise ValueError("unknown tax type")

    def money(x):
        return [_v(num(x), currencyID=cur)]

    inv_lines = []
    for i, (l, a, t) in enumerate(zip(real, amounts, taxes), 1):
        qty = Decimal(str(l["qty"] if l.get("qty") is not None else 1))
        price = Decimal(str(l.get("unit_price") or 0))
        gross = q(qty * price)
        disc = q(gross - a)
        rate = (t / a * 100).quantize(CENT, ROUND_HALF_UP) if a > 0 and t > 0 else Decimal("0.00")
        line = {"ID": _one(str(i)), "InvoicedQuantity": [_v(float(qty), unitCode=unit_code(l.get("uom")))],  # every document type uses the Invoice layout in MyInvois
                "LineExtensionAmount": money(a),
                "TaxTotal": [{"TaxAmount": money(t), "TaxSubtotal": [{"TaxableAmount": money(a), "TaxAmount": money(t),
                                                                       "Percent": [_v(float(rate))] if t > 0 else [],
                                                                       "TaxCategory": [{"ID": _one(cat), "TaxScheme": [{"ID": [_v("OTH", schemeID="UN/ECE 5153", schemeAgencyID="6")]}]}]}]}],
                "Item": [{"CommodityClassification": [{"ItemClassificationCode": [_v(CLASS_CONSOLIDATED if consolidated else (classification or CLASS_OTHERS), listID="CLASS")]}],
                          "Description": _one(re.sub(r"\s+", " ", str(l.get("description") or "Item")).strip()[:300])}],
                "Price": [{"PriceAmount": money(price)}], "ItemPriceExtension": [{"Amount": money(gross)}]}
        if disc > 0:
            line["AllowanceCharge"] = [{"ChargeIndicator": [_v(False)], "AllowanceChargeReason": _one("Discount"), "Amount": money(disc)}]
        if not t > 0:
            line["TaxTotal"][0]["TaxSubtotal"][0].pop("Percent")
        inv_lines.append(line)

    inv = {"ID": _one(doc_no), "IssueDate": _one(now.strftime("%Y-%m-%d")), "IssueTime": _one(now.strftime("%H:%M:%SZ")),
           "InvoiceTypeCode": [_v(TYPE_CODES[kind], listVersionID="1.0")], "DocumentCurrencyCode": _one(cur), "TaxCurrencyCode": _one(cur)}
    if fx_rate and cur != "MYR":  # an amount in a foreign currency carries the rate to ringgit (MYR per 1 unit)
        inv["TaxExchangeRate"] = [{"CalculationRate": _one(float(Decimal(str(fx_rate)))), "SourceCurrencyCode": _one(cur), "TargetCurrencyCode": _one("MYR")}]
    if kind in ("credit_note", "refund_note"):
        inv["BillingReference"] = [{"InvoiceDocumentReference": [{"UUID": _one(original["uuid"]), "ID": _one(original["no"])}]}]
    if note:
        inv["Note"] = _one(note[:300])
    inv["AccountingSupplierParty"] = _party(supplier, supplier=True)
    inv["AccountingCustomerParty"] = _party(buyer or {}, supplier=False, general=consolidated)
    inv["TaxTotal"] = [{"TaxAmount": money(tax), "TaxSubtotal": [{"TaxableAmount": money(net), "TaxAmount": money(tax),
                                                                  "TaxCategory": [{"ID": _one(cat), "TaxScheme": [{"ID": [_v("OTH", schemeID="UN/ECE 5153", schemeAgencyID="6")]}]}]}]}]
    inv["LegalMonetaryTotal"] = [{"LineExtensionAmount": money(net), "TaxExclusiveAmount": money(net), "TaxInclusiveAmount": money(net + tax),
                                  "PayableAmount": money(net + tax)}]
    inv["InvoiceLine"] = inv_lines
    return {"_D": "urn:oasis:names:specification:ubl:schema:xsd:Invoice-2", "_A": "urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2",
            "_B": "urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2", "Invoice": [inv]}


def totals(doc: dict) -> dict:
    """The money of a built document, read back from it (what the tests and the preview screen check)."""
    inv = doc["Invoice"][0]
    m = inv["LegalMonetaryTotal"][0]
    return {"net": q(m["TaxExclusiveAmount"][0]["_"]), "tax": q(inv["TaxTotal"][0]["TaxAmount"][0]["_"]), "payable": q(m["PayableAmount"][0]["_"])}


def pack(doc: dict) -> dict:
    """One entry of the submission request: the document's minified JSON as base64, with its SHA-256 over the same bytes."""
    raw = json.dumps(doc, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    if len(raw) > MAX_DOC_BYTES:
        raise EInvoiceError("too_big", "the document is larger than LHDN accepts (300 KB); split it")
    return {"format": "JSON", "documentHash": hashlib.sha256(raw).hexdigest(), "codeNumber": doc["Invoice"][0]["ID"][0]["_"], "document": base64.b64encode(raw).decode()}


# ---------------------------------------------------------------- the API client
class Client:
    """MyInvois API as an intermediary: one login for the platform, `onbehalfof` the business's TIN on every call. http is an httpx.Client (a MockTransport in tests)."""

    def __init__(self, client_id: str, client_secret: str, *, production: bool = False, http: httpx.Client | None = None, clock=time.monotonic):
        self.id, self.secret, self.base = client_id, client_secret, PRODUCTION if production else SANDBOX
        self.http, self.clock = http or httpx.Client(timeout=30), clock
        self._tok: dict[str, tuple[str, float]] = {}
        self._validations: deque[float] = deque()

    def _call(self, method: str, path: str, **kw) -> httpx.Response:
        try:
            resp = self.http.request(method, self.base + path, **kw)
        except httpx.HTTPError as e:
            raise EInvoiceError("unreachable", "LHDN MyInvois could not be reached. Try again in a few minutes.") from e
        return resp

    def token(self, tin: str) -> str:
        hit = self._tok.get(tin)
        if hit and self.clock() < hit[1]:
            return hit[0]
        resp = self._call("POST", "/connect/token", data={"client_id": self.id, "client_secret": self.secret, "grant_type": "client_credentials", "scope": "InvoicingAPI"},
                          headers={"onbehalfof": tin})
        if resp.status_code in (400, 401, 403):
            raise EInvoiceError("login_refused", "LHDN refused the login. Check the MyInvois client id and secret, and that the business has authorised the intermediary.")
        if resp.status_code != 200:
            raise EInvoiceError("login_failed", f"LHDN login failed (HTTP {resp.status_code}). Try again later.")
        j = resp.json()
        self._tok[tin] = (j["access_token"], self.clock() + max(60, int(j.get("expires_in", 3600)) - 60))
        return j["access_token"]

    def _auth(self, tin: str) -> dict:
        return {"Authorization": f"Bearer {self.token(tin)}", "onbehalfof": tin}

    def validate_tin(self, tin: str, id_type: str, id_value: str, *, on_behalf_of: str | None = None) -> dict:
        """LHDN "Validate Taxpayer's TIN": is this TIN registered to this ID (for a company, its SSM number)? Since 1 Aug 2026 LHDN also checks the BRN against the TIN,
        so a valid answer confirms the pair. on_behalf_of: the business asking (its own TIN); a check of the business itself leaves it out.
        -> {result: valid | not_found | invalid_input, message}. Anything else (rate limit, login, outage) raises EInvoiceError and stores nothing."""
        if id_type not in ID_TYPES:
            raise ValueError(f"id_type must be one of {', '.join(ID_TYPES)}")
        now = self.clock()
        while self._validations and now - self._validations[0] >= 60:
            self._validations.popleft()
        if len(self._validations) >= VALIDATE_PER_MINUTE:
            raise EInvoiceError("rate_limited", "LHDN allows only so many checks a minute. Try again in a minute.")
        self._validations.append(now)
        asker = on_behalf_of or tin
        resp = self._call("GET", f"/api/v1.0/taxpayer/validate/{tin}", params={"idType": id_type, "idValue": id_value}, headers=self._auth(asker))
        if resp.status_code == 200:
            return {"result": "valid", "message": "LHDN confirms this tax number belongs to this registration number."}
        if resp.status_code == 404:
            return {"result": "not_found", "message": "LHDN has no taxpayer with this tax number and registration number together. Check both against the SSM and LHDN records."}
        if resp.status_code == 400:
            return {"result": "invalid_input", "message": "LHDN could not read the tax number or the registration number. Check the spelling and the length."}
        if resp.status_code == 429:
            raise EInvoiceError("rate_limited", "LHDN asked us to slow down. Try again in a minute.")
        raise EInvoiceError("validate_failed", f"LHDN could not check the number just now (HTTP {resp.status_code}). Try again later.")

    def submit(self, tin: str, docs: list[dict]) -> dict:
        """-> {submissionUid, accepted: [{uuid, invoiceCodeNumber}], rejected: [{invoiceCodeNumber, error}]}"""
        resp = self._call("POST", "/api/v1.0/documentsubmissions", json={"documents": docs}, headers=self._auth(tin))
        if 200 <= resp.status_code < 300:  # LHDN: take any 20x as received, sending again makes a duplicate
            j = resp.json()
            return {"submissionUid": j.get("submissionUid"), "accepted": j.get("acceptedDocuments") or [], "rejected": j.get("rejectedDocuments") or []}
        if resp.status_code == 429:
            raise EInvoiceError("rate_limited", "LHDN asked us to slow down. Try again in a minute.")
        if resp.status_code == 403:
            raise EInvoiceError("rejected", "LHDN did not let LARIS send for this business. In the MyInvois portal, add LARIS as an intermediary with permission to submit documents.")
        if "DuplicateSubmission" in _codes(resp):
            raise EInvoiceError("rate_limited", "LHDN already received exactly this document in the last 10 minutes. Wait a few minutes before sending it again.")
        if resp.status_code in (400, 422):
            raise EInvoiceError("rejected", f"LHDN rejected the submission: {_why(resp)}")
        raise EInvoiceError("submit_failed", f"LHDN could not take the submission (HTTP {resp.status_code}). Try again later.")

    def status(self, tin: str, uuid: str) -> dict:
        """-> {status: Submitted|Valid|Invalid|Cancelled, long_id, errors: [str]}"""
        resp = self._call("GET", f"/api/v1.0/documents/{uuid}/details", headers=self._auth(tin))
        if resp.status_code == 404:
            raise EInvoiceError("not_found", "LHDN has no such document.")
        if resp.status_code != 200:
            raise EInvoiceError("status_failed", f"LHDN status check failed (HTTP {resp.status_code}). Try again later.")
        j = resp.json()
        errs = [f"{(s.get('error') or {}).get('propertyPath') or ''} {(s.get('error') or {}).get('error') or s.get('error') or ''}".strip() for s in (j.get("validationResults") or {}).get("validationSteps", []) if s.get("status") == "Invalid"]
        return {"status": j.get("status"), "long_id": j.get("longId"), "errors": errs}

    def cancel(self, tin: str, uuid: str, reason: str) -> None:
        resp = self._call("PUT", f"/api/v1.0/documents/state/{uuid}/state", json={"status": "cancelled", "reason": reason[:300]}, headers=self._auth(tin))
        if resp.status_code == 200:
            return
        codes = _codes(resp)
        if "OperationPeriodOver" in codes:
            raise EInvoiceError("cancel_failed", f"LHDN takes a cancellation only within {CANCEL_HOURS} hours after it marked the document valid. Issue a credit note instead.")
        if "ActiveReferencingDocuments" in codes:
            raise EInvoiceError("cancel_failed", "Another e-invoice, such as a credit note, refers to this one. Cancel that one first.")
        raise EInvoiceError("cancel_failed", f"LHDN did not cancel it: {_why(resp)}" if resp.status_code in (400, 422) else f"LHDN could not cancel it (HTTP {resp.status_code}).")


def _codes(resp: httpx.Response) -> str:
    """The body as text, to look for one of LHDN's named errors: it has put the name in different places (code, error, details) over time."""
    return resp.text[:5000]


def _why(resp: httpx.Response) -> str:
    try:
        j = resp.json()
        e = j.get("error") or j
        return str(e.get("message") or e.get("error") or e)[:300]
    except Exception:
        return f"HTTP {resp.status_code}"
