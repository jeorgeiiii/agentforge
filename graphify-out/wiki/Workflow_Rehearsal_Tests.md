# Workflow Rehearsal Tests

> 31 nodes · cohesion 0.17

## Key Concepts

- **Practice** (27 connections) — `Hephaestus/demo/tests/run_env.py`
- **.run()** (18 connections) — `Hephaestus/demo/tests/run_env.py`
- **test_agents_layer1.py** (14 connections) — `Hephaestus/demo/tests/test_agents_layer1.py`
- **.rows()** (11 connections) — `Hephaestus/demo/tests/run_env.py`
- **test_agents_layer2.py** (11 connections) — `Hephaestus/demo/tests/test_agents_layer2.py`
- **rehearse()** (10 connections) — `Hephaestus/demo/rehearse.py`
- **.tasks()** (10 connections) — `Hephaestus/demo/tests/run_env.py`
- **test_lab_coordinator_is_idempotent()** (5 connections) — `Hephaestus/demo/tests/test_agents_layer1.py`
- **test_lab_delivered_then_manual_run()** (5 connections) — `Hephaestus/demo/tests/test_agents_layer1.py`
- **test_receptionist_escalates_mixed_message()** (5 connections) — `Hephaestus/demo/tests/test_agents_layer1.py`
- **test_documentation_needs_approval_before_final()** (5 connections) — `Hephaestus/demo/tests/test_agents_layer2.py`
- **test_engagement_respects_opt_out()** (5 connections) — `Hephaestus/demo/tests/test_agents_layer2.py`
- **.__init__()** (4 connections) — `Hephaestus/demo/tests/run_env.py`
- **Any** (4 connections)
- **test_an_urgent_message_gets_a_task_even_if_the_ai_does_nothing()** (4 connections) — `Hephaestus/demo/tests/test_agents_layer1.py`
- **test_chief_of_staff_lists_authorisations_first()** (4 connections) — `Hephaestus/demo/tests/test_agents_layer1.py`
- **test_lab_loop_closes_step_by_step()** (4 connections) — `Hephaestus/demo/tests/test_agents_layer1.py`
- **test_lab_loop_steps_only_in_order_and_need_a_decision()** (4 connections) — `Hephaestus/demo/tests/test_agents_layer1.py`
- **test_receptionist_asks_for_dob_when_ambiguous()** (4 connections) — `Hephaestus/demo/tests/test_agents_layer1.py`
- **test_care_plan_flags_stalled_referral()** (4 connections) — `Hephaestus/demo/tests/test_agents_layer2.py`
- **test_scheduler_books_nothing_when_rejected()** (4 connections) — `Hephaestus/demo/tests/test_agents_layer2.py`
- **test_scheduler_skips_ed_shifts()** (4 connections) — `Hephaestus/demo/tests/test_agents_layer2.py`
- **test_records_analyst_cites_fhir_ids()** (3 connections) — `Hephaestus/demo/tests/test_agents_layer1.py`
- **lab_rules()** (2 connections) — `Hephaestus/demo/tests/test_agents_layer1.py`
- **Path** (1 connections)
- *... and 6 more nodes in this community*

## Relationships

- [Role Templates & FHIR Simulator](Role_Templates_&_FHIR_Simulator.md) (11 shared connections)
- [Test Fixtures & SSRF Guard](Test_Fixtures_&_SSRF_Guard.md) (2 shared connections)
- [Physician App Definition](Physician_App_Definition.md) (1 shared connections)
- [Managed Data Stores](Managed_Data_Stores.md) (1 shared connections)
- [Temporal Workflow Activities](Temporal_Workflow_Activities.md) (1 shared connections)
- [Agent Loop Runtime](Agent_Loop_Runtime.md) (1 shared connections)
- [Object Count Requests](Object_Count_Requests.md) (1 shared connections)

## Source Files

- `Hephaestus/demo/rehearse.py`
- `Hephaestus/demo/tests/run_env.py`
- `Hephaestus/demo/tests/test_agents_layer1.py`
- `Hephaestus/demo/tests/test_agents_layer2.py`

## Audit Trail

- EXTRACTED: 64 (65%)
- INFERRED: 34 (35%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*