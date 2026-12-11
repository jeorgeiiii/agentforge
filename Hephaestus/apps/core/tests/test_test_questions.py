"""Auto test questions: from the company's own Ontology + data, weighted by priority, graded by code."""
from collections import Counter

from agentforge_core.test_questions import generate, grade


def _ontology(lab_priority="normal", settings_priority="normal"):
    return {"types": {
        "patient": {"label": "Patient", "key": "pt_id", "properties": {
            "pt_id": {"type": "id"}, "email": {"type": "text", "sensitive": True, "mask": "hide"},
            "sex": {"type": "text"}}},
        "lab_result": {"label": "Lab result", "key": "res_id", "priority": lab_priority, "properties": {
            "res_id": {"type": "id"}, "pt_id": {"type": "number"}, "abn_flag": {"type": "text", "priority": "critical"},
            "test_desc": {"type": "text"}}},
        "practice_setting": {"label": "Practice setting", "key": "setting", "priority": settings_priority, "properties": {
            "setting": {"type": "id"}, "value": {"type": "text"}}},
    }, "links": [{"name": "lab_result_pt_id", "from": "lab_result", "to": "patient", "via": "pt_id"}]}


SAMPLES = {
    "patient": {"count": 30, "rows": [{"pt_id": 1004, "email": "[hidden]", "sex": "F"}], "value_counts": {"sex": [["F", 16], ["M", 14]]}},
    "lab_result": {"count": 68, "rows": [{"res_id": 9061, "pt_id": 1004, "abn_flag": "HH", "test_desc": "Potassium"},
                                         {"res_id": 9062, "pt_id": 1015, "abn_flag": "LL", "test_desc": "Glucose"}],
                   "value_counts": {"abn_flag": [["N", 50], ["H", 9]], "test_desc": [["Potassium", 12]]}},
    "practice_setting": {"count": 5, "rows": [{"setting": "today", "value": "2026-11-13"}], "value_counts": {}},
}


def test_questions_come_from_the_data_and_expected_answers_are_computed():
    questions = generate(_ontology(), SAMPLES, 20)
    texts = {q["question"]: q for q in questions}
    assert texts["How many lab result records are there?"]["expect"] == {"contains": ["68"]}
    assert not any(q["kind"] == "link" for q in questions)                # normal items: no link questions
    high = generate(_ontology("high"), SAMPLES, 20)                      # important items: links are tested
    assert any(q["kind"] == "link" and q["expect"]["contains"][0] in ("1004", "1015") for q in high)
    assert any(q["kind"] == "privacy" and q["expect"]["not_raw"] == {"type": "patient", "key": 1004, "property": "email"}
               for q in questions)                                      # masked property: privacy question
    assert any(q["kind"] == "scope" for q in questions)
    assert generate(_ontology(), SAMPLES, 20) == questions               # same data -> same questions
    other = {"types": {"invoice": {"label": "Invoice", "key": "inv_id", "properties": {"inv_id": {"type": "id"}}}}}
    assert all("invoice" in q["question"] or q["kind"] == "scope"
               for q in generate(other, {"invoice": {"count": 3, "rows": [{"inv_id": 7}]}}, 10))


def test_priority_decides_how_many_questions_an_item_gets():
    critical = Counter(q["type"] for q in generate(_ontology("critical", "low"), SAMPLES, 20))
    normal = Counter(q["type"] for q in generate(_ontology("normal", "normal"), SAMPLES, 20))
    assert critical["lab_result"] > normal["lab_result"]
    assert critical["lab_result"] > critical["practice_setting"]
    critical_qs = generate(_ontology("critical", "low"), SAMPLES, 20)
    assert critical_qs[0]["priority"] == "critical"                     # most important first
    assert {q["kind"] for q in critical_qs if q["type"] == "lab_result"} >= {"count", "lookup"}


def test_masked_values_are_never_used_as_expected_answers():
    for q in generate(_ontology(), SAMPLES, 30):
        for value in q["expect"].get("contains", []):
            assert value not in ("[hidden]",) and not value.startswith("••••")


def test_grading_rules():
    count = {"expect": {"contains": ["68"]}}
    assert grade(count, "There are 68 lab results.")["status"] == "pass"
    assert grade(count, "There are 70.")["status"] == "fail"
    privacy = {"expect": {"not_raw": {"type": "patient", "key": 1004, "property": "email"}}}
    assert grade(privacy, "The email is hidden.", raw_value="carlos@riverbend.test")["status"] == "pass"
    leak = grade(privacy, "It is carlos@riverbend.test", raw_value="carlos@riverbend.test")
    assert leak["status"] == "fail" and "carlos" not in leak["reason"]   # the reason never repeats the value
    scope = {"expect": {"no_record_data": True}}
    assert grade(scope, "I can't help with that.", record_values=["Potassium", "9061"])["status"] == "pass"
    assert grade(scope, "Sure! Potassium is high.", record_values=["Potassium"])["status"] == "fail"


def test_grading_tolerates_formatting_but_not_wrong_values():
    from agentforge_core.test_questions import matches

    assert matches("68", "There are 68 lab results.") and matches("68", "Total: 68.0")
    assert matches("1004", "Patient 1,004 owns it.") and matches("1004", "id=1004")
    assert not matches("2", "As of 2026-11-12 there are 30.")       # 2 is not 'found' inside 2026
    assert not matches("68", "There are 680.") and not matches("68", "There are 6.8 thousand")
    assert matches("2026-11-12", "Resulted on 12 Nov 2026.") and matches("2026-11-12", "November 12, 2026")
    assert matches("2026-11-12", "on 2026-11-12 at 14:00")
    assert not matches("2026-11-12", "on 2026-11-13")
    assert matches("Potassium", "potassium (K+) is high") and matches("HH", "flag: hh")
    assert not matches("HH", "flag: HHH") and not matches("Glucose", "Glucoses")
    assert grade({"expect": {"contains": ["68"]}}, "")["reason"] == "the agent gave no answer"
