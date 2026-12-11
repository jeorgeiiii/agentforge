# Schema Discovery

> 42 nodes · cohesion 0.11

## Key Concepts

- **core/tests/test_discovery.py** (30 connections) — `Hephaestus/apps/core/tests/test_discovery.py`
- **agentforge_core/discovery.py** (19 connections) — `Hephaestus/apps/core/agentforge_core/discovery.py`
- **apply_ai_suggestions()** (11 connections) — `Hephaestus/apps/core/agentforge_core/discovery.py`
- **propose_ontology()** (10 connections) — `Hephaestus/apps/core/agentforge_core/discovery.py`
- **check_against_report()** (9 connections) — `Hephaestus/apps/core/agentforge_core/discovery.py`
- **infer_links()** (8 connections) — `Hephaestus/apps/core/agentforge_core/discovery.py`
- **key_candidates()** (8 connections) — `Hephaestus/apps/core/agentforge_core/discovery.py`
- **Any** (8 connections)
- **_base()** (8 connections) — `Hephaestus/apps/core/tests/test_discovery.py`
- **ai_limits()** (6 connections) — `Hephaestus/apps/core/agentforge_core/discovery.py`
- **ai_messages()** (6 connections) — `Hephaestus/apps/core/agentforge_core/discovery.py`
- **as_name()** (6 connections) — `Hephaestus/apps/core/agentforge_core/discovery.py`
- **test_good_suggestions_are_applied_and_links_follow_renames()** (6 connections) — `Hephaestus/apps/core/tests/test_discovery.py`
- **suggest_mask()** (5 connections) — `Hephaestus/apps/core/agentforge_core/discovery.py`
- **_ai()** (5 connections) — `Hephaestus/apps/core/tests/test_discovery.py`
- **test_invented_tables_columns_names_and_concepts_are_ignored()** (5 connections) — `Hephaestus/apps/core/tests/test_discovery.py`
- **test_proposal_is_valid_masks_sensitive_columns_and_never_replaces_existing_types()** (5 connections) — `Hephaestus/apps/core/tests/test_discovery.py`
- **_json_object()** (4 connections) — `Hephaestus/apps/core/agentforge_core/discovery.py`
- **property_type()** (4 connections) — `Hephaestus/apps/core/agentforge_core/discovery.py`
- **test_masks_can_only_get_stricter()** (4 connections) — `Hephaestus/apps/core/tests/test_discovery.py`
- **_label()** (3 connections) — `Hephaestus/apps/core/agentforge_core/discovery.py`
- **_tokens()** (3 connections) — `Hephaestus/apps/core/agentforge_core/discovery.py`
- **test_a_broken_reply_leaves_the_code_proposal_unchanged()** (3 connections) — `Hephaestus/apps/core/tests/test_discovery.py`
- **test_invented_tables_or_columns_are_rejected()** (3 connections) — `Hephaestus/apps/core/tests/test_discovery.py`
- **test_key_candidates()** (3 connections) — `Hephaestus/apps/core/tests/test_discovery.py`
- *... and 17 more nodes in this community*

## Relationships

- [Data Cleaning Blocks](Data_Cleaning_Blocks.md) (6 shared connections)
- [Ontology Core Model](Ontology_Core_Model.md) (5 shared connections)
- [Company Database Connections](Company_Database_Connections.md) (4 shared connections)
- [Ontology Service](Ontology_Service.md) (4 shared connections)
- [Role Templates & FHIR Simulator](Role_Templates_&_FHIR_Simulator.md) (2 shared connections)
- [API Auth Dependencies](API_Auth_Dependencies.md) (1 shared connections)
- [Test Fixtures & SSRF Guard](Test_Fixtures_&_SSRF_Guard.md) (1 shared connections)

## Source Files

- `Hephaestus/apps/core/agentforge_core/discovery.py`
- `Hephaestus/apps/core/tests/test_discovery.py`

## Audit Trail

- EXTRACTED: 112 (97%)
- INFERRED: 4 (3%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*