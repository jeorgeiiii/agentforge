# Fleet Kill Switch Tests

> 14 nodes · cohesion 0.26

## Key Concepts

- **test_fleet.py** (20 connections) — `Hephaestus/apps/api/tests/test_fleet.py`
- **test_pausing_an_agent_stops_new_runs_and_cancels_running_ones()** (8 connections) — `Hephaestus/apps/api/tests/test_fleet.py`
- **FakeTemporal** (6 connections) — `Hephaestus/apps/api/tests/test_fleet.py`
- **_graph()** (6 connections) — `Hephaestus/apps/api/tests/test_fleet.py`
- **test_fleet_lists_every_agent_with_health()** (6 connections) — `Hephaestus/apps/api/tests/test_fleet.py`
- **test_runs_across_agents_newest_first()** (6 connections) — `Hephaestus/apps/api/tests/test_fleet.py`
- **test_workspace_kill_switch_is_for_owners_and_covers_every_agent()** (6 connections) — `Hephaestus/apps/api/tests/test_fleet.py`
- **_ws()** (6 connections) — `Hephaestus/apps/api/tests/test_fleet.py`
- **_runs()** (5 connections) — `Hephaestus/apps/api/tests/test_fleet.py`
- **.get_workflow_handle()** (2 connections) — `Hephaestus/apps/api/tests/test_fleet.py`
- **cancel()** (1 connections) — `Hephaestus/apps/api/tests/test_fleet.py`
- **.__init__()** (1 connections) — `Hephaestus/apps/api/tests/test_fleet.py`
- **.start_workflow()** (1 connections) — `Hephaestus/apps/api/tests/test_fleet.py`
- **Agentic OS: fleet view, runs across agents, and the kill switch (PRD R-12,…** (1 connections) — `Hephaestus/apps/api/tests/test_fleet.py`

## Relationships

- [Account Management Tests](Account_Management_Tests.md) (7 shared connections)
- [Core API Tests](Core_API_Tests.md) (6 shared connections)
- [App Chart Tests](App_Chart_Tests.md) (5 shared connections)
- [Fleet & Run Access](Fleet_&_Run_Access.md) (3 shared connections)
- [Hash-Chained Audit Log](Hash-Chained_Audit_Log.md) (2 shared connections)
- [Auto Test Question Suites](Auto_Test_Question_Suites.md) (1 shared connections)
- [Database Init & Seeding](Database_Init_&_Seeding.md) (1 shared connections)
- [Database Models](Database_Models.md) (1 shared connections)
- [Run Observability Tests](Run_Observability_Tests.md) (1 shared connections)

## Source Files

- `Hephaestus/apps/api/tests/test_fleet.py`

## Audit Trail

- EXTRACTED: 49 (96%)
- INFERRED: 2 (4%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*