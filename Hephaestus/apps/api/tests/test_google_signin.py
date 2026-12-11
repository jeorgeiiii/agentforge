"""The one-click Google sign-in covers exactly what the Gmail, Google Drive and Google Sheets blocks need."""

import agentforge_core  # noqa: F401 - registers the integrations
from agentforge_core.connectors import get_connector

from app.services.credentials import OAUTH_PRESETS


def test_google_preset_has_every_scope_the_google_blocks_use_and_nothing_more():
    preset = OAUTH_PRESETS["google_workspace"]
    assert preset["provider"] == "google"
    needed = {s for cid in ("gmail", "google_drive", "google_sheets") for s in get_connector(cid).oauth_scopes}
    assert set(preset["scopes"]) - {"openid", "email"} == needed
