"""Time zones: US clinics get their own local times; India stays the default."""

import pytest

from agentforge_core.builtin_nodes import register_builtin_nodes
from agentforge_core.registry import validate_node_config
from agentforge_core.schedule_blocks import find_slots, parse_datetime
from agentforge_core.timezones import is_timezone, zone


def test_default_is_india_so_old_workflows_do_not_change():
    assert str(parse_datetime("2026-11-16T04:30:00Z")) == "2026-11-16 10:00:00"


def test_utc_time_converted_to_new_york_including_daylight_saving():
    # winter: UTC-5, summer: UTC-4
    assert str(parse_datetime("2026-11-16T15:00:00Z", "America/New_York")) == "2026-11-16 10:00:00"
    assert str(parse_datetime("2026-07-16T14:00:00Z", "America/New_York")) == "2026-07-16 10:00:00"


def test_slots_in_a_us_clinic_use_its_local_hours():
    result = find_slots({
        "timezone": "America/Chicago", "from": "2026-11-16", "days": 1, "duration_minutes": 60, "max_slots": 3,
        "working_hours": {"mon": [["09:00", "12:00"]]},
        # 15:00Z is 09:00 in Chicago (UTC-6) - so the 09:00 slot is taken
        "busy_rows": [{"start": "2026-11-16T15:00:00Z", "end": "2026-11-16T16:00:00Z"}],
    })
    assert [s["start"] for s in result["rows"]] == ["2026-11-16T10:00", "2026-11-16T10:30", "2026-11-16T11:00"]
    assert result["timezone"] == "America/Chicago"


def test_unknown_time_zone_is_a_clear_error():
    assert is_timezone("Europe/London") and not is_timezone("Mars/Base")
    with pytest.raises(ValueError, match="not a time zone"):
        zone("EST5EDT-wrong")


def test_blocks_reject_a_wrong_time_zone_when_saved():
    register_builtin_nodes()
    errors = validate_node_config("schedule", {"action": "find_slots", "timezone": "Mars/Base"})
    assert any("not a time zone" in e for e in errors)
    assert not validate_node_config("schedule", {"action": "find_slots", "timezone": "America/New_York"})
