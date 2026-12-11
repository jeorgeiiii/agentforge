"""Accounts (PRD I-18 to I-25): closed sign-up, email verification, password rules, forgot / reset / change
password, invitations for new people, and Hephaestus only for signed-in builders."""
import pytest

from app.config import get_settings
from app.services.mailer import OUTBOX
from tests.test_api import _headers, _signup

GOOD = "correct horse battery staple"  # 28 characters, spaces allowed


@pytest.fixture
def settings(monkeypatch):
    s = get_settings()

    def apply(**values):
        for key, value in values.items():
            monkeypatch.setattr(s, key, value)
    return apply


def _link_token(subject_part):
    mail = next(m for m in reversed(OUTBOX) if subject_part in m["subject"])
    return mail["text"].split("token=")[1].split()[0]


def _login(client, email, password):
    return client.post("/auth/login", json={"email": email, "password": password}, headers=_headers())


def _me(client, token):
    client.cookies.clear()  # the test client keeps the last login cookie; check only the bearer token
    return client.get("/auth/me", headers=_headers(token))


# ---------------------------------------------------------------- sign-up (I-18, I-24)

def test_signup_is_closed_unless_the_domain_is_listed(client, settings):
    settings(signup_allowed_domains="aavya.com")
    refused = client.post("/auth/signup", json={"email": "outsider@example.com", "password": GOOD}, headers=_headers())
    assert refused.status_code == 403 and "invite" in refused.json()["detail"]
    settings(signup_allowed_domains="")
    assert client.post("/auth/signup", json={"email": "nobody@aavya.com", "password": GOOD},
                       headers=_headers()).status_code == 403  # empty list = no self sign-up at all


def test_signup_with_verification_is_neutral_and_needs_the_link(client, settings):
    settings(signup_allowed_domains="aavya.com", email_verification_required=True)
    first = client.post("/auth/signup", json={"email": "vaibhav.pathak+verify@aavya.com", "password": GOOD},
                        headers=_headers())
    assert first.status_code == 202
    blocked = _login(client, "vaibhav.pathak+verify@aavya.com", GOOD)
    assert blocked.status_code == 401 and "Confirm your email" in blocked.json()["detail"]

    again = client.post("/auth/signup", json={"email": "vaibhav.pathak+verify@aavya.com", "password": GOOD},
                        headers=_headers())
    assert again.status_code == 202 and again.json() == first.json()  # same answer: nothing revealed
    assert "Someone tried to sign up" in OUTBOX[-1]["subject"]

    token = _link_token("Confirm your email")
    assert client.post("/auth/verify-email", json={"token": token}, headers=_headers()).status_code == 204
    assert client.post("/auth/verify-email", json={"token": token}, headers=_headers()).status_code == 400  # once
    assert _login(client, "vaibhav.pathak+verify@aavya.com", GOOD).status_code == 200


# ---------------------------------------------------------------- password rules (I-20)

@pytest.mark.parametrize("password, ok", [
    ("short pass", False),                         # under 15
    ("passwordpassword", False),                   # blocklisted
    ("rules+person@example.com", False),           # the person's own email
    ("Tr0ub4dor&3", False),                        # composition does not make up for length
    ("ëine lange Passphrase mit Ümlauten", True),  # Unicode and spaces are fine
    ("a" * 5 + " plain words are long enough", True),
    ("x" * 64, True),
])
def test_password_rules_follow_nist(client, settings, password, ok):
    settings(password_min_length=15)
    response = client.post("/auth/signup", json={"email": "rules+person@example.com", "password": password},
                           headers=_headers())
    if ok:
        assert response.status_code == 201, response.text
    else:
        assert response.status_code == 422, response.text
    if ok:  # free the address for the next case
        from app.db import SessionLocal
        from app.models import UserRecord
        with SessionLocal() as db:
            db.query(UserRecord).filter(UserRecord.email == "rules+person@example.com").delete()
            db.commit()


# ---------------------------------------------------------------- forgot / reset password (I-21)

def test_forgot_password_is_neutral_single_use_and_signs_everyone_out(client):
    old_session = _signup(client, "reset-me@example.com", password="first password here")
    unknown = client.post("/auth/forgot-password", json={"email": "no-such-person@example.com"}, headers=_headers())
    known = client.post("/auth/forgot-password", json={"email": "Reset-Me@example.com"}, headers=_headers())
    assert unknown.status_code == known.status_code == 202 and unknown.json() == known.json()

    mail = OUTBOX[-1]
    assert mail["to"] == "reset-me@example.com" and "first password here" not in mail["text"]
    assert mail["text"].count("http://localhost:3000/reset-password?token=") == 1  # PUBLIC_APP_URL, not Host
    token = _link_token("Reset your Hephaestus password")

    weak = client.post("/auth/reset-password", json={"token": token, "password": "short"}, headers=_headers())
    assert weak.status_code == 422  # the same rules; the link is not used up by a refused password
    assert client.post("/auth/reset-password", json={"token": token, "password": GOOD},
                       headers=_headers()).status_code == 400  # ...but a link works only once: ask again

    client.post("/auth/forgot-password", json={"email": "reset-me@example.com"}, headers=_headers())
    token = _link_token("Reset your Hephaestus password")
    done = client.post("/auth/reset-password", json={"token": token, "password": GOOD}, headers=_headers())
    assert done.status_code == 204 and "set-cookie" not in done.headers  # no automatic login
    assert "password was changed" in OUTBOX[-1]["subject"]
    assert _me(client, old_session).status_code == 401  # every old session ended
    assert client.post("/auth/reset-password", json={"token": token, "password": GOOD},
                       headers=_headers()).status_code == 400  # used
    assert _login(client, "reset-me@example.com", "first password here").status_code == 401
    assert _login(client, "reset-me@example.com", GOOD).status_code == 200


