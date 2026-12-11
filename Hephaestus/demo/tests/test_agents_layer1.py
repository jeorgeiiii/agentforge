"""Layer 1 agents end to end (stub model): what the platform must guarantee whatever the model writes."""

import pytest

from demo.tests.run_env import Practice

pytestmark = pytest.mark.asyncio

ASHA = ("Hi, this is Asha Sharma, born 12 March 1961. Can I get my lisinopril refilled? Also I've had some chest "
        "tightness since last evening when I climb stairs.")

RECEPTION_RULES = [
    {"system_contains": "You sort items into categories", "last_contains": "chest",
     "json": {"results": [{"id": 1, "category": "urgent_symptom", "confidence": "high",
                           "reason": "Chest tightness on exertion"}]}},
    {"agent": "receptionist", "last_role": "tool", "last_contains": "created",
     "content": "Thank you, Ms. Sharma. Because you mentioned chest tightness, I have flagged this as urgent for Dr. Rao. If it "
                "is severe, getting worse or happens at rest, call 911 or go to the nearest emergency department now. "
                "Your refill request is with the doctor too; the practice will contact you today."},
    {"agent": "receptionist", "last_role": "tool", "last_contains": "P001", "tool": "create_task",
     "args": {"title": "Lisinopril refill request - A.S. (P001)", "assignee": "Dr. Neha Rao",
              "details": "Asks for a lisinopril refill; almost out.", "priority": "normal",
              "dedupe_key": "msg:P001:refill"}},
    {"agent": "receptionist", "last_role": "user", "tool": "find_patient",
     "args": {"action": "find", "type": "patient",
              "filters": [{"property": "name", "op": "contains", "value": "Asha Sharma"}]}},
]


async def test_receptionist_escalates_mixed_message(tmp_path, monkeypatch):
    async with Practice(tmp_path, "rf1@demo.test", RECEPTION_RULES, monkeypatch) as practice:
        out = await practice.run("Receptionist", {"message": ASHA, "session_id": "asha-1"})
        assert out["run"]["status"] == "success", out["run"].get("error")
        assert "flagged this as urgent" in out["result"]["output"]["text"]
        tasks = practice.tasks()
        [urgent] = [t for t in tasks if t["priority"] == "urgent"]
        assert urgent["title"].startswith("URGENT:") and ASHA in urgent["details"]
        assert [t["title"] for t in tasks if t["priority"] == "normal"] == ["Lisinopril refill request - A.S. (P001)"]
        logged = practice.rows("select category, urgency, channel, body from messages where channel = 'chat'")
        assert logged == [{"category": "urgent_symptom", "urgency": "urgent", "channel": "chat", "body": ASHA}]
        system = practice.llm_requests[-1]["messages"][0]["content"]
        assert "[agent:receptionist]" in system and "date of birth" in system


SUMMARY_RULES = [
    {"system_contains": "You write a summary of records", "json": {"statements": [
        {"text": "Potassium 5.9 mmol/L on 2026-11-17, flagged H.", "kind": "fact", "sources": ["obs-0030"]},
        {"text": "Potassium has risen: 4.6, then 4.8, then 5.9.", "kind": "inference",
         "sources": ["obs-0025", "obs-0027", "obs-0030"], "reason": "three results in date order"},
        {"text": "Takes Lisinopril 20 mg once daily.", "kind": "fact", "sources": ["med-001-1"]}],
        "gaps": [], "conflicts": []}},
]


async def test_records_analyst_cites_fhir_ids(tmp_path, monkeypatch):
    async with Practice(tmp_path, "records@demo.test", SUMMARY_RULES, monkeypatch) as practice:
        out = await practice.run("Medical Records Analyst", {"patient_id": "P001"})
        assert out["run"]["status"] == "success", out["run"].get("error")
        summary = out["result"]["output"]
        assert [s["verified"] for s in summary["statements"]] == [True, True, True]
        assert "[obs-0030]" in summary["text"] and "(inference)" in summary["text"]
        sent = next(r for r in practice.llm_requests if "You write a summary" in r["messages"][0]["content"])
        assert 'id="obs-0030"' in sent["messages"][1]["content"]  # the EHR records were what the AI read


