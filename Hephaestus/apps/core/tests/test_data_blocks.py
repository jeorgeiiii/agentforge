"""Building blocks #1 Clean & organise, #3 Match & reconcile, #4 Check against rules - exact, repeatable results."""

import datetime as dt

import pytest

import agentforge_core  # noqa: F401 - registers the blocks
from agentforge_core.data_blocks import check_gstin, check_rules, clean_table, loose_key, matches, parse_date, reconcile
from agentforge_core.registry import validate_node_config

TODAY = dt.date(2026, 11, 12)
CUSTOMERS = [
    {"id": 1, "name": " sunrise traders ", "city": "Pune", "phone": "098765 43210", "gstin": "27AAPFU0939F1ZV", "due": "01/10/2026", "amount": "1,25,000.50"},
    {"id": 2, "name": "Green Leaf", "city": "pune", "phone": "+91 91234 56789", "gstin": "27AAPFU0939F1ZX", "due": "2026-11-10", "amount": 800},
    {"id": 3, "name": "Urban Kart", "city": "Mumbai", "phone": "12345", "gstin": None, "due": "15-Nov-2026", "amount": "₹ 4,999"},
    {"id": 4, "name": "SUNRISE TRADERS", "city": "Pune", "phone": "9876543210", "gstin": "27AAPFU0939F1ZV", "due": None, "amount": 300},
]


# ------------------------------------------------------------------ helpers
def test_indian_values():
    assert parse_date("05/11/2026") == dt.date(2026, 11, 5)            # day first
    assert parse_date("15-Nov-2026") == dt.date(2026, 11, 15)
    assert parse_date("2026-11-12T10:00:00+05:30") == dt.date(2026, 11, 12)
    assert loose_key("INV-7O1O") == loose_key("inv 7010") == "INV7010"  # typed references
    assert check_gstin("27AAPFU0939F1ZV") == ("27AAPFU0939F1ZV", None)
    assert "check digit" in check_gstin("27AAPFU0939F1ZX")[1]
    assert "format" in check_gstin("27-AAPFU")[1]


@pytest.mark.parametrize("condition, expected", [
    ({"field": "amount", "op": "gt", "value": 100000}, True),           # "1,25,000.50" is a number
    ({"field": "amount", "op": "between", "value": [1, 2]}, False),
    ({"field": "city", "op": "equals", "value": "PUNE"}, True),         # case-insensitive
    ({"field": "due", "op": "older_than_days", "value": 30}, True),     # 01/10/2026 -> 42 days before TODAY
    ({"field": "due", "op": "newer_than_days", "value": 30}, False),
    ({"field": "gstin", "op": "not_empty"}, True),
    ({"field": "city", "op": "in", "value": ["Delhi", "pune"]}, True),
])
def test_conditions(condition, expected):
    assert matches(CUSTOMERS[0], condition, TODAY) is expected


def test_unknown_operator_is_a_clear_error():
    with pytest.raises(ValueError, match="Unknown operator 'bigger'"):
        matches(CUSTOMERS[0], {"field": "amount", "op": "bigger", "value": 1}, TODAY)


# ------------------------------------------------------------------ #1 clean & organise
def test_clean_filter_sort_dedupe_remove_select():
    result = clean_table(CUSTOMERS, [
        {"op": "format", "field": "name", "as": "trim"},
        {"op": "dedupe", "by": ["gstin"]},                                       # id 4 duplicates id 1 (same GSTIN)
        {"op": "filter", "conditions": [{"field": "city", "op": "equals", "value": "pune"}]},
        {"op": "sort", "by": "amount", "order": "desc"},
        {"op": "select", "fields": ["id", "name", "amount"]},
    ], TODAY)
    assert [r["id"] for r in result["rows"]] == [1, 2]
    assert result["rows"][0] == {"id": 1, "name": "sunrise traders", "amount": "1,25,000.50"}
    assert result["removed"] == 2 and "2 rows (from 4)" in result["text"]
    listed = clean_table(CUSTOMERS, [{"op": "remove_rows", "field": "id", "values": [2, 3]}], TODAY)
    assert [r["id"] for r in listed["rows"]] == [1, 4]   # "delete listed rows" - from this list only


def test_formats_fix_values_and_report_problems():
    result = clean_table(CUSTOMERS, [{"op": "format", "field": "phone", "as": "phone_in"},
                                     {"op": "format", "field": "gstin", "as": "gstin"},
                                     {"op": "format", "field": "due", "as": "date"},
                                     {"op": "format", "field": "amount", "as": "number"}], TODAY)
    rows = result["rows"]
    assert [r["phone"] for r in rows[:2]] == ["+919876543210", "+919123456789"]
    assert rows[0]["due"] == "2026-10-01" and rows[0]["amount"] == 125000.5 and rows[2]["amount"] == 4999.0
    problems = {(p["row"], p["field"]) for p in result["problems"]}
    assert problems == {(3, "phone"), (2, "gstin")}   # bad phone, GSTIN typo
    # empty values (customer 3's GSTIN, customer 4's date) are left alone - finding missing values is a rule's job


