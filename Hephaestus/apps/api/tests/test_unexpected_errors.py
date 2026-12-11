"""An unexpected crash answers JSON with a request id (the UI shows it), never a bare text 500."""
from fastapi.testclient import TestClient

from app.main import app
from app.routes import auth as auth_routes


def test_unexpected_error_returns_json_with_request_id(monkeypatch):
    def boom(*_args, **_kwargs):
        raise RuntimeError("simulated crash")

    monkeypatch.setattr(auth_routes.auth, "check_login", boom)
    with TestClient(app, raise_server_exceptions=False) as c:
        r = c.post("/auth/login", json={"email": "someone@example.com", "password": "whatever-long-enough"})
    assert r.status_code == 500
    body = r.json()
    assert body["request_id"] and body["request_id"] in body["detail"]
    assert "simulated crash" not in body["detail"]  # internals stay in the log
