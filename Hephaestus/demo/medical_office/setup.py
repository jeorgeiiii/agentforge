"""One command to set up the Medical Office demo in a Hephaestus workspace (synthetic data only).

    python -m demo.medical_office.setup --api http://localhost:8000 --email you@aavya.com --workspace 3 \
        --model rehearsal --fhir-url http://127.0.0.1:8090/fhir

The password comes from DEMO_PASSWORD (or a prompt). The Claude key is read from .devkit/secrets/claude.env
(ANTHROPIC_API_KEY=...) and only ever sent to the API's saved keys - never printed or logged.
Running it again updates what it made; it never makes duplicates. Use a workspace just for the demo.
"""

from __future__ import annotations

import io
import os
from datetime import date
from pathlib import Path
from typing import Any, Callable

from demo.medical_office import data, ontology
from demo.medical_office.client import Api, SetupError

ROOT = Path(__file__).resolve().parents[2]
STORE_NAME = "Practice operations (synthetic)"
FHIR_KEY_NAME = "Synthetic EHR (FHIR)"
OUT_DIR = ROOT / ".devkit" / "demo-data"
SECRETS = ROOT / ".devkit" / "secrets" / "claude.env"
MODELS = {"rehearsal": os.getenv("DEMO_MODEL_REHEARSAL", "claude-haiku-5-5"),
          "final": os.getenv("DEMO_MODEL_FINAL", "claude-sonnet-5-5")}
CLAUDE_BASE_URL = "https://api.anthropic.com/v1"


def _table_names(api: Api, store_id: int) -> set[str]:
    return {t["name"] for t in (api.call("GET", f"/data-sources/{store_id}/schema") or {}).get("tables") or []}


def import_tables(api: Api, store_id: int, out_dir: Path, mode: str, only_missing: bool = False) -> None:
    have = _table_names(api, store_id) if only_missing else set()
    for table in data.TABLES:
        if table in have:
            continue
        content = (Path(out_dir) / f"{table}.csv").read_bytes()
        api.call("POST", f"/data-sources/{store_id}/import", files={"file": (f"{table}.csv", io.BytesIO(content), "text/csv")},
                 data={"table": table, "mode": mode})


def _store(api: Api, ws: int) -> dict[str, Any]:
    for source in api.call("GET", f"/workspaces/{ws}/data-sources"):
        if source["name"] == STORE_NAME:
            return source
    return api.call("POST", f"/workspaces/{ws}/data-stores", {
        "kind": "duckdb", "name": STORE_NAME,
        "description": "Synthetic practice operations for the Medical Office demo: patients, calendar, appointments, "
                       "messages, referrals, care items, lab follow-ups, briefings, encounter notes. No real patients."})


def _credential(api: Api, ws: int, name: str, kind: str, secret: dict[str, Any]) -> int:
    for cred in api.call("GET", f"/credentials?workspace_id={ws}"):
        if cred["name"] == name:
            api.call("PATCH", f"/credentials/{cred['id']}", {"data": secret})
            return cred["id"]
    return api.call("POST", "/credentials", {"name": name, "type": kind, "workspace_id": ws, "data": secret})["id"]


def _publish_ontology(api: Api, ws: int, store_id: int) -> None:
    wanted = ontology.definition(store_id)
    current = api.call("GET", f"/workspaces/{ws}/ontology")
    published = current.get("published") or {}
    same = (set(published.get("types") or {}) == set(wanted["types"])
            and all((published["types"][t].get("mappings") or [{}])[0].get("data_source_id") == store_id
                    for t in wanted["types"])
            and sorted(link["name"] for link in published.get("links") or []) == sorted(l["name"] for l in wanted["links"]))
    if same:
        return
    saved = api.call("PUT", f"/workspaces/{ws}/ontology", {"draft": wanted, "base_updated_at": current["updated_at"]})
    api.call("POST", f"/workspaces/{ws}/ontology/publish", {"base_updated_at": saved["updated_at"]})


def update_dictionary(api: Api, ws: int, store_id: int, practice: data.Practice, today: date) -> None:
    source = next(s for s in api.call("GET", f"/workspaces/{ws}/data-sources") if s["id"] == store_id)
    dictionary = dict(source.get("dictionary") or {})
    columns = {table: list(rows[0]) for table, rows in practice.tables.items()}
    dictionary["writable"] = {**(dictionary.get("writable") or {}), **ontology.agent_writable(columns)}
    dictionary["today"] = str(today)
    dictionary["notes"] = "Synthetic demo data - no real patients. Physician: Dr. Neha Rao."
    api.call("PATCH", f"/data-sources/{store_id}", {"dictionary": dictionary})


TRANSCRIPT = Path(__file__).with_name("transcripts") / "asha_call.txt"


def upload_transcript(api: Api, ws: int) -> dict[str, Any]:
    """The simulated call transcript the Documentation assistant reads (uploaded once, found by name later)."""
    for f in api.call("GET", f"/files?workspace_id={ws}") or []:
        if f.get("name") == TRANSCRIPT.name:
            return f["ref"]
    return api.call("POST", "/files", files={"file": (TRANSCRIPT.name, TRANSCRIPT.read_bytes(), "text/plain")},
                    data={"workspace_id": str(ws)})["ref"]