def test_only_the_newest_reset_link_works_and_links_expire(client, settings):
    _signup(client, "two-links@example.com", password="first password here")
    client.post("/auth/forgot-password", json={"email": "two-links@example.com"}, headers=_headers())
    older = _link_token("Reset your Hephaestus password")
    client.post("/auth/forgot-password", json={"email": "two-links@example.com"}, headers=_headers())
    assert client.post("/auth/reset-password", json={"token": older, "password": GOOD},
                       headers=_headers()).status_code == 400

    settings(password_reset_ttl_minutes=0)  # expires at once
    client.post("/auth/forgot-password", json={"email": "two-links@example.com"}, headers=_headers())
    expired = _link_token("Reset your Hephaestus password")
    assert client.post("/auth/reset-password", json={"token": expired, "password": GOOD},
                       headers=_headers()).status_code == 400


def test_forgot_password_is_rate_limited_per_email(client):
    codes = [client.post("/auth/forgot-password", json={"email": "flood@example.com"}, headers=_headers()).status_code
             for _ in range(4)]
    assert codes == [202, 202, 202, 429]


# ---------------------------------------------------------------- change password (I-22)

def test_change_password_needs_the_current_one_and_ends_other_sessions(client):
    first = _signup(client, "changer@example.com", password="first password here")
    other = _login(client, "changer@example.com", "first password here").json()["token"]
    wrong = client.post("/auth/change-password", json={"current_password": "nope", "new_password": GOOD},
                        headers=_headers(first))
    assert wrong.status_code == 400
    changed = client.post("/auth/change-password",
                          json={"current_password": "first password here", "new_password": GOOD},
                          headers=_headers(first))
    assert changed.status_code == 200
    assert _me(client, other).status_code == 401  # the other device is signed out
    assert _me(client, changed.json()["token"]).status_code == 200  # this one stays signed in
    assert "password was changed" in OUTBOX[-1]["subject"]


# ---------------------------------------------------------------- invitations (I-18, I-19)

def test_invitations_respect_the_domain_list_and_new_people_set_a_password(client, settings):
    owner = _signup(client, "invite-owner@example.com")
    ws = client.get("/workspaces", headers=_headers(owner)).json()[0]["id"]
    settings(allowed_email_domains="aavya.com")
    refused = client.post(f"/workspaces/{ws}/invitations", json={"email": "someone@gmail.com", "role": "viewer"},
                          headers=_headers(owner))
    assert refused.status_code == 422 and "not allowed" in refused.json()["detail"]

    invite = client.post(f"/workspaces/{ws}/invitations",
                         json={"email": "vaibhav.pathak+viewer@aavya.com", "role": "viewer"}, headers=_headers(owner))
    assert invite.status_code == 201, invite.text
    token = invite.json()["accept_url"].split("token=")[1]
    joined = client.post("/invitations/accept-new", json={"token": token, "name": "Viewer", "password": GOOD},
                         headers=_headers())
    assert joined.status_code == 201, joined.text
    session = joined.json()["token"]
    workspaces = client.get("/workspaces", headers=_headers(session)).json()
    assert [w["id"] for w in workspaces] == [ws]  # no personal workspace for invited people
    assert client.post("/invitations/accept-new", json={"token": token, "password": GOOD},
                       headers=_headers()).status_code == 410  # used


# ---------------------------------------------------------------- Hephaestus access (review finding H1)

def test_hephaestus_is_only_for_signed_in_builders(client, settings):
    owner = _signup(client, "heph-owner@example.com")
    ws = client.get("/workspaces", headers=_headers(owner)).json()[0]["id"]
    invite = client.post(f"/workspaces/{ws}/invitations", json={"email": "heph-viewer@example.com", "role": "viewer"},
                         headers=_headers(owner)).json()
    viewer = client.post("/invitations/accept-new", json={"token": invite["accept_url"].split("token=")[1],
                                                          "password": GOOD}, headers=_headers()).json()["token"]
    settings(auth_required=True)
    body = {"definition": {"nodes": []}}
    client.cookies.clear()  # anonymous: no login cookie left over from the calls above
    assert client.post("/hephaestus/validate", json=body, headers=_headers()).status_code == 401
    assert client.post("/hephaestus/validate", json=body, headers=_headers(viewer)).status_code == 403
    assert client.post("/hephaestus/validate", json=body, headers=_headers(owner)).status_code == 200
