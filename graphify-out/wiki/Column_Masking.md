# Column Masking

> 29 nodes · cohesion 0.13

## Key Concepts

- **masking.py** (21 connections) — `Hephaestus/apps/core/agentforge_core/masking.py`
- **test_masking.py** (16 connections) — `Hephaestus/apps/core/tests/test_masking.py`
- **evasion_problem()** (11 connections) — `Hephaestus/apps/core/agentforge_core/masking.py`
- **mask_rows()** (11 connections) — `Hephaestus/apps/core/agentforge_core/masking.py`
- **mask_value()** (11 connections) — `Hephaestus/apps/core/agentforge_core/masking.py`
- **validate_masking()** (10 connections) — `Hephaestus/apps/core/agentforge_core/masking.py`
- **_as_date()** (5 connections) — `Hephaestus/apps/core/agentforge_core/masking.py`
- **_row_names()** (5 connections) — `Hephaestus/apps/core/agentforge_core/masking.py`
- **_whole_row_problem()** (5 connections) — `Hephaestus/apps/core/agentforge_core/masking.py`
- **parametrize** (5 connections)
- **Any** (4 connections)
- **_subquery_aliases()** (4 connections) — `Hephaestus/apps/core/agentforge_core/masking.py`
- **date** (3 connections)
- **test_each_mode()** (3 connections) — `Hephaestus/apps/core/tests/test_masking.py`
- **test_ordinary_queries_on_a_masked_table_still_work()** (3 connections) — `Hephaestus/apps/core/tests/test_masking.py`
- **test_plain_queries_are_allowed()** (3 connections) — `Hephaestus/apps/core/tests/test_masking.py`
- **test_renaming_or_computing_a_masked_column_is_refused()** (3 connections) — `Hephaestus/apps/core/tests/test_masking.py`
- **test_settings_are_checked()** (3 connections) — `Hephaestus/apps/core/tests/test_masking.py`
- **test_table_aliases_are_not_renames()** (3 connections) — `Hephaestus/apps/core/tests/test_masking.py`
- **test_whole_row_reads_of_a_masked_table_are_refused()** (3 connections) — `Hephaestus/apps/core/tests/test_masking.py`
- **test_rows_masked_by_column_name_in_any_case()** (2 connections) — `Hephaestus/apps/core/tests/test_masking.py`
- **Column masking for sensitive data (names, dates of birth, phone, national ids,…** (1 connections) — `Hephaestus/apps/core/agentforge_core/masking.py`
- **Table names, table aliases and CTE/subquery aliases a query defines (each can…** (1 connections) — `Hephaestus/apps/core/agentforge_core/masking.py`
- **Aliases right after a parenthesised SELECT: '(SELECT ...) t' -> {'t'} (not…** (1 connections) — `Hephaestus/apps/core/agentforge_core/masking.py`
- **Ways to read every column of a row without naming any column - so name-based…** (1 connections) — `Hephaestus/apps/core/agentforge_core/masking.py`
- *... and 4 more nodes in this community*

## Relationships

- [Data Cleaning Blocks](Data_Cleaning_Blocks.md) (7 shared connections)
- [Object Count Requests](Object_Count_Requests.md) (4 shared connections)
- [Company Database Connections](Company_Database_Connections.md) (4 shared connections)
- [Conversation Memory Storage](Conversation_Memory_Storage.md) (3 shared connections)
- [Object Explorer & Service Errors](Object_Explorer_&_Service_Errors.md) (3 shared connections)
- [FHIR Configuration & Resources](FHIR_Configuration_&_Resources.md) (3 shared connections)
- [Worker Activities & Connectors](Worker_Activities_&_Connectors.md) (3 shared connections)
- [Record Write Planning](Record_Write_Planning.md) (2 shared connections)
- [Test Fixtures & SSRF Guard](Test_Fixtures_&_SSRF_Guard.md) (2 shared connections)
- [API Auth Dependencies](API_Auth_Dependencies.md) (1 shared connections)
- [Ontology Core Model](Ontology_Core_Model.md) (1 shared connections)
- [Action Approvals & Retention](Action_Approvals_&_Retention.md) (1 shared connections)

## Source Files

- `Hephaestus/apps/core/agentforge_core/masking.py`
- `Hephaestus/apps/core/tests/test_masking.py`

## Audit Trail

- EXTRACTED: 83 (94%)
- INFERRED: 5 (6%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*