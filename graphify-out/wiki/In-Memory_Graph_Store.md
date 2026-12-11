# In-Memory Graph Store

> 13 nodes · cohesion 0.15

## Key Concepts

- **MemoryGraph** (16 connections) — `Hephaestus/apps/api/app/services/helix.py`
- **store()** (4 connections) — `Hephaestus/apps/api/tests/test_helix.py`
- **.upsert_nodes()** (2 connections) — `Hephaestus/apps/api/app/services/helix.py`
- **.delete_link()** (1 connections) — `Hephaestus/apps/api/app/services/helix.py`
- **.delete_nodes()** (1 connections) — `Hephaestus/apps/api/app/services/helix.py`
- **.delete_source()** (1 connections) — `Hephaestus/apps/api/app/services/helix.py`
- **.delete_workspace()** (1 connections) — `Hephaestus/apps/api/app/services/helix.py`
- **.healthy()** (1 connections) — `Hephaestus/apps/api/app/services/helix.py`
- **.__init__()** (1 connections) — `Hephaestus/apps/api/app/services/helix.py`
- **.node_hashes()** (1 connections) — `Hephaestus/apps/api/app/services/helix.py`
- **.replace_edges()** (1 connections) — `Hephaestus/apps/api/app/services/helix.py`
- **In-process store: tests and local demos (HELIX_URL=memory://). Not for…** (1 connections) — `Hephaestus/apps/api/app/services/helix.py`
- **fixture** (1 connections)

## Relationships

- [HelixDB Graph Sync](HelixDB_Graph_Sync.md) (2 shared connections)
- [HelixDB Store Tests](HelixDB_Store_Tests.md) (2 shared connections)
- [HelixDB Graph Sync Tests](HelixDB_Graph_Sync_Tests.md) (1 shared connections)
- [Auto-Generated Test Suites](Auto-Generated_Test_Suites.md) (1 shared connections)
- [Graph Store Interface](Graph_Store_Interface.md) (1 shared connections)
- [HelixDB HTTP Client](HelixDB_HTTP_Client.md) (1 shared connections)

## Source Files

- `Hephaestus/apps/api/app/services/helix.py`
- `Hephaestus/apps/api/tests/test_helix.py`

## Audit Trail

- EXTRACTED: 20 (100%)
- INFERRED: 0 (0%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*