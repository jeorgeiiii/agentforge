"""Platform gap 7: two-step sign-in with an authenticator app (TOTP) and recovery codes."""
import time

from app.services import mfa

from .test_api import _headers, _signup

PASSWORD = "correct-horse"


def _turn_on(client, email):
    token = _signup(client, email)
    setup = client.post("/auth/mfa/setup", headers=_headers(token))
    assert setup.status_code == 200, setup.text
    secret = setup.json()["secret"]
    assert setup.json()["otpauth_uri"].startswith("otpauth://totp/Hephaestus:") and f"secret={secret}" in setup.json()["otpauth_uri"]
    wrong = client.post("/auth/mfa/enable", headers=_headers(token), json={"code": "000000"})
    assert wrong.status_code == 400
    enabled = client.post("/auth/mfa/enable", headers=_headers(token), json={"code": mfa.code_at(secret)})
    assert enabled.status_code == 200, enabled.text
    return token, secret, enabled.json()["recovery_codes"]


def _password_step(client, email):
    r = client.post("/auth/login", headers=_headers(), json={"email": email, "password": PASSWORD})
    assert r.status_code == 200, r.text
    return r.json()


def test_the_password_alone_gives_no_session_when_two_step_is_on(client):
    _, secret, codes = _turn_on(client, "mfa1@mfa.test")
    assert len(codes) == 10
    first = _password_step(client, "mfa1@mfa.test")
    assert first["mfa_required"] is True and first["token"] is None and first["user"] is None
    bad = client.post("/auth/login/mfa", headers=_headers(), json={"mfa_token": first["mfa_token"], "code": "123456"})
    assert bad.status_code == 401
    # the code used to switch MFA on can't be replayed; the next 30-second code works
    replay = client.post("/auth/login/mfa", headers=_headers(), json={"mfa_token": first["mfa_token"], "code": mfa.code_at(secret)})
    assert replay.status_code == 401
    ok = client.post("/auth/login/mfa", headers=_headers(),
                     json={"mfa_token": first["mfa_token"], "code": mfa.code_at(secret, time.time() + 30)})
    assert ok.status_code == 200 and ok.json()["token"] and ok.json()["user"]["mfa_enabled_at"]


def test_recovery_codes_work_once(client):
    _, _, codes = _turn_on(client, "mfa2@mfa.test")
    first = _password_step(client, "mfa2@mfa.test")
    assert client.post("/auth/login/mfa", headers=_headers(), json={"mfa_token": first["mfa_token"], "code": codes[0]}).status_code == 200
    again = _password_step(client, "mfa2@mfa.test")
    assert client.post("/auth/login/mfa", headers=_headers(), json={"mfa_token": again["mfa_token"], "code": codes[0]}).status_code == 401


def test_step_tokens_expire_and_cannot_be_forged(client, monkeypatch):
    _turn_on(client, "mfa3@mfa.test")
    first = _password_step(client, "mfa3@mfa.test")
    assert client.post("/auth/login/mfa", headers=_headers(), json={"mfa_token": "forged", "code": "123456"}).status_code == 401
    real_time = time.time
    monkeypatch.setattr(mfa.time, "time", lambda: real_time() + mfa.MFA_TOKEN_SECONDS + 5)
    assert client.post("/auth/login/mfa", headers=_headers(), json={"mfa_token": first["mfa_token"], "code": "123456"}).status_code == 401


def test_turning_it_off_needs_the_password_and_a_code(client):
    token, secret, codes = _turn_on(client, "mfa4@mfa.test")
    assert client.post("/auth/mfa/disable", headers=_headers(token), json={"password": "wrong", "code": codes[1]}).status_code == 400
    assert client.post("/auth/mfa/disable", headers=_headers(token), json={"password": PASSWORD, "code": "000000"}).status_code == 400
    assert client.post("/auth/mfa/disable", headers=_headers(token), json={"password": PASSWORD, "code": codes[1]}).status_code == 204
    back = client.post("/auth/login", headers=_headers(), json={"email": "mfa4@mfa.test", "password": PASSWORD})
    assert back.json()["token"] and back.json()["mfa_required"] is False


def test_totp_matches_the_rfc_6238_reference():
    # RFC 6238 test vector (SHA1): secret "12345678901234567890", T=59 -> 94287082 (8 digits) -> 287082 (6 digits)
    import base64
    secret = base64.b32encode(b"12345678901234567890").decode()
    assert mfa.code_at(secret, 59) == "287082"
    assert mfa.code_at(secret, 1111111109) == "081804"


def test_a_workspace_can_require_two_step_sign_in(client):
    owner, _, _ = _turn_on(client, "req-owner@mfa.test")
    workspace_id = client.get("/workspaces", headers=_headers(owner)).json()[0]["id"]
    member = _signup(client, "req-member@mfa.test")
    added = client.post(f"/workspaces/{workspace_id}/members", headers=_headers(owner),
                        json={"email": "req-member@mfa.test", "role": "editor"})
    assert added.status_code == 201, added.text
    assert client.get(f"/workspaces/{workspace_id}/members", headers=_headers(member)).status_code == 200

    # an admin without two-step sign-in can't switch it on (they would lock themselves out)
    plain_owner = _signup(client, "req-plain@mfa.test")
    plain_ws = client.get("/workspaces", headers=_headers(plain_owner)).json()[0]["id"]
    refused = client.patch(f"/workspaces/{plain_ws}", headers=_headers(plain_owner), json={"require_mfa": True})
    assert refused.status_code == 422 and "your own account first" in refused.text

    on = client.patch(f"/workspaces/{workspace_id}", headers=_headers(owner), json={"require_mfa": True})
    assert on.status_code == 200 and on.json()["require_mfa"] is True
    blocked = client.get(f"/workspaces/{workspace_id}/members", headers=_headers(member))
    assert blocked.status_code == 403 and "requires two-step sign-in" in blocked.text
    listed = client.get("/workspaces", headers=_headers(member)).json()   # still listed, so the app can explain
    assert any(w["id"] == workspace_id and w["require_mfa"] for w in listed)
    assert client.get(f"/workspaces/{workspace_id}/members", headers=_headers(owner)).status_code == 200

    # the member turns two-step on -> allowed again
    setup = client.post("/auth/mfa/setup", headers=_headers(member)).json()
    assert client.post("/auth/mfa/enable", headers=_headers(member), json={"code": mfa.code_at(setup["secret"])}).status_code == 200
    assert client.get(f"/workspaces/{workspace_id}/members", headers=_headers(member)).status_code == 200

    off = client.patch(f"/workspaces/{workspace_id}", headers=_headers(owner), json={"require_mfa": False})
    assert off.status_code == 200 and off.json()["require_mfa"] is False
