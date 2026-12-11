"""#11 Schedule & book: exact slot finding and booking plans (IST)."""

import pytest

import agentforge_core  # noqa: F401
from agentforge_core.registry import validate_node_config
from agentforge_core.schedule_blocks import find_slots, parse_datetime, plan_bookings

BUSY = [{"doctor": "Dr Rao", "start": "2026-11-16T10:00:00+05:30", "end": "2026-11-16T11:00:00+05:30"},
        {"doctor": "Dr Rao", "start": "2026-11-16 15:00", "end": "2026-11-16 15:30"}]
BASE = {"busy_rows": BUSY, "resource_field": "doctor", "from": "2026-11-16", "days": 1, "duration_minutes": 60,
        "step_minutes": 60, "breaks": [["13:00", "14:00"]], "max_slots": 100}


def _times(result, who):
    return [s["start"][11:] for s in result["rows"] if s["resource"] == who]


def test_slots_skip_bookings_breaks_and_respect_the_buffer():
    result = find_slots({**BASE, "resources": ["Dr Rao", "Dr Iyer"]})
    assert _times(result, "Dr Rao") == ["09:00", "11:00", "12:00", "14:00", "16:00", "17:00"]  # 15:00-15:30 is booked
    assert _times(result, "Dr Iyer") == ["09:00", "10:00", "11:00", "12:00", "14:00", "15:00", "16:00", "17:00"]
    buffered = find_slots({**BASE, "resources": ["Dr Rao"], "buffer_minutes": 30})
    assert "11:00" not in _times(buffered, "Dr Rao") and "09:00" not in _times(buffered, "Dr Rao")


def test_sundays_holidays_custom_hours_and_no_slots_in_the_past():
    week = find_slots({**BASE, "busy_rows": [], "resources": ["Desk"], "from": "2026-11-14", "days": 3,
                       "holidays": ["2026-11-16"], "working_hours": {"sat": [["10:00", "12:00"]]}})
    assert [s["start"] for s in week["rows"]] == ["2026-11-14T10:00", "2026-11-14T11:00"]  # Sat only; Sun closed, Mon holiday
    later = find_slots({**BASE, "busy_rows": [], "resources": ["Desk"], "not_before": "2026-11-16 16:10"})
    assert [s["start"][11:] for s in later["rows"]] == ["17:00"]  # 16:10 rounds up to the 17:00 grid time
    assert parse_datetime("2026-11-16T04:30:00Z").isoformat() == "2026-11-16T10:00:00"  # UTC -> IST


def test_plan_bookings_meets_deadlines_and_reports_what_does_not_fit():
    requests = [{"id": "V1", "mins": 120, "by": "2026-11-16 12:00"}, {"id": "V2", "mins": 240},
                {"id": "V3", "mins": 60, "tech": "Tech B"}, {"id": "V4", "mins": 60, "by": "2026-11-16 09:30"},
                {"id": "V5", "mins": 60, "tech": "Tech Z"}]
    plan = plan_bookings({"requests": requests, "duration_field": "mins", "deadline_field": "by",
                          "resource_field_in_request": "tech", "resources": ["Tech A", "Tech B"],
                          "from": "2026-11-16", "days": 1, "breaks": [["13:00", "14:00"]]})
    booked = {p["id"]: (p["resource"], p["start"][11:], p["end"][11:]) for p in plan["rows"]}
    assert booked["V1"] == ("Tech A", "09:00", "11:00")       # earliest deadline first
    assert booked["V3"][0] == "Tech B"                         # required technician
    assert {u["id"]: u["reason"] for u in plan["unscheduled"]} == {
        "V4": "no free time before the deadline", "V5": "unknown resource"}
    starts = sorted((p["resource"], p["start"], p["end"]) for p in plan["rows"])
    for (r1, s1, e1), (r2, s2, e2) in zip(starts, starts[1:]):
        assert r1 != r2 or e1 <= s2                            # never double-booked
    assert plan["status"].startswith("proposal")


def test_bad_bookings_and_settings_are_reported():
    result = find_slots({**BASE, "busy_rows": [{"doctor": "Dr Rao", "start": "soon", "end": None}]})
    assert result["problems"] and "booking 1" in result["problems"][0]
    with pytest.raises(ValueError, match="working_hours keys"):
        find_slots({**BASE, "working_hours": {"monday": [["09:00", "17:00"]]}})
    assert validate_node_config("schedule", {"action": "plan_bookings"})  # needs requests
    assert validate_node_config("schedule", {"action": "find_slots", "working_hours": {"funday": []}})


def test_planned_bookings_start_on_the_time_grid():
    plan = plan_bookings({"requests": [{"id": "A", "m": 50}, {"id": "B", "m": 30}], "duration_field": "m",
                          "resources": ["Tech"], "from": "2026-11-16", "days": 1})
    assert [p["start"][11:] for p in plan["rows"]] == ["09:00", "10:00"]  # B starts 10:00, not 09:50
