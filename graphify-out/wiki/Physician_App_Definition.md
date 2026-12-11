# Physician App Definition

> 76 nodes · cohesion 0.06

## Key Concepts

- **os** (32 connections)
- **setup.py** (31 connections) — `Hephaestus/demo/medical_office/setup.py`
- **Api** (25 connections) — `Hephaestus/demo/medical_office/client.py`
- **run_setup()** (20 connections) — `Hephaestus/demo/medical_office/setup.py`
- **reset.py** (17 connections) — `Hephaestus/demo/medical_office/reset.py`
- **test_setup.py** (17 connections) — `Hephaestus/demo/tests/test_setup.py`
- **.call()** (15 connections) — `Hephaestus/demo/medical_office/client.py`
- **run_reset()** (15 connections) — `Hephaestus/demo/medical_office/reset.py`
- **api_env.py** (15 connections) — `Hephaestus/demo/tests/api_env.py`
- **owner_api()** (14 connections) — `Hephaestus/demo/tests/api_env.py`
- **SetupError** (13 connections) — `Hephaestus/demo/medical_office/client.py`
- **client.py** (11 connections) — `Hephaestus/demo/medical_office/client.py`
- **import_tables()** (9 connections) — `Hephaestus/demo/medical_office/setup.py`
- **update_dictionary()** (9 connections) — `Hephaestus/demo/medical_office/setup.py`
- **test_reset_cancels_runs_left_waiting()** (9 connections) — `Hephaestus/demo/tests/test_setup.py`
- **main()** (8 connections) — `Hephaestus/demo/medical_office/setup.py`
- **read_claude_key()** (8 connections) — `Hephaestus/demo/medical_office/setup.py`
- **_run()** (8 connections) — `Hephaestus/demo/tests/test_setup.py`
- **app_definition.py** (7 connections) — `Hephaestus/demo/medical_office/app_definition.py`
- **install_workflows()** (7 connections) — `Hephaestus/demo/medical_office/setup.py`
- **new_ip()** (7 connections) — `Hephaestus/demo/tests/api_env.py`
- **definition()** (6 connections) — `Hephaestus/demo/medical_office/app_definition.py`
- **install_app()** (6 connections) — `Hephaestus/demo/medical_office/setup.py`
- **Any** (6 connections)
- **upload_transcript()** (6 connections) — `Hephaestus/demo/medical_office/setup.py`
- *... and 51 more nodes in this community*

## Relationships

- [Role Templates & FHIR Simulator](Role_Templates_&_FHIR_Simulator.md) (26 shared connections)
- [Node Execution & Classify Tests](Node_Execution_&_Classify_Tests.md) (13 shared connections)
- [API Auth Dependencies](API_Auth_Dependencies.md) (6 shared connections)
- [Test Fixtures & SSRF Guard](Test_Fixtures_&_SSRF_Guard.md) (5 shared connections)
- [MFA & Signed Downloads](MFA_&_Signed_Downloads.md) (3 shared connections)
- [Object Count Requests](Object_Count_Requests.md) (3 shared connections)
- [Managed Data Stores](Managed_Data_Stores.md) (3 shared connections)
- [Worker Activities & Connectors](Worker_Activities_&_Connectors.md) (3 shared connections)
- [Document Text Extraction](Document_Text_Extraction.md) (2 shared connections)
- [Healthcare Agent Definitions](Healthcare_Agent_Definitions.md) (2 shared connections)
- [Database Init & Seeding](Database_Init_&_Seeding.md) (2 shared connections)
- [Credentials & OAuth Routes](Credentials_&_OAuth_Routes.md) (2 shared connections)

## Source Files

- `Hephaestus/apps/worker/tests/conftest.py`
- `Hephaestus/demo/medical_office/__init__.py`
- `Hephaestus/demo/medical_office/app_definition.py`
- `Hephaestus/demo/medical_office/client.py`
- `Hephaestus/demo/medical_office/ontology.py`
- `Hephaestus/demo/medical_office/reset.py`
- `Hephaestus/demo/medical_office/setup.py`
- `Hephaestus/demo/tests/api_env.py`
- `Hephaestus/demo/tests/test_setup.py`

## Audit Trail

- EXTRACTED: 231 (89%)
- INFERRED: 29 (11%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*