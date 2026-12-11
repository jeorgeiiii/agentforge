# HelixDB Store Tests

> 18 nodes · cohesion 0.24

## Key Concepts

- **test_helix.py** (31 connections) — `Hephaestus/apps/api/tests/test_helix.py`
- **GraphNode** (15 connections) — `Hephaestus/apps/api/app/services/helix.py`
- **_ws()** (7 connections) — `Hephaestus/apps/api/tests/test_helix.py`
- **_capture()** (6 connections) — `Hephaestus/apps/api/tests/test_helix.py`
- **_vec()** (6 connections) — `Hephaestus/apps/api/tests/test_helix.py`
- **test_http_similar_ranks_by_order_not_a_distance_field()** (4 connections) — `Hephaestus/apps/api/tests/test_helix.py`
- **test_http_upsert_clears_the_vector_when_the_text_is_gone()** (4 connections) — `Hephaestus/apps/api/tests/test_helix.py`
- **test_similar_ranks_by_cosine()** (4 connections) — `Hephaestus/apps/api/tests/test_helix.py`
- **test_upsert_and_hashes()** (4 connections) — `Hephaestus/apps/api/tests/test_helix.py`
- **test_workspaces_never_mix()** (4 connections) — `Hephaestus/apps/api/tests/test_helix.py`
- **test_an_unreachable_server_is_unavailable()** (3 connections) — `Hephaestus/apps/api/tests/test_helix.py`
- **test_delete_nodes_keeps_the_rest()** (3 connections) — `Hephaestus/apps/api/tests/test_helix.py`
- **test_delete_source()** (3 connections) — `Hephaestus/apps/api/tests/test_helix.py`
- **test_http_replace_edges_adds_new_before_dropping_old()** (3 connections) — `Hephaestus/apps/api/tests/test_helix.py`
- **test_neighbours_both_directions()** (3 connections) — `Hephaestus/apps/api/tests/test_helix.py`
- **fake_post()** (2 connections) — `Hephaestus/apps/api/tests/test_helix.py`
- **fake_post()** (2 connections) — `Hephaestus/apps/api/tests/test_helix.py`
- **The graph store behind every HelixDB call (HelixDB slice, task 2): an in-memory…** (1 connections) — `Hephaestus/apps/api/tests/test_helix.py`

## Relationships

- [HelixDB HTTP Client](HelixDB_HTTP_Client.md) (8 shared connections)
- [HelixDB Graph Sync](HelixDB_Graph_Sync.md) (7 shared connections)
- [Production Settings Checks](Production_Settings_Checks.md) (5 shared connections)
- [Settings & Rate Limiting](Settings_&_Rate_Limiting.md) (3 shared connections)
- [In-Memory Graph Store](In-Memory_Graph_Store.md) (2 shared connections)
- [Graph Store Interface](Graph_Store_Interface.md) (1 shared connections)
- [Physician App Definition](Physician_App_Definition.md) (1 shared connections)
- [Temporal Workflow Activities](Temporal_Workflow_Activities.md) (1 shared connections)
- [Test Fixtures & SSRF Guard](Test_Fixtures_&_SSRF_Guard.md) (1 shared connections)
- [API Auth Dependencies](API_Auth_Dependencies.md) (1 shared connections)
- [Role Templates & FHIR Simulator](Role_Templates_&_FHIR_Simulator.md) (1 shared connections)

## Source Files

- `Hephaestus/apps/api/app/services/helix.py`
- `Hephaestus/apps/api/tests/test_helix.py`

## Audit Trail

- EXTRACTED: 65 (96%)
- INFERRED: 3 (4%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*