"""Runs demo workflows end to end in tests: the real API (in-process), the real worker code on Temporal's test
server, the synthetic EHR, and the stub model instead of Claude.

    async with Practice(tmp_path, "who@demo.test", rules) as practice:
        result = await practice.run("Receptionist", {"message": "...", "session_id": "s1"})
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Any

import httpx

from demo.tests import api_env  # noqa: F401  (configures and starts the in-process API first)
from demo.tests.api_env import app, owner_api

import activities  # noqa: E402
import api_client  # noqa: E402
import fhir_client  # noqa: E402
from activities import (checkpoint_state, emit_events, execute_node, llm_chat, load_memory,  # noqa: E402
                        save_memory, save_summary)
from temporalio.testing import WorkflowEnvironment  # noqa: E402
from temporalio.worker import Worker  # noqa: E402
from workflow import AgentWorkflow, RunGraphWorkflow  # noqa: E402

from demo.fhir_sim.app import create_app as fhir_app  # noqa: E402
from demo.llm_stub.app import reply  # noqa: E402
from demo.medical_office import setup  # noqa: E402
from demo.medical_office.data import generate  # noqa: E402

TODAY = date(2026, 11, 17)
FHIR_BASE = "http://fhir.local/fhir"
QUEUE = "demo-tests"


class _Handle:
    def __init__(self, signals: list | None = None, workflow_id: str = ""):
        self.signals, self.workflow_id = signals, workflow_id

    async def signal(self, name, arg):
        self.signals.append((self.workflow_id, name, arg))  # the test forwards it to Temporal's test server

    def __getattr__(self, _name):
        async def noop(*_a, **_k):
            return None
        return noop


class FakeTemporal:
    """What the API would send to Temporal: start requests are kept for the test to run itself."""

    def __init__(self) -> None:
        self.started: list[dict[str, Any]] = []
        self.signals: list[tuple[str, str, Any]] = []

    async def start_workflow(self, _name, payload, id, task_queue):  # noqa: A002
        self.started.append(payload)

    async def create_schedule(self, *_a, **_k):
        return None

    def get_schedule_handle(self, _schedule_id):
        return _Handle()

    def get_workflow_handle(self, workflow_id):
        return _Handle(self.signals, workflow_id)


class Practice:
    def __init__(self, tmp_path: Path, email: str, rules: list[dict[str, Any]] | None, monkeypatch,
                 model: dict[str, str] | None = None):
        """rules: the stub model's script; None = a real model (`model`: name, api_key, base_url, model)."""
        self.tmp_path, self.email, self.rules, self.mp = tmp_path, email, rules, monkeypatch
        self.model = model or {"name": "Stub model", "api_key": "stub", "base_url": "https://stub.example/v1",
                               "model": "stub"}
        self.llm_requests: list[dict[str, Any]] = []

    async def __aenter__(self) -> "Practice":
        import app.services.runs as runs_service

        self.temporal = FakeTemporal()

        async def fake_client():
            return self.temporal

        self.mp.setattr(runs_service, "get_temporal_client", fake_client)
        import app.services.triggers as triggers_service
        self.mp.setattr(triggers_service, "get_temporal_client", fake_client)
        # worker -> API, in process
        self.mp.setattr(api_client, "INTERNAL_TOKEN", "test-internal-token")
        self.mp.setattr(api_client, "_client", httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://api",
            headers={"X-Internal-Token": "test-internal-token"}))
        # worker -> stub model
        def model(request: httpx.Request) -> httpx.Response:
            body = json.loads(request.content)
            self.llm_requests.append(body)
            return httpx.Response(200, json=reply(body, self.rules))

        async def public_ok(_url):
            return None

        if self.rules is not None:
            self.mp.setattr(activities, "_llm_client", lambda: httpx.AsyncClient(transport=httpx.MockTransport(model)))
            self.mp.setattr(activities, "validate_public_http_url", public_ok)
        # worker -> synthetic EHR
        bundle = self.tmp_path / "bundle.json"
        bundle.write_text(json.dumps(generate(today=TODAY).fhir_bundle))
        self.ehr = fhir_app(bundle, admin_token="admin", read_token="read-secret")
        self.mp.setenv("FHIR_ALLOW_PRIVATE_HOSTS", "true")
        self.mp.setenv("APP_ENV", "development")
        self.mp.setenv("FHIR_DEV_HOSTS", "fhir.local")
        self.mp.setattr(fhir_client, "TRANSPORT", httpx.ASGITransport(app=self.ehr))
        # the practice itself
        self.api, self.ws = owner_api(self.email)
        self.ids = setup.run_setup(self.api, self.ws, model=self.model,
                                   fhir={"base_url": FHIR_BASE, "token": "read-secret"},
                                   out_dir=self.tmp_path / "data", today=TODAY, say=lambda _m: None)
        self.env = await WorkflowEnvironment.start_time_skipping()
        self.worker = Worker(self.env.client, task_queue=QUEUE, workflows=[RunGraphWorkflow, AgentWorkflow],
                             activities=[execute_node, llm_chat, load_memory, save_memory, save_summary, emit_events,
                                         checkpoint_state])
        await self.worker.__aenter__()
        return self

    async def __aexit__(self, *exc):
        await self.worker.__aexit__(*exc)
        await self.env.shutdown()

    async def run(self, workflow: str, run_input: dict[str, Any], approvals: tuple[bool, ...] = ()) -> dict[str, Any]:
        """Runs a published workflow; each approval step is answered (through the API, as the owner) in order."""
        import asyncio

        graph_id = self.ids["workflows"][workflow]
        run = self.api.call("POST", f"/graphs/{graph_id}/runs", {"input": run_input})
        payload = self.temporal.started.pop()
        handle = await self.env.client.start_workflow(RunGraphWorkflow.execute_graph_workflow, payload,
                                                      id=payload["run"]["workflow_id"], task_queue=QUEUE)
        path = f"/graphs/{graph_id}/runs/{run['id']}"
        for approved in approvals:
            for _ in range(200):
                state = self.api.call("GET", path)
                if state["status"] == "paused" and ((state.get("state") or {}).get("waiting_for") or {}).get("node_id"):
                    break
                await asyncio.sleep(0.05)
            else:
                raise AssertionError(f"{workflow} never stopped for approval: {state['status']}")
            node = state["state"]["waiting_for"]["node_id"]
            self.api.call("POST", f"{path}/approval", {"node_id": node, "approved": approved})
            _, name, arg = self.temporal.signals.pop(0)
            await handle.signal(name, arg)
        result = await handle.result()
        return {"run": self.api.call("GET", path), "result": result}

    def rows(self, sql: str) -> list[dict[str, Any]]:
        return self.api.call("POST", f"/data-sources/{self.ids['store_id']}/query", {"sql": sql})["rows"]

    def tasks(self) -> list[dict[str, Any]]:
        return self.api.call("GET", f"/workspaces/{self.ws}/tasks")
