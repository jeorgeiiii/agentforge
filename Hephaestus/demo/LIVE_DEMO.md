# Live demo script - Medical Office on Hephaestus (about 12 minutes)

Synthetic data only: say it at the start and leave the banner visible. Cases are textbook-simple and not clinically
reviewed. Run `python -m demo.medical_office.reset ...` before every audience (see demo/README.md).

| # | Where | You do | You say |
|---|---|---|---|
| 1 | Today | Open `/a/command-center/today` | "This is Dr. Rao's morning. Eight agents work for her; she decides." |
| 2 | Today | **Prepare briefing** | "The Chief of Staff reads the practice and asks the Records Analyst about the EHR. Decisions only she can make come first, each with its record id." |
| 3 | Messages | Type as Asha: refill + chest tightness on stairs | "The Receptionist triages first. Anything possibly urgent becomes an URGENT task for the physician before anything else, and the patient gets a safe, plain reply - no medical advice." |
| 4 | Today | Show the urgent task at the top | "Routine parts are routed too, but urgent goes first." |
| 5 | Labs | **Check now** | "Demo rules - not AI - decide which results need follow-up. The AI only does the paperwork. Run it again: nothing is duplicated." |
| 6 | Patients → P001 | **Prepare summary** (Patient id P001) | "Every statement cites the EHR record it came from; trends are marked as inferences; numbers are checked against the sources without AI." |
| 7 | Labs | Close the loop: acknowledge, then decide | "The loop closes only when she records a decision and the patient is told." |
| 8 | Patients | **Draft note** (P001) → Inbox → Approve | "The call becomes a draft SOAP note. Nothing is final until she approves; then its follow-ups become tasks." |
| 9 | Schedule | **Find a slot** (P001, potassium recheck, 15) → Approve | "Exact calendar maths - no AI. Tuesdays and Thursdays are ED shifts, so it never books there. Booked only after approval." |
| 10 | Patients | Care Plan chat: "Which referrals are stuck?" | "The cardiology referral has waited 21 days - the front desk gets a task to chase it." |
| 11 | Messages | **Draft reminders** → Approve | "Overdue care gets reminder drafts - never to patients who opted out. Hephaestus never sends; the front desk does." |
| 12 | Today | Chief of Staff: "What still needs me today?" | "One place to ask. The agents did the reading; every decision stayed with the physician." |
| 13 | Tasks / audit | Open Tasks and a run's trace | "Every action is a task, a run with its full trace, or an audit entry." |

If a step is slow, keep talking about what it is doing; if a model call fails, rerun the step - runs are safe to
repeat (dedupe keys, approvals). Questions to expect: real EHRs (FHIR R4, read-only, under a BAA), which model
(any OpenAI-compatible provider with a data agreement), what the agents may never do (diagnose, prescribe, send).
