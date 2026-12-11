"""Layer 2 agents end to end (stub model): calendar maths, approvals before anything final, opt-outs, referrals."""

import json
from datetime import datetime

import pytest

from demo.tests.run_env import Practice

pytestmark = pytest.mark.asyncio


async def test_scheduler_skips_ed_shifts(tmp_path, monkeypatch):
    async with Practice(tmp_path, "sched@demo.test", [], monkeypatch) as practice:
        out = await practice.run("Scheduling Coordinator", {"patient_id": "P001", "reason": "Potassium recheck",
                                                            "minutes": "30"}, approvals=(True,))
        assert out["run"]["status"] == "success", out["run"].get("error")
        [booked] = practice.rows("select patient_id, starts_at, ends_at, status, reason from appointments "
                                 "where appointment_id like 'A-S%'")
        start = booked["starts_at"] if isinstance(booked["starts_at"], datetime) else datetime.fromisoformat(
            str(booked["starts_at"]).replace("Z", "+00:00"))
        assert start.strftime("%a") not in ("Tue", "Thu", "Sat", "Sun")  # never on an ED shift or a weekend
        assert booked["patient_id"] == "P001" and booked["status"] == "booked"
        others = practice.rows("select starts_at, ends_at from appointments where appointment_id not like 'A-S%'")
        assert all(not (str(o["starts_at"]) < str(booked["ends_at"]) and str(booked["starts_at"]) < str(o["ends_at"]))
                   for o in others)  # no double booking
        assert practice.llm_requests == []  # exact maths, no AI


async def test_scheduler_books_nothing_when_rejected(tmp_path, monkeypatch):
    async with Practice(tmp_path, "sched-no@demo.test", [], monkeypatch) as practice:
        out = await practice.run("Scheduling Coordinator", {"patient_id": "P001", "reason": "Recheck"}, approvals=(False,))
        assert out["run"]["status"] == "success", out["run"].get("error")
        assert practice.rows("select * from appointments where appointment_id like 'A-S%'") == []


NOTE = {"subjective": "Chest tightness on two flights of stairs, eases with rest; a little breathless.",
        "objective": "Phone call; no examination. Potassium 5.9 this morning.",
        "assessment": "For Dr. Rao to complete.",
        "plan": "Repeat potassium tomorrow morning.\nDecide on lisinopril after the result.\nBook cardiology.",
        "follow_ups": [{"title": "Book potassium recheck for tomorrow morning - A.S. (P001)", "details": "Per call.",
                        "priority": "high", "assignee": "Front desk"},
                       {"title": "Call cardiology to book A.S. (P001) - referral R-001 waiting 21 days",
                        "details": "Per call.", "priority": "high", "assignee": "Front desk"}]}
NOTE_RULES = [{"agent": "documentation", "json": NOTE}]


async def test_documentation_needs_approval_before_final(tmp_path, monkeypatch):
    async with Practice(tmp_path, "doc@demo.test", NOTE_RULES, monkeypatch) as practice:
        held = await practice.run("Clinical Documentation Assistant", {"patient_id": "P001"}, approvals=(False,))
        assert held["run"]["status"] == "success", held["run"].get("error")
        assert practice.rows("select status from encounter_drafts where patient_id = 'P001'") == [{"status": "draft"}]
        assert practice.tasks() == []
        sent = next(r for r in practice.llm_requests if "[agent:documentation]" in r["messages"][0]["content"])
        assert "two flights" in next(m["content"] for m in sent["messages"] if m["role"] == "user")  # it read the call
        approved = await practice.run("Clinical Documentation Assistant", {"patient_id": "P001"}, approvals=(True,))
        assert approved["run"]["status"] == "success", approved["run"].get("error")
        assert sorted(r["status"] for r in practice.rows(
            "select status from encounter_drafts where patient_id = 'P001'")) == ["draft", "final"]
        assert sorted(t["assignee"] for t in practice.tasks()) == ["Front desk", "Front desk"]


SMS_RULES = [{"system_contains": "drafts", "json": {"drafts": [
    {"id": 1, "body": "Hi Ravi, your HbA1c test is overdue. Please reply or call us to book. - Dr. Neha Rao's office"},
    {"id": 2, "body": "Hi Fatima, your diabetic eye exam is overdue. Please reply or call us to book. "
                      "- Dr. Neha Rao's office"}]}}]


async def test_engagement_respects_opt_out(tmp_path, monkeypatch):
    async with Practice(tmp_path, "sms@demo.test", SMS_RULES, monkeypatch) as practice:
        out = await practice.run("Patient Engagement Coordinator", {}, approvals=(True,))
        assert out["run"]["status"] == "success", out["run"].get("error")
        titles = sorted(t["title"] for t in practice.tasks())
        assert titles == ["Send reminder SMS to Fatima Khan (P008)", "Send reminder SMS to Ravi Kumar (P002)"]
        asked = json.dumps(practice.llm_requests)
        assert "Robert" not in asked  # opted out: never even drafted
        assert all(t["assignee"] == "Front desk" for t in practice.tasks())


CARE_RULES = [
    {"agent": "care_plan", "last_role": "tool", "last_contains": "created",
     "content": "Stalled: cardiology referral R-001 for A.S. (P001), sent 21 days ago, no appointment. I asked the "
                "front desk to chase it."},
    {"agent": "care_plan", "last_role": "tool", "last_contains": "R-001", "tool": "create_task",
     "args": {"title": "Chase cardiology referral R-001 - A.S. (P001), waiting 21 days", "assignee": "Front desk",
              "details": "Sent 2026-10-27; no appointment yet.", "priority": "high", "dedupe_key": "chase:R-001"}},
    {"agent": "care_plan", "last_role": "user", "tool": "practice_objects",
     "args": {"action": "find", "type": "referral", "filters": [{"property": "status", "op": "=", "value": "sent"}]}},
]


async def test_care_plan_flags_stalled_referral(tmp_path, monkeypatch):
    async with Practice(tmp_path, "care@demo.test", CARE_RULES, monkeypatch) as practice:
        out = await practice.run("Care Plan & Navigation", {"message": "Which referrals are stuck?",
                                                            "session_id": "care-1"})
        assert out["run"]["status"] == "success", out["run"].get("error")
        [task] = practice.tasks()
        assert task["dedupe_key"] == "chase:R-001" and task["assignee"] == "Front desk"
        assert "R-001" in out["result"]["output"]["text"]