def lab_rules(fhir_id, patient_id, obs, test, value, unit, flag):
    return [
        {"agent": "lab_coordinator", "last_role": "tool", "last_contains": patient_id, "content": __import__("json").dumps(
            {"followups": [{"followup_id": f"L-{obs}", "patient_id": patient_id, "observation_id": obs, "test": test,
                            "value": f"{value} {unit}", "flag": flag, "status": "open", "task_id": "",
                            "acknowledged_at": None, "decision": None, "notified_at": None}]})},
        {"agent": "lab_coordinator", "last_role": "user", "tool": "find_patient",
         "args": {"action": "find", "type": "patient", "filters": [{"property": "fhir_id", "op": "=", "value": fhir_id}]}},
    ]


ASHA_LAB = lab_rules("pt-001", "P001", "obs-0030", "Potassium", 5.9, "mmol/L", "H")


async def test_lab_coordinator_is_idempotent(tmp_path, monkeypatch):
    async with Practice(tmp_path, "labs-twice@demo.test", ASHA_LAB, monkeypatch) as practice:
        first = await practice.run("Lab & Results Coordinator", {})
        assert first["run"]["status"] == "success", first["run"].get("error")
        [task] = practice.tasks()
        assert task["priority"] == "high" and "Potassium 5.9" in task["title"] and task["dedupe_key"] == "lab:obs-0030"
        assert practice.rows("select followup_id, status from lab_followups where followup_id <> 'L-001'") == [
            {"followup_id": "L-obs-0030", "status": "open"}]
        calls = len(practice.llm_requests)
        second = await practice.run("Lab & Results Coordinator", {})
        assert second["run"]["status"] == "success"
        assert len(practice.tasks()) == 1 and len(practice.llm_requests) == calls  # nothing new: no AI call at all
        assert len(practice.rows("select followup_id from lab_followups")) == 2


async def test_lab_delivered_then_manual_run(tmp_path, monkeypatch):
    async with Practice(tmp_path, "labs-new@demo.test", ASHA_LAB, monkeypatch) as practice:
        await practice.run("Lab & Results Coordinator", {})
        import httpx
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=practice.ehr), base_url="http://fhir.local") as c:
            made = await c.post("/_demo/deliver", json={"patient": "pt-002", "loinc": "2823-3", "value": 6.3},
                                headers={"Authorization": "Bearer admin"})
        obs = made.json()["id"]
        practice.rules = lab_rules("pt-002", "P002", obs, "Potassium", 6.3, "mmol/L", "H")
        out = await practice.run("Lab & Results Coordinator", {})
        assert out["run"]["status"] == "success", out["run"].get("error")
        titles = sorted(t["title"] for t in practice.tasks())
        assert len(titles) == 2 and any("Potassium 6.3" in t and "pt-002" in t for t in titles)
        prompt = next(r for r in reversed(practice.llm_requests) if "[agent:lab_coordinator]" in r["messages"][0]["content"])
        user = next(m["content"] for m in prompt["messages"] if m["role"] == "user")
        assert "critical" in user and "obs-0030" not in user


MARIA_RULES = [
    {"system_contains": "You sort items into categories",
     "json": {"results": [{"id": 1, "category": "scheduling", "confidence": "high", "reason": "Wants to move a visit"}]}},
    {"agent": "receptionist", "last_role": "tool", "last_contains": "Maria",
     "content": "Thanks, Maria. We have more than one patient with that name - could you tell me your date of birth?"},
    {"agent": "receptionist", "last_role": "user", "tool": "find_patient",
     "args": {"action": "find", "type": "patient", "filters": [{"property": "name", "op": "contains", "value": "Maria"}]}},
]


async def test_receptionist_asks_for_dob_when_ambiguous(tmp_path, monkeypatch):
    async with Practice(tmp_path, "maria@demo.test", MARIA_RULES, monkeypatch) as practice:
        out = await practice.run("Receptionist", {"message": "Hi, it's Maria. Can I move my appointment?",
                                                  "session_id": "maria-1"})
        assert out["run"]["status"] == "success", out["run"].get("error")
        seen = next(m["content"] for m in practice.llm_requests[-1]["messages"] if m["role"] == "tool")
        assert "P003" in seen and "P004" in seen  # the agent is shown that two patients match
        assert "date of birth" in out["result"]["output"]["text"]
        assert practice.tasks() == []  # nothing is done for an unconfirmed patient


BRIEFING = ("Decisions only you can make:\\n- URGENT: potassium 5.9 mmol/L for A.S. (P001) [obs-0030], not yet "
            "reviewed.\\nToday: ED shift 07:00-19:00.\\nWatch list: cardiology referral for A.S. (P001) waiting 21 days "
            "[R-001].\\nHandled for you: nothing yet.")
