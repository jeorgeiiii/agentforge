"""An in-process Hephaestus API for demo tests (same settings as apps/api/tests/conftest.py)."""

import base64
import itertools
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
_DB = Path(tempfile.mkdtemp()) / "demo.db"
os.environ.update({
    "DATABASE_URL": f"sqlite:///{_DB.as_posix()}", "INTERNAL_API_TOKEN": "test-internal-token",
    "CREDENTIALS_MASTER_KEY": base64.urlsafe_b64encode(b"k" * 32).decode(), "REDIS_URL": "redis://127.0.0.1:1/0",
    "TEMPORAL_ADDRESS": "127.0.0.1:1", "AUTH_REQUIRED": "false", "TRUSTED_PROXIES": "testclient",
    "RUN_RECONCILE_INTERVAL_SECONDS": "0", "RETENTION_INTERVAL_HOURS": "0",
    "STORAGE_LOCAL_DIR": str(_DB.parent / "storage"), "HEPHAESTUS_API_KEY": "", "SIGNUP_ALLOWED_DOMAINS": "*",
    "EMAIL_VERIFICATION_REQUIRED": "false", "PASSWORD_MIN_LENGTH": "8", "GROQ_API_KEY": "",
    "KNOWLEDGE_EMBEDDINGS": "hash", "HELIX_URL": "", "FHIR_ALLOW_PRIVATE_HOSTS": "true", "FHIR_DEV_HOSTS": "fhir.local",
})
sys.path.insert(0, str(ROOT / "apps" / "api"))

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402
from demo.medical_office.client import Api  # noqa: E402

_client = TestClient(app)
_client.__enter__()  # runs the app startup (tables, settings checks) once for the test session
_ips = itertools.count(1)


def new_ip() -> str:
    """A fresh client address, so per-address rate limits don't carry between steps of a test."""
    return f"10.77.{next(_ips) // 250}.{next(_ips) % 250 + 1}"


def owner_api(email: str) -> tuple[Api, int]:
    r = _client.post("/auth/signup", json={"email": email, "password": "correct-horse", "name": "Demo"},
                     headers={"X-Forwarded-For": new_ip()})
    assert r.status_code == 201, r.text
    _client.cookies.clear()
    api = Api(_client, token=r.json()["token"], extra_headers={"X-Forwarded-For": new_ip()})
    return api, api.call("GET", "/workspaces")[0]["id"]
