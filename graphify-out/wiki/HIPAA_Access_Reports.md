# HIPAA Access Reports

> 19 nodes · cohesion 0.19

## Key Concepts

- **test_masking_audit.py** (25 connections) — `Hephaestus/apps/api/tests/test_masking_audit.py`
- **test_access_report.py** (17 connections) — `Hephaestus/apps/api/tests/test_access_report.py`
- **csv** (11 connections)
- **test_the_report_names_agent_model_and_patients_but_never_values()** (9 connections) — `Hephaestus/apps/api/tests/test_access_report.py`
- **_clinic()** (9 connections) — `Hephaestus/apps/api/tests/test_masking_audit.py`
- **to_csv()** (7 connections) — `Hephaestus/apps/api/app/services/access_report.py`
- **export_csv()** (6 connections) — `Hephaestus/apps/api/app/services/audit.py`
- **_events()** (5 connections) — `Hephaestus/apps/api/tests/test_masking_audit.py`
- **test_workflows_get_masked_values_and_every_read_is_logged()** (5 connections) — `Hephaestus/apps/api/tests/test_masking_audit.py`
- **clinic_db()** (4 connections) — `Hephaestus/apps/api/tests/test_masking_audit.py`
- **test_agents_are_told_which_columns_are_masked()** (4 connections) — `Hephaestus/apps/api/tests/test_masking_audit.py`
- **test_people_see_masked_values_unless_their_role_is_allowed()** (4 connections) — `Hephaestus/apps/api/tests/test_masking_audit.py`
- **test_same_masking_and_audit_on_a_bank_database()** (4 connections) — `Hephaestus/apps/api/tests/test_masking_audit.py`
- **bank_db()** (3 connections) — `Hephaestus/apps/api/tests/test_masking_audit.py`
- **test_wrong_masking_settings_are_explained()** (3 connections) — `Hephaestus/apps/api/tests/test_masking_audit.py`
- **test_csv_cells_are_formula_safe_and_empty_cells_stay_empty()** (2 connections) — `Hephaestus/apps/api/tests/test_access_report.py`
- **fixture** (2 connections)
- **HIPAA access report: who read which records, through which agent and AI model -…** (1 connections) — `Hephaestus/apps/api/tests/test_access_report.py`
- **Masking + field-access audit - on a clinic database and on a bank customer…** (1 connections) — `Hephaestus/apps/api/tests/test_masking_audit.py`

## Relationships

- [Fleet & Run Access](Fleet_&_Run_Access.md) (10 shared connections)
- [Account Management Tests](Account_Management_Tests.md) (7 shared connections)
- [Core API Tests](Core_API_Tests.md) (7 shared connections)
- [Document Text Extraction](Document_Text_Extraction.md) (4 shared connections)
- [Settings & Rate Limiting](Settings_&_Rate_Limiting.md) (4 shared connections)
- [Managed Data Stores](Managed_Data_Stores.md) (3 shared connections)
- [HIPAA Access Report Builder](HIPAA_Access_Report_Builder.md) (3 shared connections)
- [Hash-Chained Audit Log](Hash-Chained_Audit_Log.md) (3 shared connections)
- [Synthetic Practice Data](Synthetic_Practice_Data.md) (2 shared connections)
- [API Auth Dependencies](API_Auth_Dependencies.md) (2 shared connections)
- [Role Templates & FHIR Simulator](Role_Templates_&_FHIR_Simulator.md) (2 shared connections)
- [Audit Log Export](Audit_Log_Export.md) (2 shared connections)

## Source Files

- `Hephaestus/apps/api/app/services/access_report.py`
- `Hephaestus/apps/api/app/services/audit.py`
- `Hephaestus/apps/api/tests/test_access_report.py`
- `Hephaestus/apps/api/tests/test_masking_audit.py`

## Audit Trail

- EXTRACTED: 88 (98%)
- INFERRED: 2 (2%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*