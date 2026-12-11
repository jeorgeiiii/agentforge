"""Schema discovery -> Ontology proposal: keys, links, masks; never an invented name."""
import pytest

from agentforge_core.discovery import (check_against_report, infer_links, key_candidates, property_type,
                                       propose_ontology, suggest_mask)
from agentforge_core.ontology import validate_ontology


@pytest.mark.parametrize("table,columns,first", [
    ("pt_demographics", ["pt_id", "mrn", "first_nm"], "pt_id"),
    ("lab_res", ["res_id", "ord_id", "pt_id"], "res_id"),
    ("lab_ord", ["ord_id", "pt_id"], "ord_id"),
    ("sched_appt", ["appt_id", "pt_id"], "appt_id"),
    ("referrals", ["ref_id", "pt_id"], "ref_id"),
    ("providers", ["prov_id", "prov_name"], "prov_id"),
    ("visits", ["enc_id", "pt_id"], "enc_id"),            # no name match: first *_id
    ("customers", ["name", "id", "customer_id"], "id"),
    ("orders", ["customer_id", "order_id"], "order_id"),  # the table's own id beats a foreign one
])
def test_key_candidates(table, columns, first):
    assert key_candidates(table, columns)[0] == first


def test_no_key_candidate_when_no_id_columns():
    assert key_candidates("practice_settings", ["setting", "value"]) == []


@pytest.mark.parametrize("column,mask", [
    ("email", "hide"), ("contact_email", "hide"), ("phone", "last4"), ("mobile_no", "last4"), ("dob", "age"),
    ("date_of_birth", "age"), ("first_nm", "initials"), ("last_name", "initials"), ("full_name", "initials"),
    ("pan", "last4"), ("aadhaar_no", "last4"), ("account_number", "last4"), ("address_line1", "hide"),
    ("notes", "redact"), ("mrn", None), ("prov_name", None), ("result_val", None), ("sex", None),
])
def test_mask_suggestions(column, mask):
    assert suggest_mask(column) == mask


def test_property_types():
    assert property_type("INTEGER") == "number" and property_type("NUMERIC(10,2)") == "number"
    assert property_type("TIMESTAMP") == "datetime" and property_type("DATE") == "date"
    assert property_type("BOOLEAN") == "boolean" and property_type("TEXT") == "text"
    assert property_type("INTEGER", is_key=True) == "id"


TABLES = [
    {"name": "pt_demographics", "key": "pt_id", "rows": 30,
     "columns": [{"name": "pt_id", "type": "INTEGER"}, {"name": "first_nm", "type": "TEXT"},
                 {"name": "email", "type": "TEXT"}, {"name": "pcp_id", "type": "INTEGER"}],
     "sensitive": {"first_nm": "initials", "email": "hide"}},
    {"name": "lab_res", "key": "res_id", "rows": 68,
     "columns": [{"name": "res_id", "type": "INTEGER"}, {"name": "pt_id", "type": "INTEGER"},
                 {"name": "result_val", "type": "NUMERIC"}, {"name": "resulted_ts", "type": "TIMESTAMP"}]},
    {"name": "providers", "key": "prov_id", "rows": 4,
     "columns": [{"name": "prov_id", "type": "INTEGER"}, {"name": "prov_name", "type": "TEXT"}],
     "foreign_keys": []},
]


def test_links_from_same_named_keys_and_foreign_keys():
    tables = [dict(t) for t in TABLES]
    tables[0]["foreign_keys"] = [{"column": "pcp_id", "to_table": "providers", "to_column": "prov_id"}]
    links, warnings = infer_links(tables)
    as_pairs = {(l["from_table"], l["column"], l["to_table"], l["evidence"]) for l in links}
    assert ("lab_res", "pt_id", "pt_demographics", "same name") in as_pairs
    assert ("pt_demographics", "pcp_id", "providers", "foreign key") in as_pairs
    assert warnings == []


