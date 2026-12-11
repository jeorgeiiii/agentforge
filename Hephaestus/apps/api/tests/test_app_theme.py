"""App themes and the app logo (App builder slice 3, task 1)."""
import pytest

from app.db import SessionLocal
from app.models import AppRecord
from tests.test_api import _headers
from tests.test_apps import _new_app, _team, _text_page

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 200
GOOD = {"primary": "#0F766E", "mode": "dark", "corners": "round", "density": "compact"}


def _upload(client, token, ws, data=PNG, name="logo.png", mime="image/png"):
    r = client.post("/files", files={"file": (name, data, mime)}, data={"workspace_id": str(ws)}, headers=_headers(token))
    assert r.status_code == 201, r.text
    return r.json()["id"]


def _theme(client, token, app_id, theme):
    return client.put(f"/apps/{app_id}", json={"theme": theme}, headers=_headers(token))


def test_valid_theme_round_trips(client):
    ws, owner, _ = _team(client, "th-ok")
    app = _new_app(client, owner, ws)
    logo = _upload(client, owner, ws)
    r = _theme(client, owner, app["id"], {**GOOD, "logo_file_id": logo})
    assert r.status_code == 200, r.text
    assert client.get(f"/apps/{app['id']}", headers=_headers(owner)).json()["theme"] == {**GOOD, "logo_file_id": logo}
    assert _theme(client, owner, app["id"], None).status_code == 200  # back to the Aavya theme


@pytest.mark.parametrize("theme", [
    {"primary": "red"}, {"primary": "#12345"}, {"primary": "#123456; background:url(x)"}, {"mode": "neon"},
    {"corners": "blob"}, {"density": 3}, {"css": "body{display:none}"}, {"logo_file_id": "not-a-file"}, "dark",
])
def test_bad_themes_are_refused(client, theme):
    ws, owner, _ = _team(client, f"th-bad{abs(hash(str(theme))) % 10**6}")
    app = _new_app(client, owner, ws)
    assert _theme(client, owner, app["id"], theme).status_code == 422


def test_logo_must_be_a_small_png_or_jpeg_of_this_workspace(client):
    ws, owner, _ = _team(client, "th-logo")
    app = _new_app(client, owner, ws)
    pdf = _upload(client, owner, ws, b"%PDF-1.4\n" + b"x" * 100, "a.pdf", "application/pdf")
    assert _theme(client, owner, app["id"], {"logo_file_id": pdf}).status_code == 422
    big = _upload(client, owner, ws, PNG + b"\x00" * 1_100_000, "big.png")
    assert _theme(client, owner, app["id"], {"logo_file_id": big}).status_code == 422
    ws2, owner2, _ = _team(client, "th-logo2")
    theirs = _upload(client, owner2, ws2)
    assert _theme(client, owner, app["id"], {"logo_file_id": theirs}).status_code == 422


def test_stored_bad_theme_is_normalised_on_read(client):
    ws, owner, _ = _team(client, "th-norm")
    app = _new_app(client, owner, ws)
    with SessionLocal() as db:
        db.get(AppRecord, app["id"]).theme = {"primary": "#0F766E", "mode": "neon", "css": "x", "density": "compact"}
        db.commit()
    theme = client.get(f"/apps/{app['id']}", headers=_headers(owner)).json()["theme"]
    assert theme == {"primary": "#0F766E", "density": "compact"}


def _published_with_logo(client, prefix):
    ws, owner, people = _team(client, prefix, "viewer")
    app = _new_app(client, owner, ws)
    assert client.put(f"/apps/{app['id']}", json={"definition": _text_page("hi")}, headers=_headers(owner)).status_code == 200
    logo = _upload(client, owner, ws)
    assert _theme(client, owner, app["id"], {"logo_file_id": logo}).status_code == 200
    assert client.post(f"/apps/{app['id']}/publish", json={}, headers=_headers(owner)).status_code == 200
    return ws, owner, people["viewer"][0], app, logo


