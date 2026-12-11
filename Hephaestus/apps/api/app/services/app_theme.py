"""App themes (App builder slice 3, A-06): a few validated settings, never CSS.

    {"primary": "#RRGGBB", "mode": "light"|"dark"|"system", "corners": "sharp"|"default"|"round",
     "density": "comfortable"|"compact", "logo_file_id": "<file id>"|null}

The browser turns these into Material 3 colour variables for the app's own area (lib/app-theme.ts). Nothing here is
ever pasted into CSS or HTML, so a theme can't carry code. Missing keys mean the Aavya defaults; an empty theme is the
Aavya theme. Saves are strict (422); stored themes are normalised when read (older data may hold anything).
"""

from __future__ import annotations

import re
from typing import Any

from fastapi import Response
from sqlalchemy.orm import Session

from ..models import FileRecord
from .common import NotFound, ServiceError

DEFAULT_THEME: dict[str, Any] = {"primary": "#4F46E5", "mode": None, "corners": "default", "density": "comfortable",
                                 "logo_file_id": None}
HEX = re.compile(r"^#[0-9A-Fa-f]{6}$")
CHOICES = {"mode": ("light", "dark", "system"), "corners": ("sharp", "default", "round"),
           "density": ("comfortable", "compact")}
LOGO_TYPES = ("image/png", "image/jpeg")
LOGO_MAX = 1_000_000


def _valid(key: str, value: Any) -> bool:
    if key == "primary":
        return isinstance(value, str) and bool(HEX.fullmatch(value))
    if key in CHOICES:
        return value in CHOICES[key]
    if key == "logo_file_id":
        return isinstance(value, str) and 0 < len(value) <= 36
    return False


def normalise_theme(theme: Any) -> dict[str, Any] | None:
    """Only valid keys with valid values (for reads)."""
    if not isinstance(theme, dict):
        return None
    clean = {k: v for k, v in theme.items() if k in DEFAULT_THEME and v is not None and _valid(k, v)}
    return clean or None


def validate_theme(db: Session, workspace_id: int, theme: Any, *, user_id: int | None = None,
                   previous: Any = None) -> dict[str, Any] | None:
    """For saves: refuses anything that isn't a known key with a valid value; checks the logo file."""
    if theme is None or theme == {}:
        return None
    if not isinstance(theme, dict):
        raise ServiceError("The theme must be a set of settings.", 422)
    unknown = sorted(set(theme) - set(DEFAULT_THEME))
    if unknown:
        raise ServiceError(f"Unknown theme setting '{unknown[0]}'. Use: {', '.join(DEFAULT_THEME)}.", 422)
    clean: dict[str, Any] = {}
    for key, value in theme.items():
        if value is None:
            continue
        if not _valid(key, value):
            hint = ("a colour like #4F46E5" if key == "primary" else
                    f"one of {', '.join(CHOICES[key])}" if key in CHOICES else "a file from Files")
            raise ServiceError(f"Theme '{key}' must be {hint}.", 422)
        clean[key] = value
    if clean.get("logo_file_id"):
        from .files import get_file

        record = db.get(FileRecord, clean["logo_file_id"])
        if record is None and isinstance(previous, dict) and previous.get("logo_file_id") == clean["logo_file_id"]:
            del clean["logo_file_id"]  # the logo was deleted since: drop it, keep the rest of the theme
            return clean or None
        try:  # the person saving must be able to see the file in Files (never a knowledge original)
            record = get_file(db, user_id, clean["logo_file_id"])
        except ServiceError as error:
            raise ServiceError("The logo must be a file in this workspace's Files that you can see.", 422) from error
        if record.workspace_id != workspace_id or record.status != "ready" or record.run_id is not None:
            raise ServiceError("The logo must be an image uploaded to this workspace's Files.", 422)
        if record.mime not in LOGO_TYPES:
            raise ServiceError("The logo must be a PNG or JPEG image.", 422)
        if record.size > LOGO_MAX:
            raise ServiceError("The logo must be 1 MB or smaller.", 422)
    return clean or None


def logo_response(db: Session, user_id: int | None, app_id: int, version: str) -> Response:
    """The app's logo for whoever may open that version of the app (live: viewers; draft: editors)."""
    from .apps import _visible, version_theme
    from .files import read_file_bytes

    if version not in ("live", "draft"):
        raise ServiceError("version must be live or draft.", 422)
    app, _ = _visible(db, user_id, app_id, "edit" if version == "draft" else "view")
    theme = normalise_theme(version_theme(db, app, version)) or {}
    from .files import _is_knowledge_original

    record = db.get(FileRecord, theme["logo_file_id"]) if theme.get("logo_file_id") else None
    if (record is None or record.workspace_id != app.workspace_id or record.mime not in LOGO_TYPES
            or record.run_id is not None or _is_knowledge_original(db, record.id)):
        raise NotFound("This app has no logo.")
    return Response(read_file_bytes(record), media_type=record.mime,
                    headers={"Content-Security-Policy": "default-src 'none'", "X-Content-Type-Options": "nosniff",
                             "Cache-Control": "private, no-cache"})
