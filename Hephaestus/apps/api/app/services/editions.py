"""Product modules, editions and the super-admin switchboard.

AgentForge is sold as separate products that share one codebase:

    agent_studio  - Agentic AI platform: build agents and workflows (canvas, hephaestus, node types, data setup)
    agentic_os    - Agentic OS: run, govern and observe a fleet of agents (usage and cost, quotas, retention)
    app_builder   - App builder: pages, entities and lifecycle apps (reserved; routes come later)

Shared pieces are always on: sign-in, workspaces and members, saved keys, files, audit log.
Running agents (runs, chat, tasks, webhooks, consent) is on when agent_studio OR agentic_os is on.

Two layers decide what exists:

1. Licensed modules - fixed at deploy time by AGENTFORGE_EDITION (a preset) or AGENTFORGE_MODULES (explicit list).
   Nothing outside this set can be switched on from the UI or the API.
2. Enabled modules - the super admin can switch licensed modules off and on again (stored in platform_settings).

A module that is not enabled is invisible: its API routes answer 404 and the web app hides its pages.
To change which routes belong to which module, edit ROUTE_RULES below.
"""

from __future__ import annotations

import re
import threading
import time
from dataclasses import dataclass
from typing import Any, Iterable

from sqlalchemy.orm import Session

from ..config import get_settings
from ..models import PlatformSettingRecord, UserRecord
from .common import ServiceError, now_utc


@dataclass(frozen=True)
class Module:
    key: str
    label: str
    description: str
    available: bool = True  # False = reserved for a later release (can be licensed, has no routes yet)


MODULES: dict[str, Module] = {
    "agent_studio": Module("agent_studio", "Agentic AI platform",
                           "Build agents and workflows: canvas editor, hephaestus, node types, integrations, company data."),
    "agentic_os": Module("agentic_os", "Agentic OS",
                         "Run and govern agents: usage and cost, quotas, retention and fleet controls."),
    "app_builder": Module("app_builder", "App builder",
                          "Build the screens people work in from pages and blocks, with agents inside."),
}

EDITIONS: dict[str, tuple[str, ...]] = {
    "full": ("agent_studio", "agentic_os", "app_builder"),
    "agent-platform": ("agent_studio",),
    "agentic-os": ("agentic_os",),
    "platform-and-os": ("agent_studio", "agentic_os"),
    "app-builder": ("app_builder",),
}

STUDIO = ("agent_studio",)
OS = ("agentic_os",)
APPS = ("app_builder",)
RUNTIME = ("agent_studio", "agentic_os")  # any of these turns running agents on

_READ = frozenset({"GET", "HEAD", "OPTIONS"})
_WRITE = frozenset({"POST", "PUT", "PATCH", "DELETE"})

# (methods or None for all, path regex without the /api prefix, modules - at least one must be enabled)
# First match wins. Paths that match nothing are shared and always on.
ROUTE_RULES: tuple[tuple[frozenset[str] | None, re.Pattern[str], tuple[str, ...]], ...] = tuple(
    (methods, re.compile(pattern), modules) for methods, pattern, modules in (
        # --- App builder (reserved prefix) ---
        (None, r"^/apps(/|$)", APPS),
        (None, r"^/app-block-types$", APPS),
        (None, r"^/workspaces/\d+/(apps|live-apps)(/|$)", APPS),
        (None, r"^/(workspaces/\d+/)?action-requests(/|$)", APPS),
        # --- Agentic OS: governance and fleet controls ---
        (None, r"^/usage(/|$)", OS),
        (None, r"^/workspaces/\d+/limits$", OS),
        (None, r"^/workspaces/\d+/retention$", OS),
        (None, r"^/admin/workspaces/\d+/limits$", OS),
        (None, r"^/graphs/\d+/runs/\d+/trace/export$", OS),
        (None, r"^/workspaces/\d+/(fleet|runs|pause-agents|resume-agents)$", OS),
        (None, r"^/graphs/\d+/(pause|resume)$", OS),
        (None, r"^/workspaces/\d+/registry$", OS),
        (None, r"^/graphs/\d+/card(/a2a)?$", OS),
        # --- Running agents: shared by both agent products ---
        (None, r"^/graphs/\d+/runs(/|$)", RUNTIME),
        (None, r"^/chat(/|$)", RUNTIME),
        (None, r"^/webhooks(/|$)", RUNTIME),
        (None, r"^/(workspaces/\d+/)?tasks(/|$)", RUNTIME),
        (None, r"^/workspaces/\d+/contact-preferences$", RUNTIME),
        (_READ, r"^/graphs(/\d+)?$", RUNTIME),          # list and open agents
        (_READ, r"^/graphs/\d+/triggers$", RUNTIME),
        # --- Agentic AI platform: building ---
        (None, r"^/graphs(/|$)", STUDIO),                # create, edit, publish, versions, memory admin
        (None, r"^/hephaestus(/|$)", STUDIO),
        (None, r"^/node-types(/|$)", STUDIO),
        (None, r"^/expressions(/|$)", STUDIO),
        (None, r"^/business-concepts$", STUDIO),
        (None, r"^/packs$", STUDIO),
        (None, r"^/integrations(/|$)", STUDIO),
        (None, r"^/(workspaces/\d+/)?data-sources(/|$)", STUDIO),
        (None, r"^/(workspaces/\d+/)?knowledge(/|$)", STUDIO),
        (None, r"^/workspaces/\d+/ontology(/|$)", STUDIO),
    )
)

