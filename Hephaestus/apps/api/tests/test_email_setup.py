"""Platform gap 6: email for deployment - a test email, and production refuses to start without real email."""
from app.config import get_settings
from app.services import mailer

from .test_api import _headers, _signup


def test_owners_can_send_a_test_email_to_themselves_only(client):
    owner = _signup(client, "mail-owner@email.test")
    mailer.OUTBOX.clear()
    r = client.post("/platform/test-email", headers=_headers(owner), json={"to": "someone-else@evil.test"})
    assert r.status_code == 200, r.text
    assert r.json()["to"] == "mail-owner@email.test" and r.json()["backend"] == "console"
    assert [m["to"] for m in mailer.OUTBOX] == ["mail-owner@email.test"]          # never the address in the body
    assert client.post("/platform/test-email").status_code in (401, 403)


def test_production_refuses_to_start_without_real_email(monkeypatch):
    from app.services.production import review_settings

    settings = get_settings()
    monkeypatch.setattr(settings, "app_env", "production")
    monkeypatch.setattr(settings, "mail_backend", "console")
    assert any("MAIL_BACKEND=console" in b for b in review_settings(settings).blockers)
    monkeypatch.setattr(settings, "mail_backend", "smtp")
    monkeypatch.setattr(settings, "smtp_host", "")
    assert any("SMTP_HOST" in b for b in review_settings(settings).blockers)
    monkeypatch.setattr(settings, "smtp_host", "smtp.example.com")
    assert not any("MAIL_BACKEND" in b or "SMTP_HOST" in b for b in review_settings(settings).blockers)
