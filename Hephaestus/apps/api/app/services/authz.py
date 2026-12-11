"""Cluster 2 - Authorization & tenancy (Postgres)."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..config import get_settings
from ..models import AppRecord, AppShareRecord, GraphRecord, GraphShareRecord, MembershipRecord, UserRecord, WorkspaceRecord
from .common import Conflict, Forbidden, NotFound, ServiceError

ROLES = ("viewer", "editor", "owner")
_RANK = {role: i for i, role in enumerate(ROLES)}
# The executive viewer sees only the executive dashboard, so it ranks below viewer in role_at_least().
ASSIGNABLE_ROLES = ("executive", *ROLES)


def _check_role(role: str) -> str:
    if role not in ASSIGNABLE_ROLES:
        raise ServiceError(f"Role must be one of {list(ASSIGNABLE_ROLES)}.", 422)
    return role


def role_at_least(role: str | None, required: str) -> bool:
    return role is not None and _RANK.get(role, -1) >= _RANK[required]


def create_workspace(db: Session, owner: UserRecord, name: str, *, commit: bool = True) -> WorkspaceRecord:
    """Insert a workspace and make the creator its Owner."""
    workspace = WorkspaceRecord(name=name.strip()[:200] or "Workspace")
    db.add(workspace)
    db.flush()
    db.add(MembershipRecord(workspace_id=workspace.id, user_id=owner.id, role="owner"))
    if commit:
        db.commit()
        db.refresh(workspace)
    return workspace


MFA_REQUIRED = ("This workspace requires two-step sign-in. Turn it on in Account > Security, then try again.")


def get_user_role_in_workspace(db: Session, user_id: int | None, workspace_id: int, *,
                               enforce_mfa: bool = True) -> str | None:
    """The user's role in a workspace, or None if they are not a member.

    When the workspace requires two-step sign-in, a member without it is refused (Forbidden) - for the person
    acting. Checks about SOMEONE ELSE (a share recipient, a new owner) pass enforce_mfa=False."""
    if user_id is None:
        return None
    row = db.execute(
        select(MembershipRecord.role, WorkspaceRecord.require_mfa, UserRecord.mfa_enabled_at)
        .join(WorkspaceRecord, WorkspaceRecord.id == MembershipRecord.workspace_id)
        .join(UserRecord, UserRecord.id == MembershipRecord.user_id)
        .where(MembershipRecord.workspace_id == workspace_id, MembershipRecord.user_id == user_id,
               WorkspaceRecord.deleted_at.is_(None))  # a deleted workspace grants no access
    ).first()
    if row is None:
        return None
    role, require_mfa, mfa_enabled_at = row
    if enforce_mfa and require_mfa and mfa_enabled_at is None:
        raise Forbidden(MFA_REQUIRED)
    return role


def require_role(db: Session, user_id: int | None, workspace_id: int, required: str) -> str:
    role = get_user_role_in_workspace(db, user_id, workspace_id)
    if not role_at_least(role, required):
        raise Forbidden(f"This action needs the '{required}' role in the workspace.")
    return role  # type: ignore[return-value]


def _require_members(db: Session, user_id: int | None, workspace_id: int) -> None:
    from .permissions import require

    require(db, user_id, workspace_id, "admin.members.manage")


def _count_owners(db: Session, workspace_id: int) -> int:
    return len(db.scalars(
        select(MembershipRecord.id).where(MembershipRecord.workspace_id == workspace_id, MembershipRecord.role == "owner")
    ).all())


def add_member_to_workspace(db: Session, acting_user_id: int, workspace_id: int, user_id: int, role: str) -> MembershipRecord:
    """Link a user to a workspace with a role (owners only)."""
    _require_members(db, acting_user_id, workspace_id)
    _check_role(role)
    if db.get(UserRecord, user_id) is None:
        raise NotFound("User not found.")
    membership = MembershipRecord(workspace_id=workspace_id, user_id=user_id, role=role)
    db.add(membership)
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise Conflict("That user is already a member of this workspace.") from error
    db.refresh(membership)
    return membership


def _membership(db: Session, workspace_id: int, user_id: int) -> MembershipRecord:
    membership = db.scalar(
        select(MembershipRecord).where(MembershipRecord.workspace_id == workspace_id, MembershipRecord.user_id == user_id)
    )
    if membership is None:
        raise NotFound("Membership not found.")
    return membership


def remove_member_from_workspace(db: Session, acting_user_id: int, workspace_id: int, user_id: int) -> None:
    """Delete the membership; members may remove themselves, owners may remove anyone."""
    if acting_user_id != user_id:
        _require_members(db, acting_user_id, workspace_id)
    membership = _membership(db, workspace_id, user_id)
    if membership.role == "owner" and _count_owners(db, workspace_id) <= 1:
        raise ServiceError("A workspace must keep at least one owner.", 409)
    db.delete(membership)
    db.commit()


def change_member_role(db: Session, acting_user_id: int, workspace_id: int, user_id: int, role: str) -> MembershipRecord:
    _require_members(db, acting_user_id, workspace_id)
    _check_role(role)
    membership = _membership(db, workspace_id, user_id)
    if membership.role == "owner" and role != "owner" and _count_owners(db, workspace_id) <= 1:
        raise ServiceError("A workspace must keep at least one owner.", 409)
    membership.role = role
    db.commit()
    db.refresh(membership)
    return membership


# --------------------------------------------------------------------------- #
# Ownership and visibility (PRD V-01 to V-08)
#
#   manage = the item's owner, a super admin who is a member, or (for items with no owner yet) a workspace owner:
#            share, change visibility, publish, delete, restore, transfer.
#   edit   = visibility "workspace" or an Edit share, and the role holds build.agents.edit.
#   view   = visibility "workspace", any share, or a workspace owner (governance: fleet and kill switch).
# --------------------------------------------------------------------------- #

ACCESS_RANK = {"view": 0, "edit": 1, "manage": 2}


def _is_superadmin(db: Session, user_id: int | None) -> bool:
    from .editions import is_superadmin

    return user_id is not None and is_superadmin(db.get(UserRecord, user_id))


def item_access(db: Session, user_id: int | None, item, share_model, share_fk: str,
                view_key: str, edit_key: str) -> str | None:
    """None, "view", "edit" or "manage" for this person on an owned item (an agent or an app)."""
    from .permissions import role_has

    if item.workspace_id is None:
        # Legacy items without a workspace are open only in single-user mode.
        return None if get_settings().auth_required else "manage"
    role = get_user_role_in_workspace(db, user_id, item.workspace_id)
    if role is None:
        return None
    workspace = db.get(WorkspaceRecord, item.workspace_id)
    if not role_has(workspace, role, view_key):
        return None
    if item.owner_id == user_id or (item.owner_id is None and role == "owner") or _is_superadmin(db, user_id):
        return "manage"
    may_edit = role_has(workspace, role, edit_key)
    if item.visibility == "workspace":
        return "edit" if may_edit else "view"
    share = db.scalar(select(share_model.access)
                      .where(getattr(share_model, share_fk) == item.id, share_model.user_id == user_id))
    if share is not None:
        return "edit" if share == "edit" and may_edit else "view"
    return "view" if role == "owner" else None


def graph_access(db: Session, user_id: int | None, graph: GraphRecord) -> str | None:
    return item_access(db, user_id, graph, GraphShareRecord, "graph_id", "build.agents.view", "build.agents.edit")


def app_access(db: Session, user_id: int | None, app: AppRecord) -> str | None:
    return item_access(db, user_id, app, AppShareRecord, "app_id", "apps.apps.view", "apps.apps.build")


def has_graph_access(db: Session, user_id: int | None, graph: GraphRecord, needed: str) -> bool:
    access = graph_access(db, user_id, graph)
    return access is not None and ACCESS_RANK[access] >= ACCESS_RANK[needed]


def can_user_edit_graph(db: Session, user_id: int | None, graph: GraphRecord) -> bool:
    return has_graph_access(db, user_id, graph, "edit")


def can_user_view_graph(db: Session, user_id: int | None, graph: GraphRecord) -> bool:
    return has_graph_access(db, user_id, graph, "view")


def can_user_manage_graph(db: Session, user_id: int | None, graph: GraphRecord) -> bool:
    return has_graph_access(db, user_id, graph, "manage")


def list_workspaces_for_user(db: Session, user_id: int) -> list[tuple[WorkspaceRecord, str]]:
    """Every workspace the user belongs to, with their role (for the sidebar)."""
    rows = db.execute(
        select(WorkspaceRecord, MembershipRecord.role)
        .join(MembershipRecord, MembershipRecord.workspace_id == WorkspaceRecord.id)
        .where(MembershipRecord.user_id == user_id, WorkspaceRecord.deleted_at.is_(None))
        .order_by(WorkspaceRecord.id)
    ).all()
    return [(workspace, role) for workspace, role in rows]


def list_members_of_workspace(db: Session, acting_user_id: int, workspace_id: int) -> list[tuple[UserRecord, str]]:
    require_role(db, acting_user_id, workspace_id, "viewer")
    rows = db.execute(
        select(UserRecord, MembershipRecord.role)
        .join(MembershipRecord, MembershipRecord.user_id == UserRecord.id)
        .where(MembershipRecord.workspace_id == workspace_id)
        .order_by(UserRecord.id)
    ).all()
    return [(user, role) for user, role in rows]


def default_workspace_for_user(db: Session, user_id: int) -> int | None:
    """First workspace where the user can edit - used when no workspace is specified."""
    from .permissions import role_has

    for workspace, role in list_workspaces_for_user(db, user_id):
        if role_has(workspace, role, "build.agents.create"):
            return workspace.id
    return None
