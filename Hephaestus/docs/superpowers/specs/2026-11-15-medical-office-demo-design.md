# Medical Office demo pack: 8 agents on synthetic data, and a capability video (design)

_Status: ready for approval · 15 Nov 2026 · owner: Vaibhav · source brief: "AI-Powered Virtual Medical Office — Project
Overview and Technical Development Brief" (IES / physician-led concierge practice, pilot March 2027)_

## Why

Vaibhav wants a **polished demo that shows the capability of all 8 agents** in the brief, and a video of it. The
audience is the physician/IES side and Aavya leadership: they should see that Hephaestus can run a coordinated
virtual medical office, with the physician in control, before EHR access exists. It is also Stage 2 of the brief
("Prototype ... with test patient records") in all but the real EHR connection.

**Success:** a 5–7 minute video, recorded from Hephaestus running real agents (real AI calls, real tasks, approvals
and audit) on synthetic patients, that walks through one physician's day and shows each of the 8 agents doing its
job; and the same demo can be run live by Vaibhav from a script on his Mac.

## Goals

1. **Synthetic practice**: ~12 synthetic patients with realistic longitudinal records (conditions, medications,
   allergies, encounters with notes, lab history with dates, orders, referrals), a physician calendar with ED shifts,
   patient messages, care-plan items. Fixed seed, so every run tells the same story.
2. **A synthetic EHR that speaks FHIR R4**: a small read-only FHIR server (Patient, Condition, MedicationRequest,
   AllergyIntolerance, Encounter, DocumentReference, Observation, DiagnosticReport, ServiceRequest, Appointment),
   reached through Hephaestus's existing **Health records (FHIR)** block — the same path an eClinicalWorks FHIR
   connection would take. It stays the authoritative clinical record (brief §6).
3. **Practice operations store** (a Hephaestus store) for what the virtual office owns: messages, appointments and
   calendar blocks, referrals tracking, care-plan items, lab follow-ups (closed-loop state), briefings, encounter
   drafts; plus an ontology over it (patient, appointment, message, referral, care_item, lab_followup, briefing) with
   actions that need approval where the brief requires human authority.
4. **The 8 agents** as Hephaestus workflows (below), each with defined tools, permissions and human approval points.
5. **Physician Command Center** app: Today (briefing, metrics, charts, work queue, "What needs my attention today?"
   chat), Patients (table, record page, "Prepare me for this patient"), Labs (closed loop), Messages (patient line
   simulator), Schedule.
6. **One setup command** that builds all of the above in a workspace, idempotently, and a **reset** for re-recording.
7. **The video**: scripted tour, recorded, captioned, with title cards; plus a written demo script for live use.

## Non-goals

- A real eClinicalWorks connection, real phone/SMS/portal channels, real ambient transcription (simulated inputs,
  labelled as such on screen).
- Clinical validation. Lab rules are demo rules, labelled "not clinically validated".
- New platform features beyond what the demo strictly needs (listed under "Platform changes").

## Anti-goals

- **Faked capability.** No canned answers: every agent output in the video comes from a real run. Where an input is
  simulated (a call, a transcript, a new lab arriving), the caption says so.
- **Any real patient data.** Synthetic only; names and identifiers obviously invented.
- **AI acting as the doctor.** No agent diagnoses, prescribes, or closes a clinical decision; every clinical step
  ends at the physician (approval, task, or review), as brief §8 requires.
- **A demo that only works on Claude's machine.** It must run on Vaibhav's Mac from the repo.

## Constraints

- Agents call an OpenAI-compatible model through a saved key; the demo uses Vaibhav's Claude API key
  (`https://api.anthropic.com/v1/`). Tests and rehearsals without a key use a local stub model server.
- The FHIR block refuses private addresses and non-80/443 ports (SSRF guard). The local FHIR simulator needs a
  development-only allowance, refused in production.
- Existing blocks to build on: Chat trigger, Schedule trigger, Webhook/Manual trigger, AI Agent (tools incl.
  sub-agents), Health records (FHIR), Summarise with sources, Classify & route, Draft messages, Check against rules,
  Schedule & book, Create task, Human Approval, Update records, Business objects (find/get/related/search/
  connections/count), Knowledge, Read document. Apps: object table/detail/form, agent form/chat, charts, task list.

## Approaches considered

- **Real agents on synthetic data, recorded (chosen, Vaibhav agreed):** honest; the demo can be repeated live.
  Costs: AI output varies → prompts and tools are tightened, rehearsed before recording.
- Canned answers in a mock UI: looks best, but misrepresents capability. Rejected.
- Slides/animation only: proves nothing. Rejected.

