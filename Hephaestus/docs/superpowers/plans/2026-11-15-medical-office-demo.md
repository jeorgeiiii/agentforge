# Medical Office demo pack — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** All 8 agents of the virtual medical office running on Hephaestus over synthetic patients (a FHIR-speaking synthetic EHR plus a practice-operations store), a Physician Command Center app, one-command setup/reset, and a captioned capability video.

**Architecture:** A deterministic generator writes the synthetic practice (FHIR bundle + operations CSVs). A small FastAPI FHIR simulator serves the bundle read-only; Hephaestus reads it through the existing FHIR block (with a development-only allowance for private hosts). `demo/medical_office/setup.py` drives the public API (like `tests/setup_clinic_demo.py`) to create the store, ontology, keys, 8 published workflows and the app. A stub OpenAI-compatible model makes tests and dry runs deterministic; rehearsals and the recording use Vaibhav's Claude key from `.devkit/secrets/claude.env`.

**Tech Stack:** Python 3.12, FastAPI, Hephaestus API/worker (Temporal), Playwright, ffmpeg.

**Spec:** `docs/superpowers/specs/2026-11-15-medical-office-demo-design.md`

## Global Constraints

- Synthetic data only; every name/identifier invented; screens and captions say "Synthetic data".
- No canned answers: every agent output shown comes from a real run; simulated inputs (call transcript, patient message, lab delivery) are captioned as simulated.
- No agent diagnoses, prescribes or closes a clinical decision; clinical steps end at the physician (approval, task, review). Lab rules are labelled "Demo rules — not clinically validated".
- Order: layer 1 = Asha Sharma's thread through Receptionist, Records Analyst, Lab & Results Coordinator, Chief of Staff (built, rehearsed); layer 2 = Scheduling, Documentation, Engagement, Care Plan.
- Cases textbook-simple: CKD 3 + potassium 5.9 on lisinopril; controlled hypertension; type 2 diabetes with overdue HbA1c; routine cardiology referral stalled. Agents produce short, structured outputs.
- Models: rehearsal model `DEMO_MODEL_REHEARSAL` (default a Claude Haiku-class model), recording model `DEMO_MODEL_FINAL` (Sonnet-class); schedule triggers off except during the take.
- Key: read from `.devkit/secrets/claude.env` (`ANTHROPIC_API_KEY=`), base URL `https://api.anthropic.com/v1/`; never printed, logged or committed. If the file is missing, rehearsal/recording tasks stop and ask Vaibhav.
- The existing clinic demo (`tests/setup_clinic_demo.py`, `tests/clinic_db.sql`) is untouched; new code lives under `demo/`.
- Never stage `apps/*/uv.lock`; keep CRLF in `builtin_nodes.py`, `workflow.py`, `sensitive.py`.

## Review Focus

1. A patient message that mixes admin and urgent symptoms ("refill, and chest tightness") → urgent task to the physician first, safe scripted reply, admin part routed second; never medical advice. (Task 6 `test_receptionist_escalates_mixed_message`)
2. Two synthetic patients with the same first name → the receptionist asks for date of birth before acting. (Task 6 `test_receptionist_asks_for_dob_when_ambiguous`)
3. The lab coordinator running twice over the same result → one task, not two (dedupe). (Task 6 `test_lab_coordinator_is_idempotent`)
4. A new lab delivered while schedule triggers are off → a manual run picks it up. (Task 6 `test_lab_delivered_then_manual_run`)
5. `reset.py` after a rehearsal → no tasks, runs, messages, briefings or approvals left from it; seed data intact. (Task 5 `test_reset_restores_seed_state`)

---

### Task 1: Development-only private FHIR hosts

**Files:** Modify `apps/worker/fhir_client.py` (or the URL check it uses), `apps/worker/main.py` (startup refusal), `apps/api/app/services/production.py`; Test `apps/worker/tests/test_fhir_private_hosts.py`, `apps/api/tests/test_production.py`.
**Interfaces:** Produces env `FHIR_ALLOW_PRIVATE_HOSTS` (default false). When true and `APP_ENV != production`, the FHIR block may reach private/loopback addresses on any port; the HTTP block and LLM calls are unaffected.
- [ ] Failing tests: `test_private_fhir_refused_by_default`, `test_private_fhir_allowed_in_development_only` (allowed with flag, refused with flag + `APP_ENV=production`), `test_http_block_still_refuses_private_hosts`; API `review_settings` lists a blocker for the flag in production; worker refuses to start with the flag in production.
- [ ] Implement; run worker + API suites; commit `feat(fhir): development-only access to a local FHIR server`.

### Task 2: Synthetic practice generator

