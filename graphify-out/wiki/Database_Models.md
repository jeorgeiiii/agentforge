# Database Models

> 29 nodes · cohesion 0.10

## Key Concepts

- **models.py** (141 connections) — `Hephaestus/apps/api/app/models.py`
- **Base** (51 connections) — `Hephaestus/apps/api/app/models.py`
- **KnowledgeDocumentRecord** (21 connections) — `Hephaestus/apps/api/app/models.py`
- **index_document()** (12 connections) — `Hephaestus/apps/api/app/services/knowledge.py`
- **AuditChainHead** (10 connections) — `Hephaestus/apps/api/app/models.py`
- **KnowledgeChunkRecord** (9 connections) — `Hephaestus/apps/api/app/models.py`
- **add_document()** (9 connections) — `Hephaestus/apps/api/app/services/knowledge.py`
- **AiUsageRecord** (8 connections) — `Hephaestus/apps/api/app/models.py`
- **PlatformSettingRecord** (8 connections) — `Hephaestus/apps/api/app/models.py`
- **approve_document()** (8 connections) — `Hephaestus/apps/api/app/services/knowledge.py`
- **delete_document()** (8 connections) — `Hephaestus/apps/api/app/services/knowledge.py`
- **_load_document()** (7 connections) — `Hephaestus/apps/api/app/services/knowledge.py`
- **TestRunRecord** (6 connections) — `Hephaestus/apps/api/app/models.py`
- **UserIdentityRecord** (5 connections) — `Hephaestus/apps/api/app/models.py`
- **chunk()** (5 connections) — `Hephaestus/apps/api/app/services/knowledge_text.py`
- **datetime** (2 connections)
- **utc_now()** (2 connections) — `Hephaestus/apps/api/app/models.py`
- **test_indexing_a_document_deleted_meanwhile_does_not_crash()** (2 connections) — `Hephaestus/apps/api/tests/test_knowledge.py`
- **DeclarativeBase** (1 connections)
- **Last position + hash of each chain; updated with compare-and-swap so concurrent…** (1 connections) — `Hephaestus/apps/api/app/models.py`
- **Links an AgentForge user to their account at the company login (the IdP's…** (1 connections) — `Hephaestus/apps/api/app/models.py`
- **Deployment-wide settings the platform super admin controls…** (1 connections) — `Hephaestus/apps/api/app/models.py`
- **One run of a suite against one agent: {question_id: {"run_id", "status",…** (1 connections) — `Hephaestus/apps/api/app/models.py`
- **AI calls outside workflow runs - the editor assistant, AI proposals (platform…** (1 connections) — `Hephaestus/apps/api/app/models.py`
- **Store the original (so citations can link to it) and queue it for indexing.** (1 connections) — `Hephaestus/apps/api/app/services/knowledge.py`
- *... and 4 more nodes in this community*

## Relationships

- [Knowledge Base Service](Knowledge_Base_Service.md) (26 shared connections)
- [Action Approvals & Retention](Action_Approvals_&_Retention.md) (11 shared connections)
- [File Storage & Downloads](File_Storage_&_Downloads.md) (11 shared connections)
- [API Auth Dependencies](API_Auth_Dependencies.md) (10 shared connections)
- [Knowledge Tests & Env Config](Knowledge_Tests_&_Env_Config.md) (9 shared connections)
- [Auth Sessions & Tokens](Auth_Sessions_&_Tokens.md) (9 shared connections)
- [Core API Tests](Core_API_Tests.md) (8 shared connections)
- [Knowledge Routes](Knowledge_Routes.md) (8 shared connections)
- [Apps Service](Apps_Service.md) (7 shared connections)
- [Fleet & Run Access](Fleet_&_Run_Access.md) (7 shared connections)
- [Database Init & Seeding](Database_Init_&_Seeding.md) (6 shared connections)
- [Workspace Usage & Limits](Workspace_Usage_&_Limits.md) (6 shared connections)

## Source Files

- `Hephaestus/apps/api/app/models.py`
- `Hephaestus/apps/api/app/services/knowledge.py`
- `Hephaestus/apps/api/app/services/knowledge_text.py`
- `Hephaestus/apps/api/tests/test_knowledge.py`

## Audit Trail

- EXTRACTED: 253 (89%)
- INFERRED: 32 (11%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*