**Where clinical data comes from**
- **Synthetic FHIR server + operations store (chosen, Claude's call):** mirrors the brief's architecture (EHR stays
  authoritative, the AI office keeps workflow state) and exercises the FHIR path eCW would use.
- Everything in one Hephaestus store: simpler, but hides the integration story the audience cares about. Rejected.
- Public HAPI test server with Synthea data: shared, slow, others can change it. Rejected.

## The 8 agents (what each does in the demo)

| # | Agent | Trigger | Tools / blocks | Human control |
|---|---|---|---|---|
| 1 | Receptionist | Chat (Patient line) | Objects (find patient: whole-value match on name + date of birth), Classify & route (admin / scheduling / clinical / urgent), Create task, Update records (log message) | Urgent symptoms → urgent task to physician + scripted "call 911 / we're alerting your doctor" reply; never gives medical advice; unanswered messages tracked |
| 2 | Scheduling Coordinator | Chat + called by others | Schedule & book over calendar + ED shifts, Objects | Booking is an action with approval |
| 3 | Medical Records Analyst | Agent form ("Prepare me…") and as a sub-agent | FHIR (patient everything, observations), Summarise with sources, Knowledge (encounter notes) | Output separates documented facts from inferences, cites FHIR records, lists gaps/contradictions |
| 4 | Lab & Results Coordinator | Schedule trigger (every 15 min) + "new result" | FHIR search Observation/DiagnosticReport/ServiceRequest, Check against rules (demo critical/abnormal rules), compare with prior values, Create task (deduped), Update records (lab_followup state) | Task stays open until acknowledged + action decided + patient notified (three approvals/actions); overdue expected results flagged |
| 5 | Clinical Documentation Assistant | Manual / file (synthetic call transcript) | Read document, AI Agent → draft note (SOAP), extract meds/orders/referrals/follow-ups, Create task per follow-up | Physician approval before the note is "final" (saved to encounter_drafts; EHR write simulated) |
| 6 | Patient Engagement Coordinator | Schedule trigger (daily) | Objects (overdue care items, unanswered messages, preferences), Draft messages, Consent & opt-out | Every outgoing message approved; "sent" = logged (no real channel) |
| 7 | Care Plan & Navigation | Chat + daily | Objects connections (patient → referrals → specialist → tasks), FHIR ServiceRequest, Create task for stalled referrals | Updates physician; no clinical decisions |
| 8 | Chief of Staff / Orchestrator | Schedule trigger (06:30 daily briefing) + Command Center chat | Sub-agents 2, 3, 4, 7; Objects (tasks, messages, labs); Update records (briefing) | Unified work queue = the Inbox; "items requiring your authorisation" listed first |

Demo story (one patient thread through the day, plus the others as background): Mrs. Asha Sharma (CKD 3,
hypertension, on lisinopril) — a new potassium 5.9 arrives; her cardiology referral is stalled; she messages about a
refill and chest tightness; the physician's call with her produces a transcript → note → follow-ups.

## Platform changes the demo needs (small, each with tests)

1. **Development-only private FHIR hosts**: a setting (e.g. `FHIR_ALLOW_PRIVATE_HOSTS=true`) that lets the FHIR block
   reach a local simulator on any port; refused by the production check.
2. **Synthetic FHIR simulator** (`demo/fhir_sim/`): FastAPI app serving the seeded bundle read-only (search with the
   common parameters used by the FHIR block, read, `$everything`, `metadata`), and a demo-only endpoint to "deliver"
   a new lab result (simulating the lab interface).
3. **Stub model server** for tests/rehearsal (`demo/llm_stub/`), OpenAI-compatible, deterministic.
4. **Anything a workflow can't express today** is found while building and listed in the plan; no speculative
   features.

## Setup, reset and recording

- `demo/medical_office/setup.py --workspace <id>` (idempotent): creates the store and tables, seeds data, registers
  the FHIR key and the AI key reference, publishes the ontology, creates the 8 workflows (published), the Command
  Center app (published), roles (physician = owner, front desk = viewer).
- `demo/medical_office/reset.py`: clears runs/tasks/messages produced by a rehearsal, restores seed state.
- Video: a Playwright script drives the real UI chapter by chapter; captions and title cards added with ffmpeg;
  1080p MP4, 5–7 min. A written live-demo script accompanies it.

## Decisions (Vaibhav, 15 Nov, after the builder check)

1. **Order: one patient's story end to end first.** Build Asha Sharma's thread through Receptionist, Records Analyst,
   Lab & Results Coordinator and Chief of Staff first (working, rehearsed); then add Scheduling, Documentation,
   Engagement and Care Plan in layers. No fixed date.
2. **No clinician review before recording**, so the cases stay textbook-simple (CKD 3 with high potassium on an ACE
   inhibitor, controlled hypertension, type 2 diabetes with an overdue HbA1c, a routine cardiology referral) and
   agents are asked for short, structured outputs rather than long clinical prose.
3. **Model use**: rehearse on a cheaper Claude model with schedule triggers switched off between rehearsals; record the
   final takes on a stronger model. The model is a setting of the setup script.
4. **Claude records the video**: Vaibhav puts the key in a git-ignored file (`.devkit/secrets/claude.env`,
   `ANTHROPIC_API_KEY=...`); the setup script loads it into the demo instance's saved keys; it is never printed,
   logged or committed.

Claude's calls after the builder check: the existing clinic demo (`tests/setup_clinic_demo.py`, `clinic_db.sql`) is
left as it is; the new demo lives under `demo/`. `docs/USECASE_MEDICAL.md` (4-agent pilot scope) stays the pilot plan;
this demo shows all 8 because the audience asked to see the full office.

## Left to the builder

- Exact synthetic records and narrative details; rule thresholds (labelled demo rules); prompt wording.
- App page layouts within the Material 3 style; caption wording and pacing.
