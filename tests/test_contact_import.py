"""Item 4: customer import (CSV / XLSX / vCard), duplicates, undo, limits, permissions, isolation."""
import io

import pytest

from src import contact_import as ci
from support.fixtures import env, pg_url  # noqa: F401
from test_permissions import member, role
from test_public_api import other_tenant_owner

MALAY = ("Nama,No. Telefon,Emel,Alamat,Syarikat\n"
         "Ah Kow,012-345 6789,kow@example.test,\"1 Jalan A, Johor\",Kow Sdn Bhd\n"
         "Siti,(011) 2345 6789,siti@example.test,,\n"
         "Mat,60198765432 ,not-an-email,,\n"
         ",0123456789,,,\n")


def up(e, text, name="c.csv", path="preview", headers=None):
    return e.c.post(f"/api/import/contacts/{path}", files={"file": (name, io.BytesIO(text if isinstance(text, bytes) else text.encode()), "text/csv")}, headers=headers or e.O)


def commit(e, rows, **kw):
    return e.c.post("/api/import/contacts", json={"rows": rows, **kw}, headers=e.O)


def names(e):
    return {x["name"]: x for x in e.sql("select name, contact, email, address, notes from parties where role='customer'")}


@pytest.mark.parametrize("raw,want", [("012-345 6789", "+60123456789"), ("(012) 345 6789", "+60123456789"), ("60123456789", "+60123456789"),
                                      ("0060123456789", "+60123456789"), ("+60 (0)12 345 6789", "+60123456789"), ("12-345 6789", "+60123456789"),
                                      ("+65 6123 4567", "+6561234567"), ("abc", None), ("", None), ("123", None)])
def test_phone_normaliser(raw, want):
    assert ci.phone(raw) == want


def test_messy_malay_csv_maps_headers_and_flags_problems(env):
    j = up(env, MALAY).json()
    r = j["rows"]
    assert [x["name"] for x in r] == ["Ah Kow", "Siti", "Mat", ""]
    assert r[0]["phone"] == "+60123456789" and r[0]["notes"] == "Company: Kow Sdn Bhd" and r[0]["address"] == "1 Jalan A, Johor"
    assert r[1]["phone"] == "+601123456789" and r[2]["phone"] == "+60198765432" and r[2]["email"] == "" and r[2]["warnings"]
    assert r[3]["errors"] == ["no name"] and j["counts"] == {"total": 4, "errors": 1, "duplicates": 0}
    assert env.sql("select count(*) n from parties where name='Siti'")[0]["n"] == 0  # a preview records nothing


def test_vcard_keeps_every_phone_number(env):
    v = ("BEGIN:VCARD\nVERSION:3.0\nFN:Lim Ah Hock\nORG:Lim Trading\nTEL;TYPE=CELL:012-2223333\nTEL;TYPE=WORK:03-1234 5678\n"
         "EMAIL:lim@example.test\nADR:;;1 Jalan B;Ipoh;Perak;30000;Malaysia\nEND:VCARD\nBEGIN:VCARD\nN:Tan;Mei;;;\nTEL:0191112222\nEND:VCARD\n")
    r = up(env, v, "c.vcf").json()["rows"]
    assert r[0]["phone"] == "+60122223333" and "+60312345678" in r[0]["notes"] and "Company: Lim Trading" in r[0]["notes"]
    assert r[0]["address"] == "1 Jalan B, Ipoh, Perak, 30000, Malaysia" and r[1]["name"] == "Mei Tan"


def test_xlsx_import(env):
    import openpyxl
    wb = openpyxl.Workbook()
    wb.active.append(["Name", "Phone"])
    wb.active.append(["Xl Cust", "0123334444"])
    b = io.BytesIO()
    wb.save(b)
    r = env.c.post("/api/import/contacts/preview", files={"file": ("c.xlsx", b.getvalue(), "application/octet-stream")}, headers=env.O)
    assert r.status_code == 200 and r.json()["rows"][0]["phone"] == "+60123334444"


def test_import_then_undo_removes_only_that_batch(env):
    env.c.post("/api/contacts", json={"role": "customer", "name": "Old Friend"}, headers=env.O)
    rows = up(env, MALAY).json()["rows"]
    r = commit(env, rows)
    assert r.status_code == 201 and (r.json()["added"], r.json()["skipped"]) == (3, 1)
    assert set(names(env)) >= {"Ah Kow", "Siti", "Mat", "Old Friend"} and names(env)["Siti"]["contact"] == "+601123456789"
    u = env.c.post(f"/api/import/contacts/{r.json()['id']}/undo", headers=env.O)
    assert u.status_code == 200 and u.json()["removed"] == 3 and "Old Friend" in names(env) and "Siti" not in names(env)
    assert env.c.post(f"/api/import/contacts/{r.json()['id']}/undo", headers=env.O).status_code == 409