def test_sorting_keeps_empty_values_last_and_understands_dates():
    rows = clean_table(CUSTOMERS, [{"op": "sort", "by": "due"}], TODAY)["rows"]
    assert [r["id"] for r in rows] == [1, 2, 3, 4]       # 01/10, 10/11, 15/11, empty


def test_spreadsheet_rows_and_bad_steps():
    sheet = [["name", "qty"], ["Box", "3"], ["Tape", "10"]]
    assert clean_table(sheet, [{"op": "sort", "by": "qty", "order": "desc"}])["rows"][0]["name"] == "Tape"
    with pytest.raises(ValueError, match="unknown op 'shuffle'"):
        clean_table(CUSTOMERS, [{"op": "shuffle"}])
    with pytest.raises(ValueError, match="needs conditions"):
        clean_table(CUSTOMERS, [{"op": "filter", "field": "city", "value": "Pune"}])


# ------------------------------------------------------------------ #3 match & reconcile
def test_reconcile_payments_with_invoices():
    invoices = [{"no": "INV-7010", "total": 5000}, {"no": "INV-7011", "total": 1200}, {"no": "INV-7012", "total": 900},
                {"no": "INV-7013", "total": 300}]
    payments = [{"ref": "inv 7O1O", "paid": "5,000"},     # typo, same invoice
                {"ref": "INV-7011", "paid": 1000},        # short by 200
                {"ref": "INV-7012", "paid": 450}, {"ref": "INV-7012", "paid": 450},  # two part payments = full
                {"ref": "ADVANCE", "paid": 18750}]        # unknown
    result = reconcile(invoices, payments, "no", "ref", "total", "paid", tolerance=1, left_name="invoices",
                       right_name="payments")
    assert {m["key"] for m in result["matched"]} == {"INV-7010", "INV-7012"}
    assert result["amount_mismatch"] == [{"key": "INV-7011", "invoices_amount": 1200.0, "payments_amount": 1000.0,
                                          "difference": 200.0}]
    assert [r["no"] for r in result["only_in_invoices"]] == ["INV-7013"]
    assert [r["ref"] for r in result["only_in_payments"]] == ["ADVANCE"]
    assert result["duplicates"] == [{"side": "payments", "key": "INV-7012", "count": 2}]
    assert result["text"].startswith("2 matched, 1 amount differences, 1 only in invoices, 1 only in payments")


def test_strict_matching_when_asked():
    result = reconcile([{"k": "A-1"}], [{"k": "a1"}], "k", loose=False)
    assert result["summary"]["matched"] == 0


# ------------------------------------------------------------------ #4 check against rules
RULES = [
    {"name": "Large payment", "conditions": [{"field": "amount", "op": "gte", "value": 100000}], "severity": "high",
     "message": "Needs CFO approval"},
    {"name": "Overdue >30 days", "conditions": [{"field": "due", "op": "older_than_days", "value": 30}], "severity": "medium"},
    {"name": "Missing GSTIN for Pune customer", "conditions": [{"field": "gstin", "op": "empty"},
                                                               {"field": "city", "op": "equals", "value": "Mumbai"}],
     "severity": "critical"},
]


def test_rules_list_violations_worst_first():
    result = check_rules(CUSTOMERS, RULES, TODAY, id_field="id")
    assert result["violation_count"] == 3 and result["worst_severity"] == "critical"
    assert [(v["rule"], v["record"]) for v in result["violations"]] == [
        ("Missing GSTIN for Pune customer", 3), ("Large payment", 1), ("Overdue >30 days", 1)]
    assert result["by_rule"] == {"Large payment": 1, "Overdue >30 days": 1, "Missing GSTIN for Pune customer": 1}
    assert check_rules([{"amount": 5}], RULES[:1], TODAY)["passed"] is True


def test_rule_and_step_mistakes_are_caught_when_saving():
    assert validate_node_config("check_rules", {"rules": [{"name": "x", "conditions": [{"field": "a", "op": "bigger"}]}]})
    assert validate_node_config("check_rules", {"rules": [{"name": "x", "severity": "urgent",
                                                           "conditions": [{"field": "a", "op": "gt", "value": 1}]}]})
    assert validate_node_config("clean_table", {"steps": [{"op": "format", "field": "x", "as": "aadhaar"}]})
    assert validate_node_config("clean_table", {"steps": [{"op": "sort"}]})
    assert validate_node_config("clean_table", {"steps": [{"op": "dedupe", "by": "email"}]}) == []
    assert validate_node_config("reconcile", {"left_rows": [], "right_rows": []})  # needs left_key
