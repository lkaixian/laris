"""A form as a file (src/form_file.py): every kind goes out and comes in as the same form, and a file made to hurt or to steal is refused."""
import io
import json
import re
import zipfile
from pathlib import Path

import pytest
import yaml
from openpyxl import Workbook, load_workbook

from src import form_file
from src.api import forms
from support.fixtures import env, pg_url  # noqa: F401
from test_forms import make, q

FULL = {"title": "No. 1: =1+1", "lang": "ms", "need": "phone", "intro": "one\ntwo", "questions": [
    q("aaaa", "short", "Off or on?", check="email", must=["@a.co", "@b.co"], required=True), q("bbbb", "choice", "No", options=["No", "Yes", "1.0", "a: b"], help="=cmd()"),
    q("cccc", "number", "How many", min=1, max=2.5), q("dddd", "product", "What", many=True), q("eeee", "photo", "null")]}


def take(e, data, name="f.json", h=None):
    return e.c.post("/api/forms/import", files={"file": (name, data, "application/octet-stream")}, headers=h or e.O)


@pytest.mark.parametrize("kind", ["json", "yaml", "xlsx"])
def test_a_form_goes_out_and_comes_back_the_same(env, kind):
    e = env
    f = make(e, publish=False, **FULL)
    r = e.c.get(f"/api/forms/{f['id']}/file?format={kind}", headers=e.O)
    assert r.status_code == 200 and f'.{kind}"' in r.headers["content-disposition"]
    if kind == "xlsx":
        assert all(c.data_type != "f" for ws in load_workbook(io.BytesIO(r.content)) for row in ws for c in row), "words, never a formula"
    got = take(e, r.content)
    assert got.status_code == 201, got.text
    new = e.c.get(f"/api/forms/{got.json()['forms'][0]['id']}", headers=e.O).json()
    assert new["draft"] == f["draft"] and new["published"] is False and new["id"] != f["id"]
    assert e.c.get(f"/api/forms/{f['id']}/file", headers=e.S).status_code == 403 and take(e, r.content, h=e.S).status_code == 403
    s = e.c.get(f"/api/public/form-sample?format={kind}")
    assert take(e, s.content).status_code == 201


def sheet(*rows, **more) -> bytes:
    wb, out = Workbook(), io.BytesIO()
    for row in rows:
        wb.active.append(row)
    for name, rows in more.items():
        ws = wb.create_sheet(name)
        for row in rows:
            ws.append(row)
    wb.save(out)
    return out.getvalue()


def test_a_list_of_forms_all_or_none(env):
    e = env
    count = lambda: e.sql("select count(*) n from forms")[0]["n"]  # noqa: E731
    two = [{"title": "A", "questions": [{"type": "short", "label": "x"}]}, {"title": "B", "questions": []}]
    assert [x["title"] for x in take(e, json.dumps(two).encode()).json()["forms"]] == ["A", "B"]
    assert len(take(e, yaml.safe_dump({"forms": two}).encode()).json()["forms"]) == 2
    x = sheet(["Form", "Question", "Type", "Choices", "Required"], ["Order", "Which?", "choice", "S | M\nL", "ya"], ["Visit", "When?", "Date", None, None], ["Order", "Why?", None, None, None], Form=[["setting", "value"], ["Language", "ms"]])
    made = take(e, x).json()["forms"]
    first = e.c.get(f"/api/forms/{made[0]['id']}", headers=e.O).json()["draft"]
    assert [m["title"] for m in made] == ["Order", "Visit"] and first["lang"] == "ms" and first["questions"][0]["options"] == ["S", "M", "L"] and first["questions"][0]["required"] and first["questions"][1]["type"] == "short"
    n = count()
    for bad, why in ((json.dumps([*two, {"title": "C", "questions": [{"type": "shrt", "label": "x"}]}]).encode(), "Form 3 in the file, question 1 type"), (json.dumps({"title": "A", "quesions": []}).encode(), "quesions"),
                     (b"{}", "no form was found"), (b"hello", "no form was found"), (b"", "no form was found"), (b"a: [1", "line"), (b"\xff\xfe\x00", "UTF-8"), (sheet(["Name", "x"], ["a", "b"]), "called label"),
                     (sheet(["label", "colour"], ["a", "b"]), "no such column: colour"), (json.dumps([two[0]] * 21).encode(), "at most 20")):
        r = take(e, bad)
        assert r.status_code == 422 and why in r.json()["error"]["message"], (bad[:60], r.text)
    assert count() == n