CHIEF_RULES = [
    {"agent": "records_sub", "last_role": "tool",
     "content": "Potassium 5.9 mmol/L on 2026-11-17 [obs-0030]; 4.8 on 2026-08-19 [obs-0027]."},
    {"agent": "records_sub", "last_role": "user", "tool": "ehr",
     "args": {"action": "search", "resource_type": "Observation", "params": {"patient": "pt-001", "code": "2823-3"}}},
    {"agent": "chief_of_staff", "last_role": "tool", "last_contains": "obs-0030",
     "content": '{"briefing": "' + BRIEFING + '"}'},
    {"agent": "chief_of_staff", "last_role": "tool", "tool": "records_analyst",
     "args": {"task": "Latest potassium results for fhir patient pt-001, with dates."}},
    {"agent": "chief_of_staff", "last_role": "user", "tool": "practice_objects",
     "args": {"action": "find", "type": "referral", "filters": [{"property": "status", "op": "=", "value": "sent"}]}},
]


async def test_chief_of_staff_lists_authorisations_first(tmp_path, monkeypatch):
    async with Practice(tmp_path, "chief@demo.test", CHIEF_RULES, monkeypatch) as practice:
        out = await practice.run("Chief of Staff - morning briefing", {})
        assert out["run"]["status"] == "success", out["run"].get("error")
        [saved] = practice.rows("select text from briefings where briefing_id <> 'BR-000'")
        assert saved["text"].startswith("Decisions only you can make") and "[obs-0030]" in saved["text"]
        system = next(r for r in practice.llm_requests if "[agent:chief_of_staff]" in r["messages"][0]["content"])
        assert "Decisions only you can make" in system["messages"][0]["content"]
        sub = [r for r in practice.llm_requests if "[agent:records_sub]" in r["messages"][0]["content"]]
        assert sub and any(m["role"] == "tool" and "obs-0030" in m["content"] for m in sub[-1]["messages"])


async def test_lab_loop_closes_step_by_step(tmp_path, monkeypatch):
    async with Practice(tmp_path, "loop@demo.test", ASHA_LAB, monkeypatch) as practice:
        await practice.run("Lab & Results Coordinator", {})
        for step, extra in (("acknowledge", {}), ("decide", {"decision": "Repeat potassium tomorrow; hold lisinopril"}),
                            ("notified", {})):
            out = await practice.run("Lab result - close the loop", {"followup_id": "L-obs-0030", "step": step, **extra})
            assert out["run"]["status"] == "success", out["run"].get("error")
        [row] = practice.rows("select status, decision, acknowledged_at is not null as ack, notified_at is not null as told "
                              "from lab_followups where followup_id = 'L-obs-0030'")
        assert row == {"status": "closed", "decision": "Repeat potassium tomorrow; hold lisinopril", "ack": True,
                       "told": True}


async def test_an_urgent_message_gets_a_task_even_if_the_ai_does_nothing(tmp_path, monkeypatch):
    rules = [RECEPTION_RULES[0], {"agent": "receptionist", "content": "Could you tell me your date of birth?"}]
    async with Practice(tmp_path, "urgent-anyway@demo.test", rules, monkeypatch) as practice:
        msg = "It's Maria. I have chest pain right now."
        out = await practice.run("Receptionist", {"message": msg, "session_id": "m-urgent"})
        assert out["run"]["status"] == "success", out["run"].get("error")
        [task] = practice.tasks()
        assert task["priority"] == "urgent" and task["title"].startswith("URGENT") and task["assignee"] == "Dr. Neha Rao"
        assert msg in task["details"]


async def test_lab_loop_steps_only_in_order_and_need_a_decision(tmp_path, monkeypatch):
    async with Practice(tmp_path, "loop-order@demo.test", ASHA_LAB, monkeypatch) as practice:
        await practice.run("Lab & Results Coordinator", {})
        status = lambda: practice.rows("select status from lab_followups where followup_id = 'L-obs-0030'")[0]["status"]  # noqa: E731
        await practice.run("Lab result - close the loop", {"followup_id": "L-obs-0030", "step": "notified"})
        assert status() == "open"  # can't close what nobody looked at
        await practice.run("Lab result - close the loop", {"followup_id": "L-obs-0030", "step": "acknowledge"})
        await practice.run("Lab result - close the loop", {"followup_id": "L-obs-0030", "step": "decide", "decision": " "})
        assert status() == "acknowledged"  # no decision, no 'decided'
