# AgentForge modules

AgentForge is sold as **three products** (see `EDITIONS.md`): Agentic AI platform, Agentic OS and App builder. Under
them sit 13 platform modules, listed below. Domain packs (Medical, ITSM, HRMS, CRM) sit on top and use the modules;
they are not modules themselves.

| Product | Platform modules it uses |
|---|---|
| Agentic AI platform | 2 Agent studio, 4 Model gateway, 5 Data gateway, 6 Knowledge, 7 Connectors, 9 Guardrails and evals |
| Agentic OS | 3 Runtime, 8 Agent registry and router, 10 Observability and audit, 11 Tasks and inbox, quotas and retention |
| App builder | 12 App builder |
| Shared by all | 1 Identity and access, 13 Deployment and editions |

Status key: **Exists** = in the code today · **Partial** = started, needs work · **New** = to build.

| # | Module | What it owns | Status | Where it lives today |
|---|---|---|---|---|
| 1 | Identity and access | Login, SSO, workspaces, roles, permission keys (`module.feature.action`), editions | Partial (editions and super admin done 13 Nov; 3 fixed roles; SSO paused; no feature keys yet) | `api/app/services/auth.py`, `authz.py`, `sso.py`, `teams.py` |
| 2 | Agent studio | Visual graph editor, node forms, hephaestus that drafts graphs | Exists | `web/app/editor`, `api/app/hephaestus.py` |
| 3 | Runtime | Durable runs, approvals, waits, sub-agents, retries, triggers | Exists | `worker/workflow.py`, `worker/activities.py`, `api/app/services/triggers.py` |
| 4 | Model gateway | Providers, model per node, fallback on limits, local models (vLLM/Ollama), budgets | Partial (OpenAI-compatible only, no per-agent budget) | `worker/activities.py` (`chat_completion`) |
| 5 | Data gateway | Read-only company databases, data dictionary, masking, governed writes with approval | Exists | `api/app/services/data_sources.py`, `data_writes.py`, `core/masking.py` |
| 6 | Knowledge | Documents, retrieval with citations, per-user filtering | Partial (document reading; retrieval to be checked and built) | `worker/documents.py`, `core/document_blocks.py` |
| 7 | Connectors | Integration catalog, OAuth, credential vault, FHIR, MCP | Partial (no MCP; FHIR read-only) | `core/connectors.py`, `core/fhir.py`, `api/app/services/credentials.py` |
| 8 | Agent registry and router | Published agents, agent cards, front agent that routes to specialists, A2A | New | - |
| 9 | Guardrails and evals | Scope check, prompt-injection defence, output check, in/out/attack test sets | New | - |
| 10 | Observability and audit | Tokens and cost per run/agent/model, OpenTelemetry, hash-chained audit log | Exists | `api/app/services/observability.py`, `audit.py` |
| 11 | Tasks and inbox | Work queue for people, approvals, follow-ups | Exists | `api/app/services/tasks.py`, `web/app/tasks` |
| 12 | App builder | Pages, entities, lifecycle state machines, themes, publish | New (later; reuse Dorados config-driven widgets) | `web/app/use/[gid]` is the only end-user page today |
| 13 | Deployment and editions | Docker/Helm, HA, backups, air-gapped profile, licence and edition config | Partial (single-server compose) | `infra/` |

## Order

1. Security clean-up (see `SECURITY_NOTICE.md`).
2. Module 1: editions and super admin (done), then feature-level permission keys. Every later module checks permissions through it.
3. Medical pilot (see `USECASE_MEDICAL.md`): uses modules 3, 4, 5, 7, 9, 10, 11 and the first version of 8.
4. Module 8 in full (registry, MCP, A2A), then module 9 in full.
5. Module 13 hardening for on-prem customers.
6. Module 12 (app builder), first proof app: ITSM.