def test_logo_served_to_viewers_of_live_only(client):
    ws, owner, viewer, app, _ = _published_with_logo(client, "th-serve")
    r = client.get(f"/apps/{app['id']}/logo?version=live", headers=_headers(viewer))
    assert r.status_code == 200 and r.content == PNG and r.headers["content-type"] == "image/png"
    assert r.headers["content-security-policy"] == "default-src 'none'"
    assert r.headers["x-content-type-options"] == "nosniff"
    assert client.get(f"/apps/{app['id']}/logo?version=draft", headers=_headers(viewer)).status_code in (403, 404)
    assert client.get(f"/apps/{app['id']}/logo?version=draft", headers=_headers(owner)).status_code == 200
    _, outsider, _ = _team(client, "th-out")
    assert client.get(f"/apps/{app['id']}/logo?version=live", headers=_headers(outsider)).status_code in (403, 404)


def test_logo_gone(client):
    ws, owner, viewer, app, logo = _published_with_logo(client, "th-gone")
    assert client.delete(f"/files/{logo}", headers=_headers(owner)).status_code == 204
    assert client.get(f"/apps/{app['id']}/logo?version=live", headers=_headers(viewer)).status_code == 404
    assert client.get(f"/apps/{app['id']}", headers=_headers(owner)).status_code == 200


def test_publish_and_rollback_carry_the_theme(client):
    ws, owner, _ = _team(client, "th-ver")
    app = _new_app(client, owner, ws)
    client.put(f"/apps/{app['id']}", json={"definition": _text_page("hi")}, headers=_headers(owner))
    _theme(client, owner, app["id"], GOOD)
    assert client.post(f"/apps/{app['id']}/publish", json={}, headers=_headers(owner)).status_code == 200
    _theme(client, owner, app["id"], {"primary": "#B91C1C"})
    r = client.post(f"/apps/{app['id']}/rollback/1", headers=_headers(owner))
    assert r.status_code == 200, r.text
    assert client.get(f"/apps/{app['id']}", headers=_headers(owner)).json()["theme"] == GOOD
    live = client.get(f"/workspaces/{ws}/live-apps/front-desk", headers=_headers(owner)).json()
    assert live["theme"] == GOOD


# --- final review fixes ---------------------------------------------------------------------------------------

def test_logo_must_be_a_file_the_saver_may_read(client):
    ws, owner, people = _team(client, "th-read", "editor")
    editor = people["editor"][0]
    app = _new_app(client, owner, ws)
    hidden = _upload(client, owner, ws)
    with SessionLocal() as db:
        from app.models import FileRecord
        db.get(FileRecord, hidden).run_id = 123  # produced by a run: not a logo
        db.commit()
    assert _theme(client, owner, app["id"], {"logo_file_id": hidden}).status_code == 422
    other = _upload(client, owner, ws)
    matrix = client.get(f"/workspaces/{ws}/permissions", headers=_headers(owner)).json()["matrix"]
    matrix["editor"] = [k for k in matrix["editor"] if k != "build.files.view"]
    client.put(f"/workspaces/{ws}/permissions", json={"matrix": matrix}, headers=_headers(owner))
    client.put(f"/apps/{app['id']}/sharing", json={"visibility": "workspace", "shares": []}, headers=_headers(owner))
    r = client.put(f"/apps/{app['id']}", json={"theme": {"logo_file_id": other}}, headers=_headers(editor))
    assert r.status_code in (403, 404, 422)  # an editor who can't see Files can't pick (or guess) a logo


def test_stale_logo_is_dropped_when_the_theme_is_saved_again(client):
    ws, owner, _ = _team(client, "th-stale")
    app = _new_app(client, owner, ws)
    logo = _upload(client, owner, ws)
    assert _theme(client, owner, app["id"], {**GOOD, "logo_file_id": logo}).status_code == 200
    assert client.delete(f"/files/{logo}", headers=_headers(owner)).status_code == 204
    r = _theme(client, owner, app["id"], {**GOOD, "primary": "#B91C1C", "logo_file_id": logo})
    assert r.status_code == 200, r.text
    assert r.json()["theme"] == {**GOOD, "primary": "#B91C1C"}  # the deleted logo is gone, the rest is kept
