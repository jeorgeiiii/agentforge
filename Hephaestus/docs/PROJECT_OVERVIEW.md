# Hephaestus (AgentForge) - project overview

_Status as of 23 Nov 2026. Written from the code in this repository, the docs next to this file and hands-on
testing in the browser. Where the older docs (`MODULES.md`) and the code disagree, this file follows the code._

## 1. What it is

Hephaestus (product name **AgentForge**, by Aavya) is a platform for building **AI agents and automated workflows
without writing code**, then running them safely inside a company.

A person describes a job in plain English ("every Monday at 9 AM, summarise last week's sales and post it to
Slack"), or builds it on a visual canvas from blocks. The workflow can read company data, use AI models, call
other apps (Slack, GitHub, Notion, Google Sheets ...), stop for a human to approve, and then act. Every run is
recorded with its cost, its steps and who approved what.

It is sold as **three products** from one codebase (`EDITIONS.md`):

| Product | For whom | What they get |
|---|---|---|
| **Agentic AI platform** | People who build agents | Canvas editor, AI assistant, blocks, integrations, company data |
| **Agentic OS** | People who run and govern agents | Runs, approvals, usage and cost, quotas, registry, fleet, kill switch, audit |
| **App builder** | People who build simple business apps | Pages, blocks and published apps on top of agents (v1, early) |

A deployment can include any combination (`AGENTFORGE_EDITION`); products not bought do not exist for that customer
(no menu, no page, API answers 404).

## 2. What it can be used for

Typical jobs it is built for:

- **Answer questions from company data**: "Which invoices are overdue more than 30 days?" - read from the
  company's own database with masking of personal fields, never with AI-written SQL.
- **Scheduled reports and alerts**: daily briefings, weekly sales summaries, "tell me when a payment over 10 lakh
  arrives", posted to Slack, Discord or email.
- **Follow-up work with a human in the loop**: find abnormal lab results / overdue invoices / unhappy customers,
  create a task per item, draft the message, and send only after a person approves.
- **Sorting and routing**: classify incoming emails, tickets or leads and send each to the right team.
- **Document work**: read PDFs, Word files, scans and photos and pull out the needed fields; summarise with a
  source for every statement.
- **Research**: search the web (Tavily, Serper, Exa), read pages (Firecrawl), Wikipedia - and write a summary.
- **Keep other tools up to date**: add rows to Google Sheets, pages to Notion, records to Airtable, contacts and
  deals to HubSpot, issues to GitHub / GitLab / Linear, tasks to Asana / ClickUp / Monday.
- **Chatbots and webhooks**: turn a workflow into a chat assistant, or let another app start it by calling its
  web address.
- **Changing company records safely**: proposed changes are shown as before -> after and applied only after
  approval, through a separate write login that is off by default.
- **Using Hephaestus tools from Claude**: Claude Desktop, claude.ai, Claude Code or Cursor can connect to a
  workspace as an MCP server (OAuth sign-in) and use its tools.

## 3. Industries

The engine is **general-purpose**: nothing in the blocks is tied to one industry. How far each industry is
covered today:

| Level | Industries | Evidence in the repo |
|---|---|---|
| **Built and tested with demo data** (3) | Healthcare (virtual medical office) · Finance & accounting (logistics company) · Pharma distribution (Tally-style books) | `demo/medical_office` (8 agents over a synthetic EHR), `tests/clinic_*`, `tests/brightline_finance_db.sql` (12 finance roles), `tests/nimbus_*` - each with an answer key |
| **Ready with the existing blocks** (7) | IT & DevOps · Sales & CRM · Marketing · Customer support · E-commerce (read-only payments) · Logistics operations · Research & content | Integrations for GitHub, GitLab, Vercel, Sentry, Cloudflare, HubSpot, Webflow, Typeform, Stripe (read-only), Slack, Gmail ...; Classify & route, Draft messages, Schedule & book |
| **Planned domain packs** (3) | ITSM · HR (HRMS) · CRM apps | Named in `MODULES.md` as packs on top of the modules; not built yet |

So: **3 industries proven with test data, about 10 usable today, 13 counting the planned packs.** Regulated
industries are a design focus: masking, consent / opt-out, a sensitive-data guard (personal, health or financial
data only goes to AI providers with a HIPAA BAA / GDPR DPA / India DPDP agreement), and a HIPAA-style access report.

## 4. Features

### Build
- **Visual canvas** (React Flow): drag blocks, connect them, test one step or the whole workflow, version on
  every save, publish when ready.
- **AI assistant (Hephaestus)**: builds or changes the workflow from plain English. It repairs its own common
  mistakes before you see them (two starting blocks, wrong output names, missing keys) and never writes SQL.
- **63 block types:**
  - *Starts (6):* Start, Manual, Schedule, Chat, Webhook trigger
  - *AI (7):* AI Agent (with tools), LLM chat, Classify & route, Draft messages, Read document, Summarise with sources, Route to agent
  - *Data (14):* Company database, Business objects, Knowledge, Update records, Check against rules, Clean & organise, Match & reconcile, Consent & opt-out, Create task, Schedule & book, Health records (FHIR), MCP tools, Set fields, Template
  - *Flow (5):* Human approval, IF, Switch, Merge, Wait
  - *Integrations (28):* see the list below
- **Plain-language settings**: integration fields accept what people type ("five results", "#42",
  "bug, urgent", "Name: Ada, Score: 9", a pasted GitHub / Notion / GitLab / Vercel link) and turn it into what
  the service needs. JSON still works for experts.
- **Skills**: shared SKILL.md instructions that agents can use. **Role templates** for treasury and clinical work.

### Integrations (27 services + HTTP request)
| Area | Services |
|---|---|
| Communication | Slack, Discord |
| Email | Gmail, Resend |
| Documents & productivity | Google Drive, Google Sheets, Notion, Airtable, Asana, ClickUp, Linear, Monday, Typeform |
| Developer | GitHub, GitLab, Vercel, Sentry, Cloudflare (read-only) |
| Sales & marketing | HubSpot, Webflow, Brandfetch |
| Payments | Stripe (read-only: it can't charge or refund) |
| Search | Tavily, Serper (Google), Exa, Firecrawl, Wikipedia (no key) |

Keys are saved once, encrypted, in a vault. Google services use "Sign in with Google" (OAuth). Any other REST API
can be called with the HTTP Request block.

### Company data
- Connect PostgreSQL / MySQL / SQL Server-style databases **read-only**, including ones behind a company firewall
  (SSH bastion tunnel).
- **Schema discovery** by code (no AI), a **data dictionary**, and an **Ontology** (business objects such as
  "invoice" or "referral") so agents ask for objects by name instead of writing queries.
- **Masking** of personal fields, **governed writes** with approval and before -> after preview.
- **Knowledge bases**: curated pages with a review flow plus documents searched with citations. Embeddings are
  computed inside the deployment (small local model), so documents don't leave it.
- **Auto test questions** generated from the ontology and graded by code.

### Run
- **Durable runs** on Temporal: retries, waits, approvals that pause a run for days, sub-agents.
- **Triggers**: schedules, webhooks, chat, manual. Only the published version runs from triggers.
- **Tasks & inbox** for people, **approvals** page, a **"Try" page** where anyone can fill in the inputs and
  see the result.
- **Conversation memory** for chat agents.

### Govern (Agentic OS)
- **Usage and cost** per run, agent and model; **quotas** per workspace (runs per day, tokens per minute ...).
- **Agent registry** with agent cards, **fleet view** and a **kill switch** that pauses one agent or a whole
  workspace.
- **Audit log** (hash-chained), audit export, **HIPAA access report** ("who saw which patient through which
  agent and which model").
- **Data retention** and account deletion (GDPR), **secret rotation reminders**, **production safety checks**
  that refuse unsafe settings at startup.

### Security & access
- Workspaces, members, invitations, roles and a permission catalog (`module.feature.action`).
- **Two-step sign-in** (authenticator app + recovery codes), password reset, email verification.
- **SSO groundwork**: company email domains verified by DNS.
- Prompt-injection care: text from emails, records and web pages is treated as data, never as instructions.

## 5. Scope today - what it is limited to

**AI models**
- Models are reached through an OpenAI-compatible gateway (Groq by default, Claude, OpenAI, local vLLM / Ollama).
  No per-agent budget yet.
- The assistant drafts **at most 8 blocks** per request; bigger jobs are built in steps. Now and then it returns a
  draft that can't be read ("please send your message again"). The cause is logged and can be retried.
- The assistant **never writes database queries**. A request like "query the sales database" becomes a Business
  objects block, or the person writes the query themselves.

**Outputs**
- There is **no block that creates a PDF, Word or Google Doc file**. Reports come out as formatted text
  (Markdown) or rows in Google Sheets.

**Integrations**
- Only the **actions listed** for each service exist (e.g. Slack: send message and list channels; GitHub: create
  issue, comment, list issues, get repository). Anything else needs the HTTP Request block.
- **Read-only**: Stripe, Cloudflare, FHIR (health records). **gitlab.com only** (not self-hosted).
- Webflow needs a Site API token and a Collection ID; there is no "pick your collection" list yet.
- "Sign in with ..." (Google, GitHub, Slack, Microsoft, LinkedIn) only appears once its OAuth app is set up in
  `.env`. **Google sign-in is not configured** in this deployment yet, so Gmail / Drive / Sheets can't connect.
- **Tested live with real keys (23 Nov):** Serper, Tavily, Wikipedia and Vercel (key works; account has no
  projects). All 27 integrations pass offline tests with plain-language input; the rest have not been tried
  against their real service yet.

**Platform modules** (from `MODULES.md`, updated against the code)
| Module | State |
|---|---|
| Agent studio, runtime, data gateway, observability & audit, tasks | Working |
| Identity & access | Working; SSO only at the domain-verification step; editions and super admin done |
| Model gateway | Partial: OpenAI-compatible providers only, no per-agent budget |
| Knowledge | Working (pages with review + document search with citations) |
| Connectors | Working (27 services, vault, OAuth, MCP client and MCP server); FHIR read-only |
| Agent registry & router | Registry, cards, fleet and kill switch exist; a front agent that routes to specialists is still being built |
| Guardrails & evals | Partial: sensitive-data guard, privacy guard, auto test questions; no full scope / attack test sets yet |
| App builder | v1: apps, versions, sharing; no entities or lifecycle state machines yet |
| Deployment & editions | Single-server Docker Compose; no Helm / high availability / air-gapped profile; no signed licence file |

**Medical use case**
- The 8-agent medical office runs on **synthetic** patients only. The cases have **not been reviewed by a
  clinician**. Real use needs eClinicalWorks FHIR access, a BAA with every AI provider that sees patient data (or a
  local model) and a hosting decision (see `USECASE_MEDICAL.md`).

**Running it**
- `dev.sh` is written for macOS. On Windows the API, worker and web are started separately (Docker Desktop must be
  running). The project folder is inside OneDrive, which sometimes breaks the web build cache (`apps/web/.next`);
  deleting that folder fixes it.
- Local development uses SQLite; production uses PostgreSQL.

## 6. How it is built

| Part | Technology | Job |
|---|---|---|
| `apps/web` | Next.js 15, React 19, React Flow | Editor, assistant chat, all pages |
| `apps/api` | FastAPI, SQLAlchemy, Alembic | Accounts, workflows, data, vault, triggers, governance |
| `apps/worker` | Temporal worker (Python) | Runs workflows step by step; calls models and services |
| `apps/core` | Pure Python, no I/O | Block registry, compiler, expressions, connectors, masking, consent, FHIR, plain-language input |
| `infra` | Docker Compose | PostgreSQL, Redis, Temporal (+ optional HelixDB graph store) |

Tests: about 280 core, 637 API and 125 worker tests pass, plus answer-key test databases for clinic, finance and
pharma.

## 7. What comes next

1. Connect Slack and test the "Monday 9 AM sales summary to Slack" workflow end to end.
2. Google sign-in setup, then live tests of Gmail, Drive and Sheets.
3. Front agent that routes questions to specialist agents (registry, then MCP / A2A in full).
4. Guardrails & evals in full: scope checks, attack test sets run on every change.
5. Medical pilot items (citations in summaries, physician command center, audit export).
6. Deployment hardening for on-prem customers; then the App builder's first proof app (ITSM).