**Files:** Create `demo/medical_office/data.py`, `demo/medical_office/story.md` (the narrative), Test `demo/tests/test_data.py`.
**Interfaces:** `generate(seed: int = 7, today: date | None = None) -> Practice` with `Practice.fhir_bundle: dict` (FHIR R4 Bundle, type collection) and `Practice.tables: dict[str, list[dict]]` for `patients, calendar_blocks, appointments, messages, referrals, care_items, lab_followups, briefings, encounter_drafts`; `write(practice, out_dir: Path) -> None` writes `fhir_bundle.json` and one CSV per table. Dates are relative to `today` so the story is always "this week".
- [ ] Failing tests pin the story: 12 patients; Asha Sharma (CKD 3, HTN, lisinopril) has potassium values 4.6 → 4.8 → 5.9 (newest within 24 h, unreviewed) and eGFR 52 → 48; a cardiology referral sent 21 days ago with no appointment; an inbound message "refill + chest tightness" unanswered; Ravi Kumar has an overdue HbA1c (ordered 30 days ago, no result); two patients share the first name "Maria"; physician calendar has ED shifts Tue/Thu 07:00–19:00; every Observation has code, value, unit, effectiveDateTime, referenceRange; ids stable across runs with the same seed.
- [ ] Implement; tests pass; commit `feat(demo): synthetic practice generator`.

### Task 3: FHIR simulator

**Files:** Create `demo/fhir_sim/app.py`, Test `demo/tests/test_fhir_sim.py`.
**Interfaces:** `create_app(bundle_path: Path, admin_token: str) -> FastAPI` serving `GET /metadata`, `GET /{type}` (search params used by the FHIR block: `patient`, `subject`, `code`, `date` with `ge/le`, `status`, `_count`, `_sort=-date`), `GET /{type}/{id}`, `GET /Patient/{id}/$everything`, all returning FHIR JSON with `Bundle.searchset` and `link.next` paging; `POST /_demo/deliver` (Bearer `admin_token`) adds an Observation (a "new lab arrives"). Read-only otherwise (405).
- [ ] Failing tests: search/read/everything shapes; paging; deliver needs the token; and an integration test using the worker's `FhirClient` against the app (via httpx ASGI transport) returns flattened rows with `test_name`, `value`, `unit`, `flag`.
- [ ] Implement; commit `feat(demo): synthetic FHIR R4 server`.

### Task 4: Stub model server

**Files:** Create `demo/llm_stub/app.py`, `demo/llm_stub/script.json`, Test `demo/tests/test_llm_stub.py`.
**Interfaces:** OpenAI-compatible `POST /v1/chat/completions`. Behaviour from `script.json`: rules matched on the system prompt's agent marker (`[agent:<name>]`) and the last user/tool message; a rule returns either text or one tool call with JSON arguments. Unmatched → a short neutral text. Used only by tests/dry runs (`LLM_ALLOWED_HOSTS` includes its host).
- [ ] Failing tests: text reply; tool-call reply in OpenAI shape; deterministic. Implement; commit `feat(demo): stub model for dry runs`.

### Task 5: Setup and reset

**Files:** Create `demo/medical_office/setup.py`, `demo/medical_office/reset.py`, `demo/medical_office/ontology.py` (definition), `demo/medical_office/client.py` (tiny API client), `demo/README.md`; Test `demo/tests/test_setup.py` (runs against the tour API stack).
**Interfaces:** `setup.py --api URL --email E --password P --model rehearsal|final|stub [--fhir-url URL]` → creates or updates (by name): DuckDB store "Practice operations" + tables from Task 2 CSVs; ontology (patient, appointment, calendar_block, message, referral, care_item, lab_followup, briefing, encounter_draft; links message_patient, referral_patient, care_item_patient, lab_followup_patient, appointment_patient; actions: acknowledge_lab, decide_lab_action, mark_patient_notified, book_appointment (approval), send_message (approval), finalise_note (approval)); saved keys "Synthetic EHR (FHIR)" and "Claude (demo)" or "Stub model"; roles (physician = owner account, front desk = viewer account). Prints only ids and names. `reset.py` restores seed rows and deletes runs/tasks/approvals created after setup (by a `demo_epoch` marker stored on the store).
- [ ] Failing tests: `test_setup_twice_creates_nothing_twice`, `test_setup_never_prints_the_key` (capture stdout), `test_reset_restores_seed_state`.
- [ ] Implement; commit `feat(demo): one-command setup and reset`.

### Task 6: Layer 1 agents — Receptionist, Records Analyst, Lab & Results Coordinator, Chief of Staff

