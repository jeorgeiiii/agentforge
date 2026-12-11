"""Back to the morning of the demo: seed data (dated today), no open tasks, no waiting approvals, EHR reset.

    python -m demo.medical_office.reset --api http://localhost:8000 --email you@aavya.com --workspace 3

Run history and the audit log are kept (they are the record of what happened). Use a workspace just for the demo:
every open task and waiting approval in it is closed.
"""

from __future__ import annotations

import os
from datetime import date
from pathlib import Path
from typing import Callable

import httpx

from demo.medical_office import data
from demo.medical_office.client import Api, SetupError
from demo.medical_office.setup import OUT_DIR, STORE_NAME, import_tables, update_dictionary


def run_reset(api: Api, ws: int, *, out_dir: Path = OUT_DIR, today: date | None = None,
              fhir_root: str | None = None, fhir_admin_token: str | None = None,
              say: Callable[[str], None] = print) -> None:
    if fhir_root and not fhir_admin_token:  # checked first: never half a reset
        raise SetupError("Set FHIR_SIM_ADMIN_TOKEN (as the synthetic EHR was started with) to reset delivered labs, "
                         "or pass --skip-ehr.")
    today = today or date.today()
    practice = data.generate(today=today)
    data.write(practice, out_dir)
    store = next(s for s in api.call("GET", f"/workspaces/{ws}/data-sources") if s["name"] == STORE_NAME)
    import_tables(api, store["id"], out_dir, mode="replace")
    update_dictionary(api, ws, store["id"], practice, today)
    stopped = 0  # runs a rehearsal left waiting (for approval) or still running: approving them later would
    for graph in api.call("GET", f"/graphs?workspace_id={ws}"):  # write rehearsal records into the fresh data
        for run in api.call("GET", f"/graphs/{graph['id']}/runs?limit=100"):
            if run["status"] in ("queued", "running", "paused"):
                api.call("POST", f"/graphs/{graph['id']}/runs/{run['id']}/cancel")
                stopped += 1
    tasks = api.call("GET", f"/workspaces/{ws}/tasks")
    for task in tasks:
        api.call("PATCH", f"/tasks/{task['id']}", {"status": "cancelled"})
    waiting = api.call("GET", f"/workspaces/{ws}/action-requests?status=pending")
    for request in waiting:
        api.call("POST", f"/action-requests/{request['id']}/reject", {})
    if fhir_root and fhir_admin_token:
        httpx.post(f"{fhir_root.rstrip('/')}/_demo/reset", headers={"Authorization": f"Bearer {fhir_admin_token}"},
                   timeout=30).raise_for_status()
    say(f"reset: {len(data.TABLES)} tables reloaded for {today}; {stopped} run(s) stopped; {len(tasks)} task(s) cancelled; "
        f"{len(waiting)} approval request(s) rejected" + ("; EHR reset" if fhir_root and fhir_admin_token else ""))


def main(argv=None) -> None:
    import argparse
    import getpass

    parser = argparse.ArgumentParser(description="Reset the Medical Office demo workspace.")
    parser.add_argument("--api", default="http://localhost:8000")
    parser.add_argument("--email", required=True)
    parser.add_argument("--workspace", type=int, required=True)
    parser.add_argument("--fhir-root", default="http://127.0.0.1:8090")
    parser.add_argument("--skip-ehr", action="store_true", help="leave the synthetic EHR as it is")
    args = parser.parse_args(argv)
    password = os.getenv("DEMO_PASSWORD") or getpass.getpass("Hephaestus password: ")
    run_reset(Api.login(args.api, args.email, password), args.workspace,
              fhir_root=None if args.skip_ehr else args.fhir_root,
              fhir_admin_token=os.getenv("FHIR_SIM_ADMIN_TOKEN"))


if __name__ == "__main__":
    main()