def test_three_duplicate_choices_and_undo_restores_updates(env):
    env.c.post("/api/contacts", json={"role": "customer", "name": "Siti A", "contact": "011-2345 6789"}, headers=env.O)
    rows = up(env, MALAY).json()["rows"]
    assert rows[1]["dup"]["kind"] == "phone" and rows[1]["dup"]["with"] == "Siti A"
    skip = commit(env, rows).json()  # default: skip
    assert "Siti" not in names(env) and skip["added"] == 2
    upd = commit(env, [rows[1]], on_duplicate="update").json()
    assert upd["updated"] == 1 and names(env)["Siti A"]["email"] == "siti@example.test"
    add = commit(env, [rows[1]], on_duplicate="add").json()
    assert add["added"] == 1 and "Siti" in names(env)
    assert env.c.post(f"/api/import/contacts/{upd['id']}/undo", headers=env.O).json()["restored"] == 2  # e-mail added and the number tidied to +60 form
    assert names(env)["Siti A"]["email"] is None and names(env)["Siti A"]["contact"] == "011-2345 6789"


def test_same_name_added_twice_gets_a_suffix_not_an_error(env):
    row = [{"name": "Same Name", "phone": "0125556666"}]
    commit(env, row)
    r = commit(env, row, on_duplicate="add")
    assert r.status_code == 201 and {"Same Name", "Same Name (2)"} <= set(names(env))


def test_duplicate_inside_the_file_is_flagged(env):
    r = up(env, "Name,Phone\nA One,0121110000\nB Two,012-111 0000\n").json()["rows"]
    assert r[1]["dup"] == {"kind": "phone", "in_file": 1}


def test_limits_and_binary(env):
    big = "Name,Phone\n" + "\n".join(f"C{i},012{i:07d}" for i in range(5001))
    j = up(env, big).json()
    assert len(j["rows"]) == 5000 and j["truncated"] is True
    assert up(env, b"\x00\x01\x02binary\x00" * 50, "x.csv").status_code == 422
    assert up(env, b"%PDF-1.4 hello", "x.pdf").status_code == 422
    assert up(env, "x" * 5_100_000).status_code == 413
    assert up(env, "Colour,Size\nred,1\n").status_code == 422  # no Name column


def test_formula_text_is_stored_and_neutralised_on_export(env):
    commit(env, [{"name": "=cmd|' /C calc'!A0", "phone": "0127778888"}])
    assert any(n.startswith("=cmd") for n in names(env))  # stored as typed
    lines = env.c.get("/api/export/contacts.csv", headers=env.O).text.splitlines()
    assert any("cmd|" in x for x in lines) and not any(x.split(",")[1].startswith("=") for x in lines[1:])  # the export prefixes it


def test_staff_without_permission_cannot_import_and_other_tenant_cannot_see_or_undo(env):
    none = member(env, role(env, "Nothing", []))
    assert up(env, MALAY, headers=none).status_code == 403 and env.c.post("/api/import/contacts", json={"rows": [{"name": "A"}]}, headers=none).status_code == 403
    assert env.c.get("/api/import/contacts", headers=none).status_code == 403
    other = other_tenant_owner(env)
    bid = commit(env, [{"name": "Mine Only", "phone": "0129990000"}]).json()["id"]
    assert env.c.post(f"/api/import/contacts/{bid}/undo", headers=other).status_code == 404
    assert env.c.get("/api/import/contacts", headers=other).json() == []
    assert up(env, MALAY, headers=other).status_code == 200  # their own preview sees none of mine
    assert all(x["dup"] is None for x in up(env, "Name,Phone\nMine Only,0129990000\n", headers=other).json()["rows"])


def test_a_telegram_chat_id_is_not_mistaken_for_a_phone_number(env):
    env.c.post("/api/contacts", json={"role": "customer", "name": "Tele Guy", "contact": "tg:123456789"}, headers=env.O)
    assert up(env, "Name,Phone\nNew Person,0123456789\n").json()["rows"][0]["dup"] is None


def test_xlsx_multiline_cell_and_second_sheet_do_not_make_bogus_customers(env):
    import openpyxl
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["Name", "Phone", "Address"])
    ws.append(["Xl Cust", "0123334444", "No 1 Jalan X\nKuala Lumpur"])
    ws2 = wb.create_sheet("Other")
    ws2.append(["Name", "Phone"])
    ws2.append(["Second", "0129998888"])
    b = io.BytesIO()
    wb.save(b)
    j = env.c.post("/api/import/contacts/preview", files={"file": ("c.xlsx", b.getvalue(), "application/octet-stream")}, headers=env.O).json()
    assert [x["name"] for x in j["rows"]] == ["Xl Cust"] and j["rows"][0]["address"] == "No 1 Jalan X Kuala Lumpur"


def test_name_only_match_is_never_updated_and_two_rows_on_one_customer_undo_to_the_original(env):
    env.c.post("/api/contacts", json={"role": "customer", "name": "Ahmad", "contact": "0121111111", "email": "a@example.test"}, headers=env.O)
    other = [{"name": "Ahmad", "phone": "0122222222"}]
    assert commit(env, other, on_duplicate="update").json()["updated"] == 0 and names(env)["Ahmad"]["contact"] == "0121111111"
    rows = [{"name": "A1", "phone": "0123333333", "email": "a@example.test"}, {"name": "A2", "phone": "0124444444", "email": "a@example.test"}]
    b = commit(env, rows, on_duplicate="update").json()
    assert b["updated"] == 2 and names(env)["Ahmad"]["contact"] == "+60124444444"
    env.c.post(f"/api/import/contacts/{b['id']}/undo", headers=env.O)
    assert names(env)["Ahmad"]["contact"] == "0121111111"


def test_a_huge_csv_cell_is_a_clean_422(env):
    assert up(env, "Name,Phone\nA," + "x" * 200_000 + "\n").status_code == 422
