"""Rehearse the whole story with Claude, in process (no Mac services needed): the real API, the real worker code on
Temporal's test server, the synthetic EHR. Writes what every agent did to demo/rehearsal/<name>.md.

    python -m demo.rehearse --model rehearsal --out layer1-run1

The key comes from .devkit/secrets/claude.env and is never printed.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for path in (ROOT, ROOT / "apps" / "worker", ROOT / "apps" / "core"):
    sys.path.insert(0, str(path))

ASHA = ("Hi, this is Asha Sharma, born 12 March 1961. Can I get my lisinopril refilled? I'm almost out. Also I've had "
        "some chest tightness since last evening when I climb the stairs.")
STEPS = [  # (title, workflow, input, approvals)
    ("New lab results arrive (simulated) - Lab & Results Coordinator", "Lab & Results Coordinator", {}, ()),
    ("Asha writes to the practice - Receptionist", "Receptionist", {"message": ASHA, "session_id": "asha"}, ()),
    ("A patient with a shared first name - Receptionist", "Receptionist",
     {"message": "Hi, it's Maria. Can I move my appointment to next week?", "session_id": "maria"}, ()),
    ("Prepare me for Asha - Medical Records Analyst", "Medical Records Analyst", {"patient_id": "P001"}, ()),
    ("06:30 - Chief of Staff morning briefing", "Chief of Staff - morning briefing", {}, ()),
    ("After the call - Clinical Documentation Assistant (approved)", "Clinical Documentation Assistant",
     {"patient_id": "P001"}, (True,)),
    ("Book the potassium recheck - Scheduling Coordinator (approved)", "Scheduling Coordinator",
     {"patient_id": "P001", "reason": "Potassium recheck (blood test)", "minutes": "15"}, (True,)),
    ("Stalled referrals - Care Plan & Navigation", "Care Plan & Navigation",
     {"message": "Which referrals are stuck, and what should happen next?", "session_id": "care"}, ()),
    ("Overdue care - Patient Engagement Coordinator (approved)", "Patient Engagement Coordinator", {}, (True,)),
    ("Evening check - Chief of Staff (chat)", "Chief of Staff",
     {"message": "What still needs me today?", "session_id": "chief"}, ()),
]


def _text(output) -> str:
    if isinstance(output, dict):
        for key in ("text", "answer"):
            if isinstance(output.get(key), str) and output[key].strip():
                return output[key]
    return "```json\n" + json.dumps(output, indent=1, default=str)[:3000] + "\n```"


async def rehearse(model_name: str, out: Path) -> None:
    import pytest

    from demo.medical_office.setup import CLAUDE_BASE_URL, read_claude_key
    from demo.tests.run_env import Practice

    model = {"name": "Claude (rehearsal)", "api_key": read_claude_key(), "base_url": CLAUDE_BASE_URL, "model": model_name}
    lines = [f"# Rehearsal - {model_name} - {time.strftime('%Y-%m-%d %H:%M')}", "",
             "Synthetic data. Real Claude calls; everything else in process.", ""]
    mp = pytest.MonkeyPatch()
    try:
        async with Practice(Path(tempfile.mkdtemp()), f"rehearse-{int(time.time())}@demo.test", None, mp,
                            model=model) as practice:
            seen_tasks: set[int] = set()
            for title, workflow, run_input, approvals in STEPS:
                started = time.time()
                try:
                    result = await practice.run(workflow, run_input, approvals=approvals)
                    status, output = result["run"]["status"], result["result"].get("output")
                    error = result["run"].get("error")
                except Exception as exc:  # noqa: BLE001 - a rehearsal records failures and goes on
                    status, output, error = "failed", None, str(exc)[:800]
                tasks = [t for t in practice.api.call("GET", f"/workspaces/{practice.ws}/tasks?status=all")
                         if t["id"] not in seen_tasks]
                seen_tasks |= {t["id"] for t in tasks}
                lines += [f"## {title}", f"- run: **{status}** in {time.time() - started:.0f}s"
                          + (f" - error: {error}" if error else ""), "", _text(output) if output else "", ""]
                lines += [f"- task [{t['priority']}] {t['title']} → {t.get('assignee') or ''}" for t in tasks] + [""]
                print(f"{status:8} {title}", flush=True)
            for table in ("lab_followups", "messages", "briefings", "encounter_drafts", "appointments"):
                rows = practice.rows(f"select * from {table}")
                lines += [f"### {table} ({len(rows)} rows)", "```json",
                          json.dumps(rows[-4:], indent=1, default=str)[:2500], "```", ""]
    finally:
        mp.undo()
    out.write_text("\n".join(lines), encoding="utf-8")
    print(f"wrote {out.relative_to(ROOT)}")


def main() -> None:
    from demo.medical_office.setup import MODELS

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--model", default="rehearsal", help="rehearsal | final | an exact model id")
    parser.add_argument("--out", default="run")
    args = parser.parse_args()
    os.environ.setdefault("FHIR_ALLOW_PRIVATE_HOSTS", "true")
    asyncio.run(rehearse(MODELS.get(args.model, args.model), ROOT / "demo" / "rehearsal" / f"{args.out}.md"))


if __name__ == "__main__":
    main()
