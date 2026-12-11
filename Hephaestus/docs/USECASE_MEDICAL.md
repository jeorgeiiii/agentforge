# First use case: AI virtual medical office

Source: AI-Powered Virtual Medical Office project brief (physician-led concierge practice, eClinicalWorks EHR via
IES, pilot by March 2027 with 5-10 patients).

## Pilot scope (phase 1)

The brief names eight agents. The pilot builds three, plus the front agent that routes between them.

| Agent | Job | Writes anything? | Human step |
|---|---|---|---|
| Chief of staff (front agent) | Takes the physician's question and sends it to the right agent | No | - |
| Medical records analyst (top priority in the brief) | Reads the patient's FHIR record and uploaded documents, writes a summary with a source for every fact | No | Physician reads |
| Lab results coordinator | Finds new abnormal or critical results, creates a task per result, drafts the patient message | Task + draft only | Physician approves before anything is sent |
| Daily briefing | Today's schedule, urgent results, open tasks | No | - |

Receptionist, scheduling, documentation, patient engagement and care-plan agents come after the pilot.

## What already exists in this code

- FHIR R4 read with SMART backend auth (`core/fhir.py`, `worker/fhir_client.py`)
- Consent checks and field masking (`core/consent.py`, `core/masking.py`)
- Clinic demo database with answer key (`tests/generate_clinic.py`, `tests/clinic_db.sql`, `tests/clinic_answer_key.json`)
- Four clinic workflows created by `tests/setup_clinic_demo.py`: ask the clinic, lab follow-up, daily briefing, lab coordinator
- Clinical role templates (`core/role_templates.py`: `CLINICAL_SAFETY`, `LAB_TRACKING`, `DAILY_BRIEFING`)
- Approvals, tasks, audit log, token and cost per agent

## What to build for the pilot

1. Front agent that routes to the three specialists (first version of module 8).
2. Medical scope guard: refuse non-clinical or out-of-patient questions; treat record text as untrusted (module 9).
3. Eval set from `clinic_answer_key.json` plus out-of-scope and attack questions; run it on every change.
4. Source citations in the records summary (FHIR resource id or document page).
5. Physician command center view: today's briefing, task inbox, approvals in one page.
6. Audit export for HIPAA review: who saw which patient, which agent, which model.
7. Fix `setup_clinic_demo.py` so it reads the key from an environment variable, not from `.env` text, and does not need `test-accounts.local.md`.

## Blockers outside the code

- eClinicalWorks FHIR access: developer/sandbox access through the healow developer portal and the practice's approval. Writes (for example scheduling) need eCW partner access; the pilot stays read-only until then.
- A Business Associate Agreement with every model provider that sees patient data, or a local model.
- Hosting decision: practice-controlled cloud or on-prem.

## Done means

- All answer-key questions in the clinic demo pass, every summary fact carries a source, and out-of-scope questions are refused.
- No patient message leaves the system without a physician approval recorded in the audit log.
- Token cost per agent is visible per day.
