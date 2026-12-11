"""Tiny client for the LOCAL Hephaestus API, shared by the BIRD benchmark scripts.

Reads the login from test-accounts.local.md (git-ignored) - same format as tests/run_local.py.
"""
import json
import os
import re
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
API = os.environ.get("HEPHAESTUS_API", "http://127.0.0.1:8000")
BIRD_DIR = Path(os.environ.get("BIRD_DIR", r"C:\Users\princ\bird-data\download\minidev\minidev\MINIDEV"))
STATE_DIR = Path(os.environ.get("BIRD_STATE_DIR", r"C:\Users\princ\bird-data"))


class ApiError(Exception):
    def __init__(self, method, path, code, body):
        super().__init__(f"{method} {path} -> {code}: {body[:400]!r}")
        self.code = code


def call(method, path, body=None, token=None, timeout=120, _tries=4):
    """Waits and retries when the project's rate limiter says 429 (its own protection, not an error)."""
    for attempt in range(_tries):
        try:
            return _call(method, path, body, token, timeout)
        except ApiError as e:
            if e.code != 429 or attempt == _tries - 1:
                raise
            print("   (project rate limit reached - waiting 61 s)", flush=True)
            time.sleep(61)


def _call(method, path, body=None, token=None, timeout=120):
    req = urllib.request.Request(
        API + path, method=method, data=json.dumps(body).encode() if body is not None else None,
        headers={"Content-Type": "application/json", **({"Authorization": f"Bearer {token}"} if token else {})})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read() or b"null")
    except urllib.error.HTTPError as e:
        raise ApiError(method, path, e.code, e.read()) from None


def login():
    text = (ROOT / "test-accounts.local.md").read_text(encoding="utf-8")
    account = text.split("## Branc-1 local test account")[-1]
    email = re.search(r"email: (\S+)", account).group(1)
    password = re.search(r"password: (\S+)", account).group(1)
    return call("POST", "/auth/login", {"email": email, "password": password})["token"]


def workspace_id(token):
    spaces = call("GET", "/workspaces", token=token)
    if not spaces:
        raise SystemExit("The test account has no workspace.")
    return spaces[0]["id"]


def load_state(name, default):
    p = STATE_DIR / name
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else default


def save_state(name, data):
    (STATE_DIR / name).write_text(json.dumps(data, indent=1), encoding="utf-8")