def test_proposal_is_valid_masks_sensitive_columns_and_never_replaces_existing_types():
    links, _ = infer_links(TABLES)
    report = {"tables": TABLES, "links": links}
    proposal = propose_ontology(report, 7, existing_types={"providers"})
    assert set(proposal["types"]) == {"pt_demographics", "lab_res"}
    assert proposal["skipped"] == [{"table": "providers", "type": "providers", "reason": "already in your Ontology"}]
    patient = proposal["types"]["pt_demographics"]
    assert patient["key"] == "pt_id" and patient["properties"]["pt_id"]["type"] == "id"
    assert patient["properties"]["email"] == {"type": "text", "sensitive": True, "mask": "hide"}
    assert patient["mappings"] == [{"data_source_id": 7, "table": "pt_demographics",
                                    "columns": {"pt_id": "pt_id", "first_nm": "first_nm", "email": "email", "pcp_id": "pcp_id"}}]
    assert proposal["links"] == [{"name": "lab_res_pt_id", "from": "lab_res", "to": "pt_demographics", "via": "pt_id",
                                  "label": "Pt id (same name)"}]
    cleaned, _ = validate_ontology({"types": proposal["types"], "links": proposal["links"]}, complete=False)
    assert set(cleaned["types"]) == {"pt_demographics", "lab_res"}
    assert check_against_report(proposal, report) == []


def test_invented_tables_or_columns_are_rejected():
    report = {"tables": TABLES, "links": []}
    proposal = propose_ontology(report, 7)
    proposal["types"]["lab_res"]["mappings"][0]["columns"]["flag"] = "abnormal_flag"          # not a real column
    proposal["types"]["patient_records"] = {"label": "x", "properties": {"id": {"type": "id"}},
                                            "mappings": [{"data_source_id": 7, "table": "patient_records",
                                                          "columns": {"id": "id"}}]}      # not a real table
    problems = check_against_report(proposal, report)
    assert any("abnormal_flag" in p for p in problems) and any("patient_records" in p for p in problems)


# ---- step 3b: AI suggestions are checked by code; only safe ones are applied

import json

from agentforge_core.discovery import ai_messages, apply_ai_suggestions

CONCEPTS = ["patient", "lab_result", "clinician"]


def _base():
    links, _ = infer_links(TABLES)
    report = {"tables": TABLES, "links": links}
    return report, propose_ontology(report, 7)


def _ai(*tables):
    return json.dumps({"tables": list(tables)})


def test_good_suggestions_are_applied_and_links_follow_renames():
    report, proposal = _base()
    reply = _ai({"table": "pt_demographics", "type_name": "patient", "label": "Patient", "description": "A person treated here.",
                 "concept": "patient", "columns": {"first_nm": {"label": "First name"}, "pcp_id": {"label": "Family doctor"}}},
                {"table": "lab_res", "type_name": "lab_result", "label": "Lab result", "concept": "lab_result"})
    result, applied, ignored = apply_ai_suggestions(proposal, report, reply, CONCEPTS)
    assert set(result["types"]) >= {"patient", "lab_result"} and "pt_demographics" not in result["types"]
    patient = result["types"]["patient"]
    assert patient["label"] == "Patient" and "Standard concept: patient" in patient["description"]
    assert patient["properties"]["first_nm"]["label"] == "First name"
    assert patient["mappings"][0]["table"] == "pt_demographics"              # mapping untouched
    assert patient["mappings"][0]["columns"]["first_nm"] == "first_nm"
    assert result["links"] == [{"name": "lab_result_pt_id", "from": "lab_result", "to": "patient", "via": "pt_id",
                                "label": "Pt id (same name)"}]
    assert ignored == []
    cleaned, _ = validate_ontology({"types": result["types"], "links": result["links"]}, complete=False)
    assert check_against_report(result, report) == []


def test_invented_tables_columns_names_and_concepts_are_ignored():
    report, proposal = _base()
    reply = _ai({"table": "patient_records", "type_name": "x"},                                  # invented table
                {"table": "lab_res", "type_name": "Lab Result!", "concept": "spaceship",          # bad name + concept
                 "columns": {"abnormal_flag": {"label": "Flag"}}},                                # invented column
                {"table": "providers", "type_name": "pt_demographics"})                           # name already used
    result, applied, ignored = apply_ai_suggestions(proposal, report, reply, CONCEPTS)
    text = " ".join(ignored)
    for word in ("patient_records", "Lab Result!", "spaceship", "abnormal_flag", "already used"):
        assert word in text, word
    assert set(result["types"]) == set(proposal["types"])                                       # nothing renamed
    assert check_against_report(result, report) == []


