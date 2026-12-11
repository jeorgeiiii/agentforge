"""Product modules and editions: what a deployment ships, what the super admin switches, what stays invisible."""

import pytest

from app.config import get_settings
from app.services import editions
from tests.test_api import _headers, _signup


@pytest.fixture
def edition(client, monkeypatch):
    """Set the deployment's edition / modules / super admins for one test."""
    settings = get_settings()

    def apply(edition="full", modules="", admins=""):
        monkeypatch.setattr(settings, "agentforge_edition", edition)
        monkeypatch.setattr(settings, "agentforge_modules", modules)
        monkeypatch.setattr(settings, "agentforge_superadmin_emails", admins)
        editions.invalidate_cache()

    yield apply
    from app.db import SessionLocal
    from app.models import PlatformSettingRecord
    with SessionLocal() as db:  # leave every module switched on for the other tests
        record = db.get(PlatformSettingRecord, "disabled_modules")
        if record:
            db.delete(record)
            db.commit()
    editions.invalidate_cache()


# --------------------------------------------------------------------------- route map

@pytest.mark.parametrize("method,path,expected", [
    ("GET", "/health", None),
    ("GET", "/api/platform/modules", None),
    ("POST", "/internal/runs/1/events", None),
    ("GET", "/workspaces", None),
    ("GET", "/credentials", None),
    ("POST", "/hephaestus/generate", editions.STUDIO),
    ("GET", "/node-types", editions.STUDIO),
    ("POST", "/graphs", editions.STUDIO),
    ("PUT", "/api/graphs/7", editions.STUDIO),
    ("POST", "/graphs/7/publish", editions.STUDIO),
    ("GET", "/graphs/7/versions", editions.STUDIO),
    ("GET", "/workspaces/3/data-sources", editions.STUDIO),
    ("GET", "/graphs", editions.RUNTIME),
    ("GET", "/graphs/7", editions.RUNTIME),
    ("POST", "/graphs/7/runs", editions.RUNTIME),
    ("POST", "/graphs/7/runs/9/approval", editions.RUNTIME),
    ("PATCH", "/tasks/4", editions.RUNTIME),
    ("POST", "/webhooks/abc", editions.RUNTIME),
    ("GET", "/usage", editions.OS),
    ("GET", "/workspaces/3/limits", editions.OS),
    ("POST", "/graphs/7/runs/9/trace/export", editions.OS),
    ("GET", "/workspaces/3/fleet", editions.OS),
    ("GET", "/workspaces/3/runs", editions.OS),
    ("POST", "/graphs/7/pause", editions.OS),
    ("GET", "/workspaces/3/registry", editions.OS),
    ("GET", "/workspaces/3/apps", editions.APPS),
    ("GET", "/workspaces/3/live-apps/front-desk", editions.APPS),
    ("GET", "/app-block-types", editions.APPS),
    ("PUT", "/graphs/7/card", editions.OS),
    ("POST", "/workspaces/3/pause-agents", editions.OS),
    ("GET", "/apps/hrms", editions.APPS),
])
def test_route_map(method, path, expected):
    assert editions.required_modules(method, path) == expected


def test_editions_resolve_and_typos_fail(edition):
    edition("agentic-os")
    assert editions.licensed_modules() == ("agentic_os",)
    edition("full", modules="agent_studio, agentic_os")
    assert editions.licensed_modules() == ("agent_studio", "agentic_os")
    edition("agentic-oss")
    with pytest.raises(ValueError, match="unknown"):
        editions.licensed_modules()
    edition("full", modules="agent_studio,crm")
    with pytest.raises(ValueError, match="crm"):
        editions.licensed_modules()


# --------------------------------------------------------------------------- deployment-time hiding

def test_agentic_os_edition_hides_the_builder(client, edition):
    edition("agentic-os")
    token = _signup(client, "os-only@example.com")
    assert client.get("/node-types", headers=_headers(token)).status_code == 404
    assert client.post("/hephaestus/generate", json={"prompt": "x"}, headers=_headers(token)).status_code == 404
    assert client.post("/graphs", json={"name": "x"}, headers=_headers(token)).status_code == 404
    assert client.get("/api/node-types", headers=_headers(token)).status_code == 404
    # running agents and governance stay
    assert client.get("/graphs", headers=_headers(token)).status_code == 200
    assert client.get("/usage", headers=_headers(token)).status_code == 200
    shown = client.get("/platform/modules", headers=_headers(token)).json()
    assert shown["enabled"] == ["agentic_os"] and shown["is_superadmin"] is False


def test_agent_platform_edition_hides_governance(client, edition):
    edition("agent-platform")
    token = _signup(client, "studio-only@example.com")
    assert client.get("/usage", headers=_headers(token)).status_code == 404
    assert client.get("/node-types", headers=_headers(token)).status_code == 200
    assert client.get("/graphs", headers=_headers(token)).status_code == 200


def test_disabled_module_list_never_mentions_it(client, edition):
    edition("agent-platform")
    token = _signup(client, "no-leak@example.com")
    body = client.get("/platform/modules", headers=_headers(token)).text
    assert "agentic_os" not in body and "app_builder" not in body


# --------------------------------------------------------------------------- super admin switchboard

def test_super_admin_switches_modules_within_the_licence(client, edition):
    edition("platform-and-os", admins="boss@example.com")
    boss = _signup(client, "boss@example.com")
    member = _signup(client, "member@example.com")

    assert client.get("/platform/admin/modules", headers=_headers(member)).status_code == 403
    assert client.put("/platform/admin/modules", json={"enabled": []}, headers=_headers(member)).status_code == 403
    assert client.get("/platform/admin/modules").status_code in (401, 403)

    view = client.get("/platform/admin/modules", headers=_headers(boss)).json()
    assert [m["key"] for m in view["modules"]] == ["agent_studio", "agentic_os"]

    # switch the builder off: its routes disappear for everyone, the switchboard itself stays reachable
    off = client.put("/platform/admin/modules", json={"enabled": ["agentic_os"]}, headers=_headers(boss))
    assert off.status_code == 200, off.text
    assert client.get("/node-types", headers=_headers(member)).status_code == 404
    assert client.get("/platform/modules", headers=_headers(member)).json()["enabled"] == ["agentic_os"]
    assert client.get("/platform/admin/modules", headers=_headers(boss)).status_code == 200

    # a module that was never shipped cannot be switched on from the UI
    bad = client.put("/platform/admin/modules", json={"enabled": ["agentic_os", "app_builder"]}, headers=_headers(boss))
    assert bad.status_code == 422 and "licence" in bad.json()["detail"]

    on = client.put("/platform/admin/modules", json={"enabled": ["agent_studio", "agentic_os"]}, headers=_headers(boss))
    assert on.status_code == 200
    assert client.get("/node-types", headers=_headers(member)).status_code == 200
    assert client.get("/platform/modules", headers=_headers(boss)).json()["is_superadmin"] is True


def test_super_admin_changes_are_audited(client, edition):
    from sqlalchemy import select

    from app.db import SessionLocal
    from app.models import AuditEventRecord

    edition("full", admins="auditor-boss@example.com")
    boss = _signup(client, "auditor-boss@example.com")
    client.put("/platform/admin/modules", json={"enabled": ["agent_studio"]}, headers=_headers(boss))
    with SessionLocal() as db:
        events = db.execute(select(AuditEventRecord).where(AuditEventRecord.action == "platform.modules.update")).scalars().all()
    assert events and events[-1].details["enabled"] == ["agent_studio"]
