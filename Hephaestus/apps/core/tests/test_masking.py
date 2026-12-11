"""Masking sensitive columns: each mode, and queries that try to slip a masked value out under another name."""

import datetime as dt

import pytest

from agentforge_core.masking import evasion_problem, mask_rows, mask_value, validate_masking

TODAY = dt.date(2026, 11, 13)


def test_each_mode():
    assert mask_value("Jane Ann Doe", "initials") == "J.A.D."
    assert mask_value("+1 (312) 555-0199", "last4") == "••••0199"
    assert mask_value("123-45-6789", "hide") == "[hidden]"
    assert mask_value("1980-11-14", "age", TODAY) == 45  # birthday tomorrow - still 45
    assert mask_value("1980-11-13", "age", TODAY) == 46
    assert mask_value(dt.date(1980, 5, 1), "year") == 1980
    assert mask_value("Call jane@x.com or 312 555 0199", "redact") == "Call [email] or [phone]"
    assert mask_value(None, "initials") is None and mask_value("", "last4") == ""
    assert mask_value("not a date", "age", TODAY) == "[hidden]"


def test_rows_masked_by_column_name_in_any_case():
    rows = [{"id": 1, "Name": "Jane Doe", "phone": "3125550199"}]
    masked = mask_rows(rows, {"name": "initials", "phone": "last4", "ssn": "hide"})
    assert masked == ["Name", "phone"] and rows == [{"id": 1, "Name": "J.D.", "phone": "••••0199"}]


def test_settings_are_checked():
    assert validate_masking({"Name": "initials"}) == {"name": "initials"}
    for bad in ({"patients.name": "initials"}, {"name": "scramble"}, ["name"], {"bad name": "hide"}):
        with pytest.raises(ValueError):
            validate_masking(bad)


REAL = {"id", "name", "phone", "date_of_birth", "mrn"}
MASK = {"name": "initials", "phone": "last4"}


@pytest.mark.parametrize("sql,columns", [
    ("SELECT name AS label FROM patients", ["label"]),
    ("SELECT upper(name) x, id FROM patients", ["x", "id"]),
    ("SELECT phone || '' FROM patients", ["?column?"]),
    ("SELECT name AS mrn FROM patients", ["mrn"]),            # renamed to another REAL column
    ("SELECT substr(phone, 1, 3) id FROM patients", ["id"]),  # implicit alias after a function
])
def test_renaming_or_computing_a_masked_column_is_refused(sql, columns):
    assert "masked column" in evasion_problem(sql, columns, MASK, REAL)


@pytest.mark.parametrize("sql,columns", [
    ("SELECT id, name, phone FROM patients", ["id", "name", "phone"]),
    ("SELECT * FROM patients WHERE name ILIKE 'J%'", ["id", "name", "phone"]),
    ("SELECT count(*) AS visits FROM appointments", ["visits"]),  # no masked column involved
])
def test_plain_queries_are_allowed(sql, columns):
    assert evasion_problem(sql, columns, MASK, REAL) is None


@pytest.mark.parametrize("sql", [
    "SELECT p.id, p.name FROM patients AS p JOIN appointments a ON a.patient_id = p.id",
    "SELECT DISTINCT name, phone FROM patients",
    "WITH recent AS (SELECT id FROM appointments) SELECT p.name FROM patients p JOIN recent r ON r.id = p.id",
])
def test_table_aliases_are_not_renames(sql):
    assert evasion_problem(sql, ["id", "name", "phone"], MASK, REAL) is None


TABLES = {"patients"}  # the table that holds masked columns


@pytest.mark.parametrize("sql,columns", [
    ("SELECT row_to_json(p) AS r FROM patients p WHERE id = 4", ["r"]),          # whole row as JSON
    ("SELECT to_jsonb(patients) FROM patients", ["to_jsonb"]),
    ("SELECT json_agg(p) FROM patients p", ["json_agg"]),
    ("SELECT ROW(p.*) FROM patients p", ["row"]),
    ("SELECT p FROM patients p WHERE id = 4", ["p"]),                             # whole-row reference
    ("SELECT (p)::text AS mrn FROM patients p", ["mrn"]),                         # ... cast, renamed to a real column
    ("SELECT patients FROM patients", ["patients"]),
    ("SELECT t FROM (SELECT * FROM patients) t", ["t"]),                          # subquery alias
    ("WITH x AS (SELECT * FROM patients) SELECT x FROM x", ["x"]),                # CTE alias
    ("SELECT mrn FROM (SELECT row_to_json(p) FROM patients p) AS t(mrn)", ["mrn"]),  # alias column list
    ('SELECT U&"\006eame" AS c FROM patients', ["c"]),                           # escaped column name
])
def test_whole_row_reads_of_a_masked_table_are_refused(sql, columns):
    assert evasion_problem(sql, columns, MASK, REAL, TABLES) is not None


@pytest.mark.parametrize("sql,columns", [
    ("SELECT p.id, p.name FROM patients p WHERE id = 4", ["id", "name"]),
    ("SELECT count(*) AS n FROM patients", ["n"]),
    ("SELECT id, count(*) OVER (PARTITION BY id) AS n FROM patients", ["id", "n"]),   # window function
    ("SELECT * FROM patients WHERE name ILIKE 'J%'", ["id", "name", "phone"]),
    ("SELECT 'row_to_json(p)' AS note, id FROM patients", ["note", "id"]),            # only inside a string
    ("SELECT row_to_json(a) FROM appointments a", ["row_to_json"]),                   # table without masked columns
])
def test_ordinary_queries_on_a_masked_table_still_work(sql, columns):
    assert evasion_problem(sql, columns, MASK, REAL, TABLES) is None