def test_masks_can_only_get_stricter():
    report, proposal = _base()
    reply = _ai({"table": "pt_demographics", "columns": {"email": {"mask": "year"},                 # weaker than hide
                                                           "pcp_id": {"mask": "hide"},             # new mask: added
                                                           "first_nm": {"mask": "hide"},           # stricter: applied
                                                           "pt_id": {"mask": "scramble"}}})        # not a mask
    result, applied, ignored = apply_ai_suggestions(proposal, report, reply, CONCEPTS)
    props = result["types"]["pt_demographics"]["properties"]
    assert props["email"]["mask"] == "hide" and props["pcp_id"]["mask"] == "hide" and props["first_nm"]["mask"] == "hide"
    assert "mask" not in props["pt_id"]
    assert any("kept the stricter mask 'hide'" in i for i in ignored) and any("scramble" in i for i in ignored)


def test_a_broken_reply_leaves_the_code_proposal_unchanged():
    report, proposal = _base()
    for reply in ("sorry, I can't", "", '{"tables": "nope"}', "[1, 2]"):
        result, applied, ignored = apply_ai_suggestions(proposal, report, reply, CONCEPTS)
        assert result == proposal and applied == [] and len(ignored) == 1


def test_the_prompt_holds_names_only_and_fences_them_as_data():
    report, _ = _base()
    messages = ai_messages(report, CONCEPTS)
    assert "never invent tables or columns" in messages[0]["content"] and "DATA" in messages[0]["content"]
    assert messages[1]["content"].startswith("<schema>") and "pt_demographics" in messages[1]["content"]
    assert "asha" not in messages[1]["content"].lower()                          # no row values are ever sent


def test_large_schemas_get_a_plain_warning():
    from agentforge_core.discovery import MAX_AI_COLUMNS, MAX_AI_TABLES, ai_limits

    small = {"tables": TABLES}
    assert ai_limits(small) == []
    many = {"tables": [{"name": f"t{i}", "columns": [{"name": "id", "type": "INTEGER"}]} for i in range(MAX_AI_TABLES + 30)]}
    assert any(f"first {MAX_AI_TABLES} of {MAX_AI_TABLES + 30}" in n for n in ai_limits(many))
    wide = {"tables": [{"name": "wide", "columns": [{"name": f"c{i}", "type": "TEXT"} for i in range(MAX_AI_COLUMNS + 5)]}]}
    assert any("wide" in n and str(MAX_AI_COLUMNS) in n for n in ai_limits(wide))
    assert len(ai_messages(wide, CONCEPTS)[1]["content"].split("(TEXT)")) - 1 == MAX_AI_COLUMNS   # really capped


# ---- name clashes with existing types, and keys made of several columns (general rules, any database)

from agentforge_core.discovery import composite_key_sql


def _table(name, columns, key=None, key_columns=None, rows=10):
    return {"name": name, "columns": [{"name": c, "type": "INTEGER"} for c in columns], "key": key,
            **({"key_columns": key_columns, "key_evidence": "primary key of 2 columns"} if key_columns else {}),
            "rows": rows, "sensitive": {}}


def test_a_table_fills_an_empty_standard_concept_instead_of_being_skipped():
    concept = {"label": "Invoices", "description": "Bills sent to customers.", "key": "id",
               "properties": {"id": {"type": "id"}, "amount": {"type": "number", "label": "Amount due"}}, "mappings": []}
    report = {"name": "Shop DB", "tables": [_table("invoice", ["invoice_id", "amount", "paid"], key="invoice_id")],
              "links": []}
    proposal = propose_ontology(report, 3, {"invoice": concept})
    entry = proposal["types"]["invoice"]
    assert proposal["linked"] == [{"table": "invoice", "type": "invoice"}] and proposal["skipped"] == []
    assert entry["label"] == "Invoices" and entry["properties"]["amount"]["label"] == "Amount due"   # concept wins
    assert entry["key"] == "invoice_id" and entry["mappings"][0]["columns"]["paid"] == "paid"
    assert check_against_report(proposal, report) == []
    validate_ontology({"types": proposal["types"], "links": []}, complete=True)   # publishable