def install_workflows(api: Api, ws: int, ids: dict[str, Any], say: Callable[[str], None] = print) -> dict[str, int]:
    """Creates or updates each agent's workflow (matched by name) and publishes it."""
    from demo.medical_office import agents

    existing = {g["name"]: g for g in api.call("GET", f"/graphs?workspace_id={ws}")}
    made = {}
    for spec in agents.workflows(ids):
        body = {"name": spec["name"], "description": spec["description"], "definition": spec["definition"]}
        graph = existing.get(spec["name"])
        if graph:
            api.call("PUT", f"/graphs/{graph['id']}", body)
        else:
            graph = api.call("POST", "/graphs", {**body, "workspace_id": ws})
        api.call("POST", f"/graphs/{graph['id']}/publish", {})
        made[spec["name"]] = graph["id"]
        say(f"workflow {graph['id']}: {spec['name']} (published)")
    return made


def install_app(api: Api, ws: int, ids: dict[str, Any], say: Callable[[str], None] = print) -> int:
    from demo.medical_office import app_definition as app

    found = next((a for a in api.call("GET", f"/workspaces/{ws}/apps") if a["slug"] == app.APP_SLUG), None)
    if found is None:
        found = api.call("POST", f"/workspaces/{ws}/apps", {"name": app.APP_NAME, "slug": app.APP_SLUG})
    api.call("PUT", f"/apps/{found['id']}", {"definition": app.definition(ids), "theme": app.THEME, "name": app.APP_NAME})
    api.call("POST", f"/apps/{found['id']}/publish")
    say(f"app {found['id']}: {app.APP_NAME} (published at /a/{app.APP_SLUG})")
    return found["id"]


def run_setup(api: Api, ws: int, *, model: dict[str, str], fhir: dict[str, str], out_dir: Path = OUT_DIR,
              today: date | None = None, say: Callable[[str], None] = print,
              timezone: str = "Asia/Kolkata") -> dict[str, Any]:
    """model: {name, api_key, base_url, model}; fhir: {base_url, token}. Returns the ids it made or found."""
    today = today or date.today()
    practice = data.generate(today=today)
    data.write(practice, out_dir)
    store = _store(api, ws)
    import_tables(api, store["id"], out_dir, mode="replace", only_missing=True)
    _publish_ontology(api, ws, store["id"])
    update_dictionary(api, ws, store["id"], practice, today)
    say(f"store {store['id']}: {STORE_NAME} ({len(data.TABLES)} tables)")
    fhir_id = _credential(api, ws, FHIR_KEY_NAME, "custom",
                          {"base_url": fhir["base_url"], "auth": "bearer", "token": fhir["token"],
                           "synthetic_data": True})
    say(f"saved key {fhir_id}: {FHIR_KEY_NAME}")
    model_id = _credential(api, ws, model["name"], "api_key", {"api_key": model["api_key"], "base_url": model["base_url"]})
    say(f"saved key {model_id}: {model['name']} (model {model['model']})")
    ids = {"workspace_id": ws, "store_id": store["id"], "fhir_credential_id": fhir_id,
           "model_credential_id": model_id, "model": model["model"], "base_url": model["base_url"],
           "timezone": timezone}  # the practice's clock: calendar times in the data are local
    ids["transcript"] = upload_transcript(api, ws)
    ids["workflows"] = install_workflows(api, ws, ids, say)
    ids["app_id"] = install_app(api, ws, ids, say)
    return ids


def read_claude_key(path: Path = SECRETS) -> str:
    if not path.is_file():
        raise SetupError(f"No Claude key file at {path.relative_to(ROOT)}. Create it with one line: "
                         "ANTHROPIC_API_KEY=... (it is git-ignored).")
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip().startswith("ANTHROPIC_API_KEY="):
            key = line.split("=", 1)[1].strip().strip('"').strip("'")
            if key:
                return key
    raise SetupError(f"{path.relative_to(ROOT)} has no ANTHROPIC_API_KEY= line.")


def _args(argv=None):
    import argparse
    import getpass

    parser = argparse.ArgumentParser(description="Set up the Medical Office demo (synthetic data).")
    parser.add_argument("--api", default="http://localhost:8000")
    parser.add_argument("--email", required=True)
    parser.add_argument("--workspace", type=int, required=True)
    parser.add_argument("--model", choices=["rehearsal", "final", "stub"], default="rehearsal")
    parser.add_argument("--stub-url", default="", help="public https address of the stub model (stub only)")
    parser.add_argument("--fhir-url", default="http://127.0.0.1:8090/fhir")
    parser.add_argument("--timezone", default="Asia/Kolkata", help="the practice's time zone (IANA name)")
    args = parser.parse_args(argv)
    args.password = os.getenv("DEMO_PASSWORD") or getpass.getpass("Hephaestus password: ")
    return args


def main(argv=None) -> None:
    args = _args(argv)
    if args.model == "stub":
        model = {"name": "Stub model (dry run)", "api_key": "stub", "base_url": args.stub_url, "model": "stub"}
    else:
        model = {"name": "Claude (demo)", "api_key": read_claude_key(), "base_url": CLAUDE_BASE_URL,
                 "model": MODELS[args.model]}
    fhir_token = os.getenv("FHIR_SIM_READ_TOKEN")
    if not fhir_token:
        raise SetupError("Set FHIR_SIM_READ_TOKEN (the same value the synthetic EHR was started with).")
    api = Api.login(args.api, args.email, args.password)
    run_setup(api, args.workspace, model=model, fhir={"base_url": args.fhir_url, "token": fhir_token},
              timezone=args.timezone)


if __name__ == "__main__":
    main()