# Never gated: health, docs, worker-only endpoints, the platform endpoints themselves.
_EXEMPT = re.compile(r"^/(health|docs|redoc|openapi\.json|internal|platform)(/|$)")


def _split(value: str) -> list[str]:
    return [part.strip().lower() for part in value.replace(";", ",").split(",") if part.strip()]


def licensed_modules() -> tuple[str, ...]:
    """What this deployment ships with. Unknown names fail loudly so a typo never ships the wrong product."""
    settings = get_settings()
    explicit = _split(settings.agentforge_modules)
    if explicit:
        unknown = [name for name in explicit if name not in MODULES]
        if unknown:
            raise ValueError(f"AGENTFORGE_MODULES has unknown modules: {', '.join(unknown)}. Known: {', '.join(MODULES)}")
        return tuple(dict.fromkeys(explicit))
    edition = settings.agentforge_edition.strip().lower() or "full"
    if edition not in EDITIONS:
        raise ValueError(f"AGENTFORGE_EDITION '{edition}' is unknown. Known: {', '.join(EDITIONS)}")
    return EDITIONS[edition]


def check_edition_settings() -> None:
    """Called at startup: refuse to run with a misspelled edition or module."""
    licensed_modules()


# --------------------------------------------------------------------------- #
# Enabled modules (licensed minus what the super admin switched off), cached briefly
# --------------------------------------------------------------------------- #

_DISABLED_KEY = "disabled_modules"
_CACHE_SECONDS = 5.0
_cache_lock = threading.Lock()
_cache: dict[str, Any] = {"at": 0.0, "disabled": frozenset()}


def _load_disabled(db: Session) -> frozenset[str]:
    record = db.get(PlatformSettingRecord, _DISABLED_KEY)
    value = record.value if record and isinstance(record.value, list) else []
    return frozenset(str(v) for v in value)


def disabled_modules(db: Session) -> frozenset[str]:
    with _cache_lock:
        if time.monotonic() - _cache["at"] < _CACHE_SECONDS:
            return _cache["disabled"]
    disabled = _load_disabled(db)
    with _cache_lock:
        _cache.update(at=time.monotonic(), disabled=disabled)
    return disabled


def invalidate_cache() -> None:
    with _cache_lock:
        _cache["at"] = 0.0


def enabled_modules(db: Session) -> tuple[str, ...]:
    off = disabled_modules(db)
    return tuple(m for m in licensed_modules() if m not in off)


def required_modules(method: str, path: str) -> tuple[str, ...] | None:
    """Modules one of which must be enabled for this request, or None if the route is shared."""
    if path.startswith("/api/"):
        path = path[4:]
    path = path.rstrip("/") or "/"
    if _EXEMPT.match(path):
        return None
    method = method.upper()
    for methods, pattern, modules in ROUTE_RULES:
        if (methods is None or method in methods) and pattern.match(path):
            return modules
    return None


def is_allowed(enabled: Iterable[str], method: str, path: str) -> bool:
    needed = required_modules(method, path)
    return needed is None or any(module in set(enabled) for module in needed)


# --------------------------------------------------------------------------- #
# Super admin
# --------------------------------------------------------------------------- #

def is_superadmin(user: UserRecord | None) -> bool:
    """Super admins are named at deploy time (AGENTFORGE_SUPERADMIN_EMAILS), never granted from the UI."""
    if user is None or not user.is_active:
        return False
    return user.email.strip().lower() in set(_split(get_settings().agentforge_superadmin_emails))


def require_superadmin(user: UserRecord | None) -> UserRecord:
    if not is_superadmin(user):
        raise ServiceError("Only a platform super admin can do this.", 403)
    return user  # type: ignore[return-value]


def module_view(db: Session) -> dict[str, Any]:
    licensed = licensed_modules()
    enabled = set(enabled_modules(db))
    return {
        "edition": get_settings().agentforge_edition.strip().lower() or "full",
        "modules": [
            {"key": key, "label": MODULES[key].label, "description": MODULES[key].description,
             "available": MODULES[key].available, "enabled": key in enabled}
            for key in licensed
        ],
    }


def set_enabled_modules(db: Session, user: UserRecord, enabled: list[str]) -> dict[str, Any]:
    require_superadmin(user)
    licensed = licensed_modules()
    wanted = [str(m).strip().lower() for m in enabled]
    outside = [m for m in wanted if m not in licensed]
    if outside:
        raise ServiceError(f"Not part of this deployment's licence: {', '.join(outside)}.", 422)
    disabled = sorted(m for m in licensed if m not in wanted)
    record = db.get(PlatformSettingRecord, _DISABLED_KEY)
    if record is None:
        record = PlatformSettingRecord(key=_DISABLED_KEY, value=disabled, updated_by=user.id)
        db.add(record)
    else:
        record.value = disabled
        record.updated_by = user.id
        record.updated_at = now_utc()
    db.commit()
    invalidate_cache()
    return module_view(db)
