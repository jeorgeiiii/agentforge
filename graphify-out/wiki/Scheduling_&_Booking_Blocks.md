# Scheduling & Booking Blocks

> 54 nodes · cohesion 0.08

## Key Concepts

- **schedule_blocks.py** (25 connections) — `Hephaestus/apps/core/agentforge_core/schedule_blocks.py`
- **test_timezones.py** (17 connections) — `Hephaestus/apps/core/tests/test_timezones.py`
- **parse_datetime()** (15 connections) — `Hephaestus/apps/core/agentforge_core/schedule_blocks.py`
- **plan_bookings()** (15 connections) — `Hephaestus/apps/core/agentforge_core/schedule_blocks.py`
- **test_schedule_blocks.py** (15 connections) — `Hephaestus/apps/core/tests/test_schedule_blocks.py`
- **find_slots()** (14 connections) — `Hephaestus/apps/core/agentforge_core/schedule_blocks.py`
- **timezones.py** (14 connections) — `Hephaestus/apps/core/agentforge_core/timezones.py`
- **free_time()** (9 connections) — `Hephaestus/apps/core/agentforge_core/schedule_blocks.py`
- **_busy_by_resource()** (8 connections) — `Hephaestus/apps/core/agentforge_core/schedule_blocks.py`
- **Any** (8 connections)
- **_windows()** (8 connections) — `Hephaestus/apps/core/agentforge_core/schedule_blocks.py`
- **is_timezone()** (8 connections) — `Hephaestus/apps/core/agentforge_core/timezones.py`
- **today_in()** (8 connections) — `Hephaestus/apps/core/agentforge_core/timezones.py`
- **zone()** (8 connections) — `Hephaestus/apps/core/agentforge_core/timezones.py`
- **_on_grid()** (6 connections) — `Hephaestus/apps/core/agentforge_core/schedule_blocks.py`
- **now_in()** (6 connections) — `Hephaestus/apps/core/agentforge_core/timezones.py`
- **to_local()** (6 connections) — `Hephaestus/apps/core/agentforge_core/timezones.py`
- **functools** (5 connections)
- **_with_timezone_check()** (5 connections) — `Hephaestus/apps/core/agentforge_core/builtin_nodes.py`
- **_resources()** (5 connections) — `Hephaestus/apps/core/agentforge_core/schedule_blocks.py`
- **_settings()** (5 connections) — `Hephaestus/apps/core/agentforge_core/schedule_blocks.py`
- **_subtract()** (5 connections) — `Hephaestus/apps/core/agentforge_core/schedule_blocks.py`
- **Interval** (5 connections)
- **test_bad_bookings_and_settings_are_reported()** (4 connections) — `Hephaestus/apps/core/tests/test_schedule_blocks.py`
- **test_unknown_time_zone_is_a_clear_error()** (4 connections) — `Hephaestus/apps/core/tests/test_timezones.py`
- *... and 29 more nodes in this community*

## Relationships

- [Built-in Node Specs](Built-in_Node_Specs.md) (11 shared connections)
- [Worker Activities & Connectors](Worker_Activities_&_Connectors.md) (8 shared connections)
- [Test Fixtures & SSRF Guard](Test_Fixtures_&_SSRF_Guard.md) (4 shared connections)
- [Data Cleaning Blocks](Data_Cleaning_Blocks.md) (3 shared connections)
- [Company Database Connections](Company_Database_Connections.md) (3 shared connections)
- [Settings & Rate Limiting](Settings_&_Rate_Limiting.md) (2 shared connections)
- [MFA & Signed Downloads](MFA_&_Signed_Downloads.md) (2 shared connections)
- [Graph Compiler & Validation](Graph_Compiler_&_Validation.md) (2 shared connections)
- [Run Routes](Run_Routes.md) (1 shared connections)
- [FHIR Configuration & Resources](FHIR_Configuration_&_Resources.md) (1 shared connections)
- [API Auth Dependencies](API_Auth_Dependencies.md) (1 shared connections)
- [Object Explorer & Service Errors](Object_Explorer_&_Service_Errors.md) (1 shared connections)

## Source Files

- `Hephaestus/apps/core/agentforge_core/builtin_nodes.py`
- `Hephaestus/apps/core/agentforge_core/schedule_blocks.py`
- `Hephaestus/apps/core/agentforge_core/timezones.py`
- `Hephaestus/apps/core/tests/test_schedule_blocks.py`
- `Hephaestus/apps/core/tests/test_timezones.py`

## Audit Trail

- EXTRACTED: 152 (96%)
- INFERRED: 7 (4%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*