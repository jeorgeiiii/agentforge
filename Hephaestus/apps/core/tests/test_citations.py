"""Agent citations are checked by code against the records actually read."""
from agentforge_core.citations import CITATION, check, records_read

LABS = {"type": "lab_result", "key_property": "id", "rows": [{"id": 9061, "flag": "HH"}, {"id": 9062, "flag": "LL"}]}


def test_records_read_from_a_business_objects_result():
    assert records_read(LABS) == {"lab_result:9061", "lab_result:9062"}
    assert records_read({"type": "x", "rows": [{"id": 1}]}) == set()        # no key property -> nothing
    assert records_read("not a result") == set()


def test_citations_are_verified_or_flagged():
    read = records_read(LABS)
    ok = check("Potassium is critical [lab_result:9061]; glucose too [lab_result:9062].", read)
    assert ok["status"] == "verified" and ok["verified"] == ["lab_result:9061", "lab_result:9062"]
    bad = check("Critical: [lab_result:9061] and [lab_result:9999] and [patient:1004].", read)
    assert bad["status"] == "invented" and bad["invented"] == ["lab_result:9999", "patient:1004"]
    assert check("Two results are critical.", read)["status"] == "uncited"
    assert check("I can't help with that.", set())["status"] == "no_records_read"
    assert CITATION.findall("[Lab_Result:9061] [lab result:1]") == []                # exact format only
