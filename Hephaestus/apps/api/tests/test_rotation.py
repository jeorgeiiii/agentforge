"""Platform gap 3: rotation reminders for database logins, SSH keys and saved keys."""
from datetime import timedelta

from sqlalchemy import select

from app.db import SessionLocal
from app.models import CredentialRecord, DataSourceRecord, TaskRecord
from app.services.common import now_utc
from app.services.rotation import is_due, overdue, remind

from .test_api import _headers, _signup
from .test_discovery import crm_db  # noqa: F401  (fixture)


def _age(model, record_id, field, days):
    with SessionLocal() as db:
        record = db.get(model, record_id)
        setattr(record, field, now_utc() - timedelta(days=days))
        db.commit()


def test_old_secrets_get_one_inbox_reminder_each_without_the_secret(client, crm_db):
    owner = _signup(client, "rotate@secrets.test")
    ws = client.get("/workspaces", headers=_headers(owner)).json()[0]["id"]
    url = f"sqlite:///{crm_db.as_posix()}"
    source = client.post(f"/workspaces/{ws}/data-sources", headers=_headers(owner), json={"name": "Firm DB", "url": url}).json()
    key = client.post("/credentials", headers=_headers(owner), json={
        "name": "Groq", "type": "api_key", "workspace_id": ws, "data": {"api_key": "gsk_SECRET123", "base_url": "https://api.groq.com/openai/v1"}}).json()
    assert source["rotation_due"] is False and key["rotation_due"] is False
    _age(DataSourceRecord, source["id"], "secrets_changed_at", 120)
    _age(CredentialRecord, key["id"], "secret_changed_at", 95)
    assert client.get(f"/workspaces/{ws}/data-sources", headers=_headers(owner)).json()[0]["rotation_due"] is True
    with SessionLocal() as db:
        mine = [i for i in overdue(db) if i["workspace_id"] == ws]
        assert {(i["kind"], i["name"]) for i in mine} == {("data_source", "Firm DB"), ("credential", "Groq")}
        assert remind(db) >= 2
        assert remind(db) == 0                                          # not repeated while the tasks are open
        tasks = db.scalars(select(TaskRecord).where(TaskRecord.workspace_id == ws)).all()
        assert {t.dedupe_key for t in tasks} >= {f"rotate:data_source:{source['id']}", f"rotate:credential:{key['id']}"}
        assert all("gsk_SECRET123" not in t.title + t.details and url not in t.details for t in tasks)


def test_a_new_secret_resets_the_clock_but_a_rename_does_not(client):
    owner = _signup(client, "rotate2@secrets.test")
    ws = client.get("/workspaces", headers=_headers(owner)).json()[0]["id"]
    key = client.post("/credentials", headers=_headers(owner), json={
        "name": "Old", "type": "api_key", "workspace_id": ws, "data": {"api_key": "a"}}).json()
    _age(CredentialRecord, key["id"], "secret_changed_at", 200)
    renamed = client.patch(f"/credentials/{key['id']}", headers=_headers(owner), json={"name": "Renamed"}).json()
    assert renamed["rotation_due"] is True                                # a rename is not a rotation
    replaced = client.patch(f"/credentials/{key['id']}", headers=_headers(owner), json={"data": {"api_key": "b"}}).json()
    assert replaced["rotation_due"] is False                              # a new secret is


def test_rotation_reminders_can_be_switched_off(monkeypatch):
    from app.config import get_settings

    monkeypatch.setattr(get_settings(), "secret_rotation_days", 0)
    assert is_due(now_utc() - timedelta(days=10000)) is False
