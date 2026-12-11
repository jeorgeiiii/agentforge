"""A tiny Hephaestus API client for the demo scripts. Errors name the request, never echo what was sent."""

from __future__ import annotations

import time
from typing import Any

import httpx


class SetupError(RuntimeError):
    pass


def _safe_detail(path: str, response: httpx.Response) -> str:
    """What went wrong, never what was sent: validation errors keep only where and why (FastAPI echoes the request
    body in 'input'), and errors about saved keys say nothing more than their status."""
    try:
        detail = response.json().get("detail")
    except ValueError:
        return "(no details)"
    if isinstance(detail, list):  # validation errors: where and why only, never the 'input'
        return "; ".join(f"{'.'.join(str(x) for x in d.get('loc', []))}: {d.get('msg', '')}"
                         for d in detail if isinstance(d, dict))[:300]
    if path.startswith("/credentials"):
        return "the saved key was not accepted (details withheld: they may contain the key)"
    return str(detail)[:300]


class Api:
    def __init__(self, http: httpx.Client, token: str | None = None, extra_headers: dict[str, str] | None = None):
        self.http, self.token, self.extra_headers = http, token, dict(extra_headers or {})

    @classmethod
    def login(cls, base_url: str, email: str, password: str) -> "Api":
        api = cls(httpx.Client(base_url=base_url.rstrip("/"), timeout=120))
        api.token = api.call("POST", "/auth/login", {"email": email, "password": password})["token"]
        return api

    def call(self, method: str, path: str, body: Any = None, *, files: Any = None, data: Any = None,
             ok_missing: bool = False) -> Any:
        headers = {**self.extra_headers, **({"Authorization": f"Bearer {self.token}"} if self.token else {})}
        for attempt in range(4):
            response = self.http.request(method, path, json=body if files is None else None, files=files, data=data,
                                         headers=headers)
            if response.status_code != 429 or attempt == 3:
                break
            time.sleep(min(float(response.headers.get("Retry-After") or 15), 65))  # import limit: 10 a minute
        if ok_missing and response.status_code == 404:
            return None
        if response.status_code >= 400:
            raise SetupError(f"{method} {path.split('?')[0]} -> {response.status_code}: {_safe_detail(path, response)}")
        return response.json() if response.content else None