def test_a_file_made_to_hurt_or_to_steal_is_refused(env):
    e = env
    bomb = "a: &a [x,x,x,x,x,x,x,x,x]\n" + "".join(f"{b}: &{b} [{','.join(['*' + a] * 9)}]\n" for a, b in zip("abcdefgh", "bcdefghi")) + "title: x\nquestions: []"
    packed = io.BytesIO()
    with zipfile.ZipFile(packed, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", "<Types/>")
        z.writestr("xl/workbook.xml", b"0" * 30_000_000)
    entity = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(sheet(["label"], ["a"]))) as old, zipfile.ZipFile(entity, "w") as z:
        for n in old.namelist():
            s = old.read(n)
            z.writestr(n, b'<!DOCTYPE x [<!ENTITY a "aaaa"><!ENTITY b "&a;&a;&a;">]>' + re.sub(rb"<\?xml.*?\?>", b"", s).replace(b"<t>", b"<t>&b;") if "sheet1" in n or "sharedStrings" in n else s)
    for bad, why in ((bomb.encode(), "references"), (b"[" * 100_000, ""), (b"a: " + b"{a: " * 50 + b"1" + b"}" * 50, "too deep"), (b"!!python/object/apply:os.system ['echo hi']", ""), (packed.getvalue(), "damaged or too large"),
                     (entity.getvalue(), ""), (b"x" * 400_001, "400 KB"), (b"PK\x03\x04junk", "damaged")):
        r = take(e, bad)
        assert r.status_code == 422 and why in r.json()["error"]["message"], (bad[:40], r.text[:300])
    assert take(e, b"PK" + b"x" * 1_000_000).status_code == 413
    for ask in ("Your bank password", "Kata laluan anda", "银行卡号", "Your P\u200bIN number"):
        for data in (json.dumps({"title": "Win", "questions": [{"type": "short", "label": ask}]}).encode(), sheet(["label"], [ask])):
            assert take(e, data).json()["error"]["code"] == "asks_secret", ask
    assert not e.sql("select 1 from forms")


def test_a_damaged_zip_or_a_page_that_steals_is_told_apart_from_a_server_error():
    from src import doc_template, tabular
    from src.api import shop_site
    from src.errors import ApiError

    def pack(**files) -> bytes:
        out = io.BytesIO()
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
            for n, s in files.items():
                z.writestr(n, s)
        return out.getvalue()

    def damaged(*names) -> bytes:
        d, at = bytearray(pack(**{n: "hello " * 200 for n in names})), 30 + len(names[0])
        d[at:at + 12] = b"\xff" * 12
        return bytes(d)
    with pytest.raises(ApiError):
        shop_site.unpack(damaged("index.html"))
    with pytest.raises(doc_template.TemplateError):
        doc_template.check(damaged("[Content_Types].xml", "word/document.xml"))
    for bad in ('<input type="password">', "<INPUT TYPE = password>", '<input autocomplete="cc-number">', '<input autocomplete=one-time-code>'):
        with pytest.raises(ApiError) as e:
            shop_site.unpack(pack(**{"index.html": "<p>Hi", "a.html": bad}))
        assert e.value.code == "asks_secret" and "a.html" in e.value.message
    with pytest.raises(ApiError):
        shop_site.unpack(pack(**{"index.html": "x", "a.js": "i.type='password'"}))
    shop_site.unpack(pack(**{"index.html": "<p>Ask us for the wifi password. Type: passwordless"}))


def test_the_developer_page_names_what_the_file_may_hold():
    page = (Path(__file__).parents[1] / "web/src/Developers.tsx").read_text(encoding="utf-8")
    named = lambda const: set(re.findall(r"\['(\w+)', S\.k_", re.search(rf"const {const}.*?\]\]", page, re.S).group()))  # noqa: E731
    assert named("FORM_FIELDS") == set(forms.Draft.model_fields) - {"questions"} and named("QUESTION_FIELDS") == set(forms.Question.model_fields) == set(form_file.COLS) - {"form"}
    sample = lambda const: re.search(rf"const {const} = `(.*?)`", page, re.S).group(1).encode()  # noqa: E731
    a, b = (forms.Draft.model_validate(form_file.read(sample(c))[0]).model_dump() for c in ("FORM_JSON", "FORM_YAML"))
    for x in (a, b):
        for question in x["questions"]:
            question.pop("id")
    assert a == b and a["questions"][0]["many"]
