"""The whole demo in ONE process, for recording: the Hephaestus API on :8001 (real HTTP, login required), the
worker code on Temporal's test server, the synthetic EHR, and Claude (or the stub model for a pipeline check).
State lives in --home (SQLite + stored files), so a stack can be stopped and started between chapters.

    python -m demo.video.stack --home ~/mo-video --model rehearsal [--seed]
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EMAIL = "dr.rao@demo.test"  # the demo physician's login; its password is made once and kept in <home>/login.json


def _private_file(path: Path, make) -> str:
    if not path.exists():
        path.write_text(make())
    path.chmod(0o600)
    return path.read_text().strip()


def _password(home: Path) -> str:
    import secrets

    return json.loads(_private_file(home / "login.json",
                                    lambda: json.dumps({"email": EMAIL, "password": secrets.token_urlsafe(18)})))["password"]


def _environment(home: Path) -> None:
    home.mkdir(parents=True, exist_ok=True)
    import secrets

    master = _private_file(home / "master.key", lambda: base64.urlsafe_b64encode(os.urandom(32)).decode())
    os.environ.update({
        "DATABASE_URL": os.environ.get("DEMO_DATABASE_URL") or f"sqlite:///{(home / 'heph.db').as_posix()}", "STORAGE_LOCAL_DIR": str(home / "storage"),
        "INTERNAL_API_TOKEN": secrets.token_urlsafe(32), "CREDENTIALS_MASTER_KEY": master,
        "REDIS_URL": "redis://127.0.0.1:1/0", "AUTH_REQUIRED": "true", "RUN_RECONCILE_INTERVAL_SECONDS": "0",
        "RETENTION_INTERVAL_HOURS": "0", "SIGNUP_ALLOWED_DOMAINS": "demo.test", "EMAIL_VERIFICATION_REQUIRED": "false",
        "KNOWLEDGE_EMBEDDINGS": "hash", "HELIX_URL": "memory://", "FHIR_ALLOW_PRIVATE_HOSTS": "true", "FHIR_DEV_HOSTS": "fhir.local", "APP_ENV": "development",
        "PUBLIC_APP_URL": "http://127.0.0.1:3100", "CORS_ORIGINS": "http://127.0.0.1:3100",
    })
    for path in (ROOT, ROOT / "apps" / "api", ROOT / "apps" / "worker", ROOT / "apps" / "core"):
        sys.path.insert(0, str(path))


def _seed(model: dict[str, str], home: Path) -> None:
    """Runs in a thread (the API serves on the event loop meanwhile)."""
    import httpx

    from demo.medical_office import setup
    from demo.medical_office.client import Api

    http = httpx.Client(base_url="http://127.0.0.1:8001", timeout=120)
    password = _password(home)
    made = http.post("/auth/signup", json={"email": EMAIL, "password": password, "name": "Dr. Neha Rao"})
    token = made.json()["token"] if made.status_code == 201 else None
    api = Api(http, token=token) if token else Api.login("http://127.0.0.1:8001", EMAIL, password)
    ws = api.call("GET", "/workspaces")[0]["id"]
    ids = setup.run_setup(api, ws, model=model, fhir={"base_url": "http://fhir.local/fhir", "token": "read-secret"},
                          out_dir=home / "data")
    (home / "ids.json").write_text(json.dumps(ids))


async def main() -> None:
    import faulthandler
    import signal

    faulthandler.register(signal.SIGUSR1, all_threads=True)  # `kill -USR1 <pid>` prints every thread's stack
    parser = argparse.ArgumentParser()
    parser.add_argument("--home", type=Path, required=True)
    parser.add_argument("--model", default="rehearsal", help="rehearsal | final | stub | a model id")
    parser.add_argument("--stub-rules", type=Path, help="stub model script (with --model stub)")
    parser.add_argument("--seed", action="store_true")
    args = parser.parse_args()
    _environment(args.home)

    import httpx
    import uvicorn
    from temporalio.testing import WorkflowEnvironment
    from temporalio.worker import Worker

    import activities
    import api_client
    import fhir_client
    from activities import (checkpoint_state, emit_events, execute_node, llm_chat, load_memory, save_memory,
                            save_summary)
    from app.main import app
    import app.services.runs as runs_service
    from demo.fhir_sim.app import create_app as fhir_app
    from demo.medical_office import data
    from demo.medical_office.setup import CLAUDE_BASE_URL, MODELS, read_claude_key
    from workflow import AgentWorkflow, RunGraphWorkflow

    env = await WorkflowEnvironment.start_time_skipping()

    async def temporal():
        return env.client

    runs_service.get_temporal_client = temporal
    api_client.INTERNAL_TOKEN = os.environ["INTERNAL_API_TOKEN"]
    api_client._client = httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://api",
                                           headers={"X-Internal-Token": api_client.INTERNAL_TOKEN})
    bundle = args.home / "data" / "fhir_bundle.json"
    if args.seed or not bundle.exists():
        data.write(data.generate(), args.home / "data")
    ehr = fhir_app(bundle, admin_token="admin-video", read_token="read-secret")
    fhir_client.TRANSPORT = httpx.ASGITransport(app=ehr)
    if args.model == "stub":
        from demo.llm_stub.app import load_rules, reply

        rules = load_rules(args.stub_rules) if args.stub_rules else []

        def stub(request: httpx.Request) -> httpx.Response:
            return httpx.Response(200, json=reply(json.loads(request.content), rules))

        async def public_ok(_url):
            return None

        activities._llm_client = lambda: httpx.AsyncClient(transport=httpx.MockTransport(stub))
        activities.validate_public_http_url = public_ok
        model = {"name": "Stub model (pipeline check)", "api_key": "stub", "base_url": "https://stub.example/v1",
                 "model": "stub"}
    else:
        model = {"name": "Claude (demo)", "api_key": read_claude_key(), "base_url": CLAUDE_BASE_URL,
                 "model": MODELS.get(args.model, args.model)}

    worker = Worker(env.client, task_queue=os.getenv("TEMPORAL_TASK_QUEUE", "agentforge"),
                    workflows=[RunGraphWorkflow, AgentWorkflow],
                    activities=[execute_node, llm_chat, load_memory, save_memory, save_summary, emit_events,
                                checkpoint_state])
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=8001, log_level="warning"))
    async with worker:
        serving = asyncio.create_task(server.serve())
        while not server.started:
            await asyncio.sleep(0.1)
        if args.seed or not (args.home / "ids.json").exists():
            await asyncio.to_thread(_seed, model, args.home)
        print("STACK READY", flush=True)
        await serving
    await env.shutdown()


if __name__ == "__main__":
    asyncio.run(main())
