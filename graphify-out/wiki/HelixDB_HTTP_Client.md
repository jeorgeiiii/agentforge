# HelixDB HTTP Client

> 21 nodes · cohesion 0.27

## Key Concepts

- **HttpHelix** (24 connections) — `Hephaestus/apps/api/app/services/helix.py`
- **._send()** (14 connections) — `Hephaestus/apps/api/app/services/helix.py`
- **test_http_requests_are_well_formed_and_scoped()** (13 connections) — `Hephaestus/apps/api/tests/test_helix.py`
- **._dsl()** (12 connections) — `Hephaestus/apps/api/app/services/helix.py`
- **.upsert_nodes()** (8 connections) — `Hephaestus/apps/api/app/services/helix.py`
- **._where()** (7 connections) — `Hephaestus/apps/api/app/services/helix.py`
- **.neighbours()** (6 connections) — `Hephaestus/apps/api/app/services/helix.py`
- **.node_hashes()** (6 connections) — `Hephaestus/apps/api/app/services/helix.py`
- **.replace_edges()** (6 connections) — `Hephaestus/apps/api/app/services/helix.py`
- **.delete_nodes()** (5 connections) — `Hephaestus/apps/api/app/services/helix.py`
- **._ensure_indexes()** (5 connections) — `Hephaestus/apps/api/app/services/helix.py`
- **.similar()** (5 connections) — `Hephaestus/apps/api/app/services/helix.py`
- **.delete_source()** (4 connections) — `Hephaestus/apps/api/app/services/helix.py`
- **.delete_workspace()** (4 connections) — `Hephaestus/apps/api/app/services/helix.py`
- **.delete_link()** (3 connections) — `Hephaestus/apps/api/app/services/helix.py`
- **Any** (2 connections)
- **.healthy()** (1 connections) — `Hephaestus/apps/api/app/services/helix.py`
- **.__init__()** (1 connections) — `Hephaestus/apps/api/app/services/helix.py`
- **A HelixDB server (the `helixdb` container). Writes are not retried after a…** (1 connections) — `Hephaestus/apps/api/app/services/helix.py`
- **New edges are added first (marked with a new generation), then the older ones…** (1 connections) — `Hephaestus/apps/api/app/services/helix.py`
- **Without a server: every HTTP request builds, goes to /v2/query, and names the…** (1 connections) — `Hephaestus/apps/api/tests/test_helix.py`

## Relationships

- [HelixDB Store Tests](HelixDB_Store_Tests.md) (8 shared connections)
- [HelixDB Graph Sync](HelixDB_Graph_Sync.md) (3 shared connections)
- [Object Explorer & Service Errors](Object_Explorer_&_Service_Errors.md) (2 shared connections)
- [In-Memory Graph Store](In-Memory_Graph_Store.md) (1 shared connections)
- [Graph Store Interface](Graph_Store_Interface.md) (1 shared connections)

## Source Files

- `Hephaestus/apps/api/app/services/helix.py`
- `Hephaestus/apps/api/tests/test_helix.py`

## Audit Trail

- EXTRACTED: 63 (88%)
- INFERRED: 9 (12%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*