**Files:** Create `demo/medical_office/agents.py` (workflow definitions as data + prompts), `demo/medical_office/prompts/*.md`; Modify `setup.py` to create and publish them; Test `demo/tests/test_agents_layer1.py` (stub model, tour API stack with worker).
**Interfaces:** Workflow names: "Receptionist", "Medical Records Analyst", "Lab & Results Coordinator", "Chief of Staff". Every system prompt starts with `[agent:<slug>]` (for the stub) and includes `CLINICAL_SAFETY` from `agentforge_core.role_templates`. Records Analyst uses FHIR (`patient_everything`, Observation search) + Summarise with sources; Lab Coordinator: schedule trigger (disabled by default) + manual trigger → FHIR search new Observations since last run → Check against rules (demo rules: K > 5.5 high, > 6.0 critical; eGFR drop > 10% in 90 days) → Create task (dedupe `lab:{observation_id}`, assignee "Physician", priority from rule) → Update records `lab_followups`; Receptionist: chat trigger → Classify & route → objects find (name + DOB) → Create task / Update records `messages`; Chief of Staff: chat + schedule trigger 06:30 → sub-agents (Records Analyst, Lab Coordinator) + objects + tasks → Update records `briefings`.
- [ ] Failing tests: Review Focus 1–4 plus `test_records_analyst_cites_fhir_ids`, `test_chief_of_staff_lists_authorisations_first`.
- [ ] Implement; tests pass with the stub; commit `feat(demo): layer 1 agents`.

### Task 7: Physician Command Center app

**Files:** Create `demo/medical_office/app_definition.py`; Modify `setup.py`; tour `$HOME/tour/medoffice.cjs`.
**Interfaces:** App "Physician Command Center" (slug `command-center`, theme primary `#0F766E`): pages Today (briefing text, metrics: urgent tasks / new results / unanswered messages, chart "Referrals per week" from objects, task list, Chief of Staff chat), Patients (object table → record page with links + "Prepare me for this patient" agent form), Labs (lab_followups table with the three closed-loop actions), Messages (Receptionist chat as "Patient line — simulated"), Schedule (layer 2).
- [ ] `tsc`/build unaffected; tour with the stub model: pages load, actions run, 390 px no sideways scroll, no console errors. Commit `feat(demo): physician command center app`.

### Task 8: Rehearsal of layer 1 with Claude (needs the key)

- [ ] If `.devkit/secrets/claude.env` is missing: stop and ask Vaibhav to add it.
- [ ] `setup.py --model rehearsal`; run the layer-1 story 3 times; record outputs in `demo/rehearsal/layer1.md` (what was good, what failed); tighten prompts/tools until three runs in a row meet: correct escalation, cited summary with K 5.9 and eGFR trend, one lab task with closed-loop state, briefing lists authorisations first. Commit prompt changes `chore(demo): tune layer 1 prompts`.

### Task 9: Layer 2 agents — Scheduling, Documentation, Engagement, Care Plan

**Files:** extend `agents.py`, prompts, app Schedule page; Test `demo/tests/test_agents_layer2.py`.
**Interfaces:** "Scheduling Coordinator" (Schedule & book over calendar_blocks/appointments; `book_appointment` with approval; never during ED shifts), "Clinical Documentation Assistant" (manual trigger with transcript file `demo/medical_office/transcripts/asha_call.txt` → Read document → agent drafts SOAP + extracted orders/follow-ups → approval → `encounter_drafts` + Create task per follow-up), "Patient Engagement Coordinator" (daily trigger off by default → objects overdue care_items/unanswered messages → Consent & opt-out → Draft messages → approval → `messages` logged as sent), "Care Plan & Navigation" (chat → objects connections patient→referral→tasks + FHIR ServiceRequest → Create task for stalled referrals). Chief of Staff gains Scheduling and Care Plan as sub-agents.
- [ ] Failing tests: `test_scheduler_skips_ed_shifts`, `test_documentation_needs_approval_before_final`, `test_engagement_respects_opt_out`, `test_care_plan_flags_stalled_referral`. Implement; rehearse once with Claude; commit `feat(demo): layer 2 agents`.

### Task 10: The video and the live-demo script

**Files:** Create `demo/video/record.cjs`, `demo/video/chapters.json` (caption text + timing), `demo/video/build.sh` (ffmpeg), `demo/LIVE_DEMO.md`.
- [ ] Read the video-making skill first. Chapters: title card; Command Center morning (Chief of Staff briefing); Patient line (Receptionist escalation); new lab arrives (simulated) → Lab Coordinator task; "Prepare me" (Records Analyst with sources); closed loop (acknowledge → decide → notify with approval); call transcript → Documentation draft → approve; Scheduling (ED shifts respected); Care Plan (stalled cardiology referral); Engagement (overdue HbA1c reminder, approval); audit log + "what the physician decided"; closing card (synthetic data, EHR via FHIR next, physician in control).
- [ ] Rehearsal take on `rehearsal` model; final take on `final` model; output `demo/video/out/medical-office-demo.mp4` (1080p, 5–7 min) — not committed; sent to Vaibhav.

### Task 11: Docs and final review

- [ ] Update `docs/USECASE_MEDICAL.md` (demo exists, how to run) and the project doc `claude/next-steps.md`.
- [ ] Final whole-branch review (fresh reviewer, read-only), fixes with RED→GREEN tests, minors ledgered, ledger moved to `.devkit/sdd/`.
