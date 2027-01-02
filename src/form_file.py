"""A form of LARIS Forms as a file: JSON, YAML or Excel, out and in again (docs/FORMS.md). One file holds one form or a list of them. Reading gives plain data only;
what a form may be is decided by `Draft` in src/api/forms.py, whatever the file says."""
import io
import json
import zipfile

import yaml

from .tabular import _guard

MOST = 20  # forms in one file
MAX_TEXT = 400_000  # JSON and YAML: 20 full forms fit
DEEP = 8  # a form is four levels deep
LOADER = getattr(yaml, "CBaseLoader", yaml.BaseLoader)  # the quick one where it is built in
KINDS = {"json": "application/json", "yaml": "application/yaml", "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"}
COLS = ("form", "type", "label", "help", "required", "options", "many", "check", "must", "min", "max", "id")
SAME = {"question": "label", "help text": "help", "choices": "options", "how many": "many", "must contain": "must", "smallest": "min", "largest": "max", "introduction": "intro", "language": "lang", "thank-you text": "thanks"}
LISTS = ("options", "must")
SAMPLE = {"title": "Order", "intro": "Tell us what you need. We answer within one working day.", "questions": [
    {"type": "product", "label": "What would you like, and how many?", "required": True, "many": True}, {"type": "choice", "label": "How will you get it?", "required": True, "options": ["Pick up", "Delivery"]},
    {"type": "date", "label": "When do you need it?"}, {"type": "number", "label": "How many people?", "min": 1, "max": 500}, {"type": "photo", "label": "A picture of what you want"}, {"type": "long", "label": "Anything else?"}]}


def write(d: dict, kind: str) -> bytes:
    if kind == "json":
        return json.dumps(d, ensure_ascii=False, indent=2).encode()
    if kind == "yaml":
        return yaml.safe_dump(d, allow_unicode=True, sort_keys=False, width=1000).encode()
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font
    wb = Workbook()
    ws, about = wb.active, wb.create_sheet("Form")
    ws.title = "Questions"
    cols = COLS[1:]

    def put(sheet, n, row):
        for k, v in enumerate(row, 1):
            cell = sheet.cell(n, k, "\n".join(v) if isinstance(v, list) else v)
            if isinstance(v, (str, list)):
                cell.data_type = "s"  # words, never a formula
            cell.alignment = Alignment(vertical="top", wrap_text=True)
            if n == 1:
                cell.font = Font(bold=True)
    put(ws, 1, cols)
    for n, q in enumerate(d["questions"], 2):
        put(ws, n, [q.get(c) for c in cols])
    put(about, 1, ("setting", "value"))
    for n, (k, v) in enumerate(((k, v) for k, v in d.items() if k != "questions"), 2):
        put(about, n, (k, v))
    for sheet, widths in ((ws, {"B": 45, "C": 35, "E": 30, "H": 20}), (about, {"A": 16, "B": 60})):
        sheet.freeze_panes = "A2"
        for k, w in widths.items():
            sheet.column_dimensions[k].width = w
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


def read(data: bytes) -> list[dict]:
    """The forms in the file, as plain data. ValueError says in words what is wrong."""
    if data.startswith(b"PK\x03\x04"):
        out = _sheets(data)
    else:
        if len(data) > MAX_TEXT:
            raise ValueError("a JSON or YAML file may be up to 400 KB")
        try:
            s = data.decode("utf-8-sig")
        except UnicodeDecodeError:
            raise ValueError("save the file as UTF-8 text, or as Excel (.xlsx)") from None
        try:
            x = json.loads(s)
        except RecursionError:
            raise ValueError("it is nested too deep") from None
        except ValueError:
            x = _yaml(s)
        x = x.get("forms", x.get("form", x)) if isinstance(x, dict) else x  # {forms: [...]}, {form: {...}} as an AI tool gets it, or the form itself
        out = x if isinstance(x, list) else [x]
    if not out or not all(isinstance(x, dict) and isinstance(x.get("questions", []), list) and ("questions" in x or "title" in x) for x in out):
        raise ValueError("no form was found in it: a form has a title and a list of questions")
    if len(out) > MOST:
        raise ValueError(f"at most {MOST} forms in one file")
    return out


def _yaml(s: str):
    try:
        level = 0
        for e in yaml.parse(s, Loader=LOADER):
            if isinstance(e, yaml.AliasEvent):  # a few lines of these can stand for millions
                raise ValueError("YAML with references (*name) is not read")
            level += isinstance(e, yaml.CollectionStartEvent) - isinstance(e, yaml.CollectionEndEvent)
            if level > DEEP:
                raise ValueError("it is nested too deep")
        # every value stays the word that was typed: a choice called No is not turned into false. Draft makes numbers and yes or no of them where it wants those
        return _tidy(yaml.load(s, Loader=LOADER))
    except yaml.MarkedYAMLError as e:
        raise ValueError(f"line {e.problem_mark.line + 1}: {e.problem}" if e.problem_mark else "it is neither JSON nor YAML") from None
    except (yaml.YAMLError, RecursionError):
        raise ValueError("it is neither JSON nor YAML") from None


def _tidy(x):
    if isinstance(x, dict):
        return {k: _tidy(v) for k, v in x.items() if v != "" and not (k in ("min", "max") and v in ("null", "~"))}
    return [_tidy(v) for v in x] if isinstance(x, list) else x


def _sheets(data: bytes) -> list[dict]:
    from openpyxl import load_workbook
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            _guard(z)
        wb = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    except Exception:
        raise ValueError("the Excel file is damaged or too large") from None
    try:
        first, extra = None, {}
        for ws in wb.worksheets[:5]:
            rows = [["" if v is None else f"{v:.10g}" if isinstance(v, float) else str(v).strip() for v in row[:20]] for row in ws.iter_rows(max_row=1000, max_col=20, values_only=True)]
            head = [SAME.get(h.lower(), h.lower()) for h in (rows[0] if rows else [])]
            if "label" in head and first is None:
                first = (head, rows[1:])
            elif head[:2] == ["setting", "value"]:
                extra = {SAME.get(r[0].lower(), r[0].lower()): r[1] for r in rows[1:] if r[0] and r[1]}
    finally:
        wb.close()
    if first is None:
        raise ValueError("the first row of a sheet must have the column names, with one called label (or question)")
    head, rows = first
    if strange := [h for h in head if h and h not in COLS]:
        raise ValueError(f"no such column: {strange[0][:40]}. The columns are {', '.join(COLS)}")
    forms = {}
    for row in rows:
        q = {h: v for h, v in zip(head, row) if h and v}
        if not q:
            continue
        name = q.pop("form", "")
        for k in LISTS:
            if k in q:
                q[k] = [x.strip() for x in q[k].replace("|", "\n").split("\n") if x.strip()]
        for k in ("required", "many"):
            if q.get(k, "").lower() in ("x", "ya", "✓", "是", "ஆம்"):
                q[k] = "yes"
        q.setdefault("type", "short")
        q["type"] = q["type"].lower()
        forms.setdefault(name, []).append(q)
    return [{**extra, **({"title": name} if name else {}), "questions": qs} for name, qs in forms.items()]