def test_a_type_that_already_holds_data_is_never_replaced_the_table_gets_its_own_name():
    used = {"label": "Invoices", "key": "id", "properties": {"id": {"type": "id"}},
            "mappings": [{"data_source_id": 1, "table": "invoices", "columns": {"id": "id"}}]}
    report = {"name": "Shop DB", "tables": [_table("invoice", ["invoice_id"], key="invoice_id"),
                                            _table("Invoice", ["invoice_id"], key="invoice_id")], "links": []}
    proposal = propose_ontology(report, 3, {"invoice": used})
    assert "invoice" not in proposal["types"]                       # the existing type is untouched
    assert set(proposal["types"]) == {"shop_db_invoice", "shop_db_invoice_2"}
    assert [r["as"] for r in proposal["renamed"]] == ["shop_db_invoice", "shop_db_invoice_2"]


def test_a_table_identified_by_columns_together_gets_a_combined_key():
    report = {"name": "x", "tables": [_table("enrolment", ["student_id", "course_id", "grade"],
                                             key_columns=["student_id", "course_id"])], "links": []}
    for kind in ("sqlite", "postgres", "mysql"):
        proposal = propose_ontology(report, 3, kind=kind)
        entry = proposal["types"]["enrolment"]
        assert entry["key"] == "row_key" and entry["properties"]["row_key"]["key_of"] == ["student_id", "course_id"]
        assert entry["mappings"][0]["columns"]["row_key"] == composite_key_sql(kind, ["student_id", "course_id"])
        assert check_against_report(proposal, report) == []
        validate_ontology({"types": proposal["types"], "links": []}, complete=True)   # publishable


def test_a_table_with_no_key_at_all_is_skipped_with_the_reason_not_proposed_unpublishable():
    report = {"name": "x", "tables": [_table("audit_log", ["at", "message"])], "links": []}
    proposal = propose_ontology(report, 3)
    assert proposal["types"] == {} and "no key" in proposal["skipped"][0]["reason"]


def test_combined_key_sql_quotes_every_name_for_each_database():
    assert composite_key_sql("sqlite", ["a", 'b"c']) == 'CAST("a" AS TEXT) || \'|\' || CAST("b""c" AS TEXT)'
    assert composite_key_sql("mysql", ["a", "b`c"]) == "CONCAT_WS('|', CAST(`a` AS CHAR), CAST(`b``c` AS CHAR))"


def test_an_altered_combined_key_is_rejected_as_invented():
    report = {"name": "x", "tables": [_table("enrolment", ["student_id", "course_id"],
                                             key_columns=["student_id", "course_id"])], "links": []}
    proposal = propose_ontology(report, 3)
    proposal["types"]["enrolment"]["mappings"][0]["columns"]["row_key"] = "student_id; DROP TABLE x"
    assert any("combined key" in p for p in check_against_report(proposal, report))


def test_a_link_that_does_not_point_at_the_target_key_is_skipped_with_the_reason():
    """cards.id is the key; rulings.uuid -> cards.uuid compares unlike values, so it is not proposed as a link."""
    report = {"name": "x", "tables": [
        {"name": "cards", "columns": [{"name": "id", "type": "INTEGER"}, {"name": "uuid", "type": "TEXT"}], "key": "id",
         "rows": 3, "sensitive": {}},
        {"name": "rulings", "columns": [{"name": "id", "type": "INTEGER"}, {"name": "uuid", "type": "TEXT"},
                                        {"name": "card_id", "type": "INTEGER"}], "key": "id", "rows": 3, "sensitive": {}}],
        "links": [{"from_table": "rulings", "column": "uuid", "to_table": "cards", "to_column": "uuid", "evidence": "foreign key"},
                  {"from_table": "rulings", "column": "card_id", "to_table": "cards", "to_column": "id", "evidence": "foreign key"}]}
    proposal = propose_ontology(report, 3)
    assert [l["via"] for l in proposal["links"]] == ["card_id"]
    assert proposal["skipped_links"][0]["via"] == "uuid" and "not at the key 'id'" in proposal["skipped_links"][0]["reason"]
