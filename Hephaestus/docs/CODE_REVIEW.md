# AgentForge code review (before Phase 0)

_14 Nov 2026 · reviewed: `~/Documents/agentforge` (API, core, worker, web, infra) · reviewer: Claude for Vaibhav Pathak_

## Verdict

**Keep the codebase and extend it.** The hard parts are built and are mostly well designed, so nothing here justifies a rewrite. There are 3 high findings. All three are small to fix and should be fixed before the first commit or during Phase 0.

| Area | Size |
|---|---|
| API (FastAPI) | ~13,400 lines, 92 files |
| Core library | ~5,800 lines |
| Worker (Temporal) | ~4,600 lines, 29 files |
| Web (Next.js) | ~7,400 lines, 52 files |
| Tests | ~290 test functions across API, core and worker; no web tests |

## What is good (keep as is)

- **Data gateway is read-only in two layers.** The connection itself is read-only (`default_transaction_read_only`, `SET SESSION TRANSACTION READ ONLY`), and the statement is also checked; query values are bound as parameters.
- **Vault keys never enter Temporal history.** The API key is fetched inside the activity.
- **Outbound URLs are checked against private and internal hosts** (`validate_public_http_url`).
- **Production start-up check** (`services/production.py`). The API refuses to start with unsafe settings, for example `AUTH_REQUIRED` off.
- **API hardening in production.** API docs are off, security headers are set on every response, and session cookies are HttpOnly with SameSite=Lax.
- **Logging.** Every request has a request id; logs can be JSON; health and readiness endpoints exist.
- **Schema and dependencies.** Alembic manages the schema; Python dependencies are locked with `uv.lock`, and the web has `package-lock.json`.
- **Tracking.** The audit log is hash-chained, the module gate (editions) works, and cost is tracked per run.

## Findings

### High

| ID | Finding | Risk | Fix | When |
|---|---|---|---|---|
| H1 | The `/copilot/*` API endpoints (suggest, stream, generate, edit, explain, apply_patch, validate) have **no sign-in check**, only an IP rate limit of 20 a minute | Anyone who reaches the API can spend the copilot model key (OWASP LLM06, S-15) | Require a signed-in user with the Studio build permission; count tokens against the workspace budget | Phase 0 |
| H2 | **Two copilots exist.** The web route `apps/web/app/api/chat` calls Groq directly with `GROQ_API_KEY` from the Next.js server, and the API has its own copilot | The web copilot bypasses the model gateway: no cost record, no audit, no masking, no provider allow-list, no Claude | Keep one copilot, in the API, behind the model gateway; the web route becomes a thin authenticated proxy or is removed | Phase 1 (with M-02/M-04) |
| H3 | A **Supabase direct-read path** remains in the web (`lib/supabase.ts`, used by `lib/api.ts`). If the `NEXT_PUBLIC_SUPABASE_*` variables are set, the browser reads graphs and chat history straight from Supabase with the anon key | It bypasses API sign-in, workspace scope and the module gate. It is off by default, but it is a trap | Delete `lib/supabase.ts`, the `@supabase/supabase-js` dependency, the Supabase settings in `config.py` and `infra/supabase/` | Phase 0 |

### Medium

| ID | Finding | Fix | When |
|---|---|---|---|
| M1 | An LLM block's `base_url` overrides the saved credential's `base_url`, so a builder can send a stored API key to any public URL (key exfiltration) | Take `base_url` only from the credential, or require the same host; keep an allow-list of model hosts (S-08) | Phase 0 |
| M2 | `AUTH_REQUIRED` defaults to `false`. Production is protected by the start-up check, but a staging or demo server not marked production runs open | Default to `true`; open single-user mode only with an explicit development flag | Phase 0 |
| M3 | Only 3 workspace roles exist (viewer, editor, owner) and there is no permission catalog | Expected; build I-01 to I-05 | Phase 0-1 |
| M4 | The rate limiter falls back to in-memory counters if Redis is unreachable, so limits apply per process under HA | In production, refuse to start without Redis or fail closed | Phase 1 |
| M5 | Worker tests need the Temporal test server, which is downloaded at run time (blocked in some sandboxes) | Cache it in CI | Phase 0 |
| M6 | The web has no type-check, lint or tests in CI | Add `tsc --noEmit`, ESLint and a few Playwright smoke tests | Phase 0 (type-check), Phase 1 (smoke tests) |
| M7 | Sign-up is open to any email domain, and it answers "an account with this email already exists", which reveals who is registered. There is no forgot password, change password or email verification | No open sign-up; invitation, SSO or allow-listed domains only; neutral responses; add forgot and change password per OWASP (PRD I-18 to I-25) | Phase 0 |

### Low and clean-up

| ID | Finding | Fix |
|---|---|---|
| L1 | `apps/api/app/main_full.py` is an old second entry point with no auth, module gate or security headers | Delete |
| L2 | Empty leftovers: `apps/api/src/api/`, `apps/api/storage/ws-1/22/`, `packages/graph-schema/`, and `infra/docker/docker-compose.yml`, which is an empty folder | Delete |
| L3 | `apps/api/storage/` (local file storage) is not in `.gitignore` | Add it |
| L4 | `worker/activities.py` (1,026 lines) and `worker/workflow.py` (924 lines) are large | Split by node family (LLM, data, files, tasks) when next touched, not now |
| L5 | Models are reached only through OpenAI-compatible chat completions (and Azure) | Native Claude adapter (M-02) |
| L6 | Groq-specific workarounds (`tool_use_failed` retry, daily-limit fallback models) sit in the generic LLM path | Move them into a Groq provider adapter |
| L7 | A pattern scan found no live keys in the tree; only placeholder connection strings | Run gitleaks before the first commit anyway |

## What this changes in Phase 0

1. **Before the first commit:** fix L1, L2, L3 and H3, run the gitleaks scan, and start a fresh git history.
2. **Phase 0 work:** fix H1, M1 and M2; set up CI with a cached Temporal test server and a web type-check; build the permission catalog and the `can()` check (I-01, I-02).
3. **Phase 1:** fix H2 and L5 together with the model gateway (one copilot, native Claude), and M4 together with the HA work.

## Status (14 Nov 2026, second commit)

| Finding | Status |
|---|---|
| H1 Hephaestus (formerly Copilot) endpoints without sign-in | **Fixed.** `/hephaestus/*` needs a signed-in user with the editor or owner role in a workspace, plus a per-user rate limit. The per-workspace token budget comes with the model gateway (Phase 1) |
| H2 Two assistants, the web one calling Groq directly | Open: Phase 1, with the model gateway |
| H3 Supabase direct-read path | **Fixed** in the first commit |
| M1 Block `base_url` could redirect a saved key | **Fixed.** The key's own `base_url` wins. A block may name only allow-listed model hosts (`LLM_ALLOWED_HOSTS`) |
| M2 `AUTH_REQUIRED` defaulted to false | **Fixed.** It now defaults to true, including in the local compose file |
| M7 Open sign-up, enumeration, no password recovery | **Fixed (API and web):** closed sign-up, email verification, NIST password rules, forgot, reset and change password, invitations for new people. MFA (I-09) and admin-assisted recovery (I-23) are Phase 1 |
| L1-L3 Dead entry point, empty folders, storage not ignored | **Fixed** in the first commit |
| Rename | Copilot is now **Hephaestus** in code: `/hephaestus` routes and `HEPHAESTUS_*` settings. `COPILOT_*` is still read as a deprecated fallback |
