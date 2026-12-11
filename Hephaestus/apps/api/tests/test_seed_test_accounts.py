"""PRD Q-01 / Q-02: the staging seed creates the 13 test accounts and never runs in production."""
import pytest

from app import seed_test_accounts as seeding
from app.config import get_settings
from tests.test_api import _headers


def test_seed_creates_the_accounts_once_and_signs_in(client):
    rows = seeding.seed("seed.tester@aavya.com", "a long shared test passphrase")
    assert len(rows) == 13 and rows[0][0] == "seed.tester@aavya.com"
    assert {r[0] for r in rows} >= {"seed.tester+builder1@aavya.com", "seed.tester+leaver@aavya.com"}
    assert len(seeding.seed("seed.tester@aavya.com", "a long shared test passphrase")) == 13  # idempotent
    login = client.post("/auth/login", json={"email": "seed.tester+owner-b@aavya.com",
                                             "password": "a long shared test passphrase"}, headers=_headers())
    assert login.status_code == 200
    client.cookies.clear()
    spaces = client.get("/workspaces", headers=_headers(login.json()["token"])).json()
    assert [s["name"] for s in spaces] == [seeding.WORKSPACE_B]  # owner B sees only Workspace B


def test_seed_refuses_production(monkeypatch):
    monkeypatch.setattr(get_settings(), "app_env", "production")
    with pytest.raises(SystemExit, match="production"):
        seeding.seed("seed.tester@aavya.com", "a long shared test passphrase")
