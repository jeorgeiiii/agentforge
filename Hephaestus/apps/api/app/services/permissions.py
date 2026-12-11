"""Permission catalog and the single `can()` check (PRD I-01, I-02).

Every action has a key `module.feature.action`. A workspace's roles are data: a matrix of role -> keys, stored on the
workspace (None = the defaults below). Owners hold every key and their column cannot be edited, so a workspace can
never lock itself out. Keys marked `locked` stay owner-only.

All checks go through `can()` / `require()`, so a policy engine (Casbin, Cerbos, OpenFGA) can replace this later.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from sqlalchemy.orm import Session

from ..models import WorkspaceRecord
from .common import Forbidden, ServiceError


@dataclass(frozen=True)
class Permission:
    key: str
    label: str
    defaults: tuple[str, ...] = ()  # roles besides owner that hold it by default
    locked: bool = False            # owner-only, not editable


V, E, X = "viewer", "editor", "executive"

CATALOG: tuple[Permission, ...] = (
    # Build (Agentic AI platform)
    Permission("build.agents.view", "See agents and workflows", (V, E)),
    Permission("build.agents.create", "Create agents and workflows", (E,)),
    Permission("build.agents.edit", "Edit and run agents shared with them", (E,)),
    Permission("build.agents.publish", "Publish their own agents", (E,)),
    Permission("build.data.view", "See company databases", (V, E)),
    Permission("build.data.write", "Change rows and run governed writes", (E,)),
    Permission("build.data.manage", "Connect and configure databases"),
    Permission("build.knowledge.view", "See knowledge bases and ask them questions", (V, E)),
    Permission("build.knowledge.edit", "Write pages and add documents to knowledge bases", (E,)),
    Permission("build.knowledge.review", "Approve knowledge pages so agents can use them"),
    Permission("build.ontology.view", "See the business model: object types, links and where they live", (V, E)),
    # locked: mappings may hold SQL expressions and row filters, which only owners write
    Permission("build.ontology.edit", "Change and publish the business model", locked=True),
    Permission("build.credentials.view", "See saved keys (never the secret)", (V, E)),
    Permission("build.credentials.manage", "Add and change saved keys", (E,)),
    Permission("build.files.view", "See files", (V, E)),
    Permission("build.files.manage", "Upload and delete files", (E,)),
    # Operate (Agentic OS)
    Permission("operate.runs.view", "See runs across agents", (V, E)),
    Permission("operate.fleet.view", "See the fleet", (V, E)),
    Permission("operate.registry.view", "See the agent registry", (V, E)),
    Permission("operate.fleet.pause", "Pause and resume agents (kill switch)"),
    Permission("operate.tasks.view", "See the inbox and tasks", (V, E)),
    Permission("operate.tasks.manage", "Create and update tasks", (E,)),
    Permission("operate.usage.view", "See usage, cost and limits", (V, E)),
    Permission("operate.audit.view", "See the audit log"),
    Permission("operate.policies.view", "See data-keeping policies", (V, E)),
    Permission("operate.policies.manage", "Change data-keeping policies"),
    # Apps (App builder)
    Permission("apps.apps.view", "Open published apps", (V, E)),
    Permission("apps.apps.build", "Create apps and edit drafts", (E,)),
    Permission("apps.apps.publish", "Publish apps they own", (E,)),
    Permission("apps.agents.run", "Run published agents from inside apps", (V, E)),
    Permission("apps.actions.run", "Run business actions (close a referral, add a note …) from inside apps", (V, E)),
    Permission("apps.actions.approve", "Approve or reject actions that need an approver"),
    # Admin
    Permission("admin.dashboard.view", "See the executive dashboard", (X,)),
    Permission("admin.members.manage", "Invite, remove and change members", locked=True),
    Permission("admin.roles.manage", "Change this permission matrix", locked=True),
    Permission("admin.workspace.manage", "Rename, transfer or delete the workspace", locked=True),
    Permission("admin.sso.manage", "Configure single sign-on", locked=True),
)
BY_KEY = {p.key: p for p in CATALOG}

ROLE_LABELS = {"owner": "Owner", "editor": "Editor", "viewer": "Viewer", "executive": "Executive viewer"}
EDITABLE_ROLES = ("editor", "viewer", "executive")


def default_matrix() -> dict[str, list[str]]:
    return {role: [p.key for p in CATALOG if role in p.defaults] for role in EDITABLE_ROLES}


def matrix_for(workspace: WorkspaceRecord | None) -> dict[str, list[str]]:
    stored = (workspace.role_permissions if workspace is not None else None) or {}
    base = default_matrix()
    for role in EDITABLE_ROLES:
        if isinstance(stored.get(role), list):
            base[role] = [k for k in stored[role] if k in BY_KEY and not BY_KEY[k].locked]
    base["owner"] = [p.key for p in CATALOG]
    return base


def role_has(workspace: WorkspaceRecord | None, role: str | None, key: str) -> bool:
    if key not in BY_KEY:
        raise KeyError(f"Unknown permission key {key!r}")  # a typo must fail loudly in tests
    if role is None:
        return False
    if role == "owner":
        return True
    return key in matrix_for(workspace).get(role, [])


def can(db: Session, user_id: int | None, workspace_id: int | None, key: str, *, enforce_mfa: bool = True) -> bool:
    """Does this person hold `key` in the workspace? Non-members hold nothing."""
    from .authz import get_user_role_in_workspace  # avoid an import cycle

    if workspace_id is None:
        return False
    role = get_user_role_in_workspace(db, user_id, workspace_id, enforce_mfa=enforce_mfa)
    return role_has(db.get(WorkspaceRecord, workspace_id), role, key)


def require(db: Session, user_id: int | None, workspace_id: int, key: str) -> None:
    if not can(db, user_id, workspace_id, key):
        raise Forbidden(f"You don't have permission to: {BY_KEY[key].label.lower()}.")


def permissions_of(db: Session, user_id: int | None, workspace_id: int) -> list[str]:
    from .authz import get_user_role_in_workspace

    role = get_user_role_in_workspace(db, user_id, workspace_id)
    workspace = db.get(WorkspaceRecord, workspace_id)
    return [p.key for p in CATALOG if role_has(workspace, role, p.key)]


def matrix_view(db: Session, user_id: int | None, workspace_id: int) -> dict[str, Any]:
    from .authz import get_user_role_in_workspace

    role = get_user_role_in_workspace(db, user_id, workspace_id)
    if role is None:
        raise Forbidden("You are not a member of this workspace.")
    workspace = db.get(WorkspaceRecord, workspace_id)
    return {
        "catalog": [{"key": p.key, "label": p.label, "module": p.key.split(".")[0], "locked": p.locked} for p in CATALOG],
        "roles": [{"id": r, "label": ROLE_LABELS[r], "editable": r in EDITABLE_ROLES} for r in ROLE_LABELS],
        "matrix": matrix_for(workspace),
        "defaults": {**default_matrix(), "owner": [p.key for p in CATALOG]},
        "my_role": role,
        "my_permissions": [p.key for p in CATALOG if role_has(workspace, role, p.key)],
    }


def save_matrix(db: Session, user_id: int | None, workspace_id: int, matrix: dict[str, list[str]]) -> dict[str, Any]:
    require(db, user_id, workspace_id, "admin.roles.manage")
    clean: dict[str, list[str]] = {}
    for role, keys in matrix.items():
        if role == "owner":
            continue  # owners always hold everything
        if role not in EDITABLE_ROLES:
            raise ServiceError(f"Unknown role {role!r}.", 422)
        unknown = [k for k in keys if k not in BY_KEY]
        if unknown:
            raise ServiceError(f"Unknown permission keys: {', '.join(unknown)}.", 422)
        locked = [k for k in keys if BY_KEY[k].locked]
        if locked:
            raise ServiceError(f"Only owners can hold: {', '.join(locked)}.", 422)
        clean[role] = sorted(set(keys), key=list(BY_KEY).index)
    workspace = db.get(WorkspaceRecord, workspace_id)
    workspace.role_permissions = {**(workspace.role_permissions or {}), **clean}
    db.commit()
    return matrix_view(db, user_id, workspace_id)
