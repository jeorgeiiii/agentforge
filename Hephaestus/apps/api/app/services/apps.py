"""App builder v1 (PRD A-01, A-07): apps, draft and published versions, sharing, the live app.

Apps follow the same ownership and visibility rules as agents (V-01 to V-08), through authz.item_access.
"""

from __future__ import annotations

import copy
from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..models import AppRecord, AppShareRecord, AppVersionRecord, UserRecord
from .app_blocks import TEMPLATES, check_slug, command_center_definition, default_definition, validate_definition
from .authz import app_access, get_user_role_in_workspace
from .common import Forbidden, NotFound, ServiceError, now_utc
from .permissions import can, require

VISIBILITIES = ("private", "workspace")


def _person(user: UserRecord | None) -> dict[str, Any] | None:
    return {"id": user.id, "name": user.name or user.email.split("@")[0], "email": user.email} if user else None


def app_to_dict(db: Session, app: AppRecord, access: str | None, *, with_draft: bool = True) -> dict[str, Any]:
    data = {
        "id": app.id, "workspace_id": app.workspace_id, "name": app.name, "slug": app.slug,
        "owner": _person(db.get(UserRecord, app.owner_id) if app.owner_id else None),
        "visibility": app.visibility, "published_version": app.published_version,
        "my_access": access, "created_at": app.created_at, "updated_at": app.updated_at,
    }
    if with_draft:
        from .app_theme import normalise_theme
        data.update(draft=app.draft, theme=normalise_theme(app.theme))
    return data


def _load(db: Session, app_id: int) -> AppRecord:
    app = db.get(AppRecord, app_id)
    if app is None or app.deleted_at is not None:
        raise NotFound("App not found.")
    return app


def _visible(db: Session, user_id: int | None, app_id: int, needed: str = "view") -> tuple[AppRecord, str]:
    app = _load(db, app_id)
    access = app_access(db, user_id, app)
    if access is None:
        raise NotFound("App not found.")
    rank = {"view": 0, "edit": 1, "manage": 2}
    if rank[access] < rank[needed]:
        verb = {"edit": "change this app", "manage": "do this; only the app's owner can"}[needed]
        raise Forbidden(f"You can't {verb}.")
    return app, access


def _important_types(db: Session, workspace_id: int) -> list[tuple[str, str]]:
    """Business object types the company marked critical / high in its published Ontology, most important first."""
    from .ontology import ensure_for_workspace, published_definition

    definition = published_definition(db, ensure_for_workspace(db, workspace_id)) or {}
    rank = {"critical": 0, "high": 1}
    chosen = [(rank[t.get("priority")], name, t.get("label") or name) for name, t in (definition.get("types") or {}).items()
              if t.get("priority") in rank and t.get("mappings")]
    return [(name, label) for _, name, label in sorted(chosen)]


def create_app(db: Session, user_id: int | None, workspace_id: int, name: str, slug: str,
               template: str = "blank") -> dict[str, Any]:
    """template "command_center": a general Command center draft (see app_blocks.command_center_definition)."""
    require(db, user_id, workspace_id, "apps.apps.build")
    if template not in TEMPLATES:
        raise ServiceError(f"Unknown template '{template}'. Use one of: {', '.join(TEMPLATES)}.", 422)
    name = (name or "").strip()[:200]
    if not name:
        raise ServiceError("Give the app a name.", 422)
    slug = check_slug(slug)
    taken = db.scalar(select(AppRecord.id).where(AppRecord.workspace_id == workspace_id, AppRecord.slug == slug))
    if taken is not None:  # checked first: a rollback would detach the signed-in user from the session
        raise ServiceError(f"The slug '{slug}' is already used by another app in this workspace.", 422)
    draft = (command_center_definition(_important_types(db, workspace_id)) if template == "command_center"
             else default_definition())
    app = AppRecord(workspace_id=workspace_id, name=name, slug=slug, owner_id=user_id, draft=draft)
    db.add(app)
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise ServiceError(f"The slug '{slug}' is already used by another app in this workspace.", 422) from error
    db.refresh(app)
    return app_to_dict(db, app, "manage")


def list_apps(db: Session, user_id: int | None, workspace_id: int) -> list[dict[str, Any]]:
    require(db, user_id, workspace_id, "apps.apps.view")
    apps = db.scalars(select(AppRecord).where(AppRecord.workspace_id == workspace_id, AppRecord.deleted_at.is_(None))
                      .order_by(AppRecord.name))
    out = []
    for app in apps:
        access = app_access(db, user_id, app)
        if access is None or (access == "view" and app.published_version is None):
            continue  # people who cannot edit only see published apps
        out.append(app_to_dict(db, app, access, with_draft=False))
    return out


def get_app(db: Session, user_id: int | None, app_id: int) -> dict[str, Any]:
    app, access = _visible(db, user_id, app_id, "edit")
    return app_to_dict(db, app, access)


def save_draft(db: Session, user_id: int | None, app_id: int, *, definition: dict[str, Any] | None,
               theme: Any = ..., name: str | None = None) -> dict[str, Any]:
    app, access = _visible(db, user_id, app_id, "edit")
    if definition is not None:
        from .app_data import check_query_sources  # the saved queries' databases must be in this workspace
        from .app_data import check_new_sql
        validate_definition(definition, complete=False)
        check_query_sources(db, app.workspace_id, definition)
        check_new_sql(db, user_id, app.workspace_id, app.draft or {}, definition)
        from .app_data import check_agents
        check_agents(db, app.workspace_id, definition, complete=False, user_id=user_id, previous=app.draft)
        app.draft = copy.deepcopy(definition)
    if theme is not ...:  # absent: unchanged; null or {}: back to the Aavya theme
        from .app_theme import validate_theme
        app.theme = validate_theme(db, app.workspace_id, theme, user_id=user_id, previous=app.theme)
    if name is not None and name.strip():
        app.name = name.strip()[:200]
    app.updated_at = now_utc()
    db.commit()
    db.refresh(app)
    return app_to_dict(db, app, access)


def _next_version(db: Session, app: AppRecord) -> int:
    latest = db.scalar(select(AppVersionRecord.version).where(AppVersionRecord.app_id == app.id)
                       .order_by(AppVersionRecord.version.desc()).limit(1))
    return (latest or 0) + 1


def _require_publish(db: Session, user_id: int | None, app_id: int) -> AppRecord:
    app, _ = _visible(db, user_id, app_id, "manage")
    if not can(db, user_id, app.workspace_id, "apps.apps.publish"):
        raise Forbidden("You don't have permission to publish apps.")
    return app


def publish(db: Session, user_id: int | None, app_id: int) -> AppVersionRecord:
    app = _require_publish(db, user_id, app_id)
    from .app_data import check_tables_exist
    validate_definition(app.draft)
    check_tables_exist(db, app.draft)
    from .app_data import check_charts
    check_charts(db, app.draft)
    from .app_data import check_objects
    check_objects(db, app.workspace_id, app.draft)
    from .app_data import check_agents
    check_agents(db, app.workspace_id, app.draft, complete=True, user_id=user_id, previous=app.draft)
    record = AppVersionRecord(app_id=app.id, version=_next_version(db, app), definition=copy.deepcopy(app.draft),
                              theme=copy.deepcopy(app.theme), created_by=user_id)
    db.add(record)
    app.published_version = record.version
    db.commit()
    db.refresh(record)
    return record


def rollback(db: Session, user_id: int | None, app_id: int, version: int) -> AppVersionRecord:
    """Publish an older version again as a new version; history is never rewritten."""
    app = _require_publish(db, user_id, app_id)
    old = db.scalar(select(AppVersionRecord).where(AppVersionRecord.app_id == app.id, AppVersionRecord.version == version))
    if old is None:
        raise NotFound(f"Version {version} not found.")
    record = AppVersionRecord(app_id=app.id, version=_next_version(db, app), definition=copy.deepcopy(old.definition),
                              theme=copy.deepcopy(old.theme), created_by=user_id)
    db.add(record)
    app.published_version = record.version
    app.draft = copy.deepcopy(old.definition)
    app.theme = copy.deepcopy(old.theme)
    db.commit()
    db.refresh(record)
    return record


def list_versions(db: Session, user_id: int | None, app_id: int) -> list[dict[str, Any]]:
    app, _ = _visible(db, user_id, app_id, "edit")
    rows = db.execute(select(AppVersionRecord, UserRecord).outerjoin(UserRecord, UserRecord.id == AppVersionRecord.created_by)
                      .where(AppVersionRecord.app_id == app.id).order_by(AppVersionRecord.version.desc())).all()
    return [{"version": v.version, "created_at": v.created_at, "by": _person(u), "live": v.version == app.published_version}
            for v, u in rows]


def version_definition(db: Session, app: AppRecord, version: str | int) -> dict[str, Any]:
    """'draft', 'live' or a number -> the definition."""
    if version == "draft":
        return app.draft
    number = app.published_version if version == "live" else int(version)
    record = db.scalar(select(AppVersionRecord).where(AppVersionRecord.app_id == app.id, AppVersionRecord.version == number)) \
        if number else None
    if record is None:
        raise NotFound("This app is not published yet.")
    return record.definition


def live(db: Session, user_id: int | None, workspace_id: int, slug: str) -> dict[str, Any]:
    app = db.scalar(select(AppRecord).where(AppRecord.workspace_id == workspace_id, AppRecord.slug == slug,
                                            AppRecord.deleted_at.is_(None)))
    access = app_access(db, user_id, app) if app is not None else None
    if access is None:
        raise NotFound("App not found.")
    if app.published_version is None:
        raise NotFound("This app is not published yet.")
    record = db.scalar(select(AppVersionRecord).where(AppVersionRecord.app_id == app.id,
                                                      AppVersionRecord.version == app.published_version))
    return {"app": app_to_dict(db, app, access, with_draft=False), "version": record.version,
            "definition": {k: v for k, v in record.definition.items() if k != "queries"},  # queries stay on the server
            "theme": _normalised(record.theme)}


def delete_app(db: Session, user_id: int | None, app_id: int) -> AppRecord:
    app, _ = _visible(db, user_id, app_id, "manage")
    app.deleted_at = now_utc()
    db.commit()
    return app


# ------------------------------------------------------------------ sharing and transfer

def sharing_view(db: Session, user_id: int | None, app_id: int) -> dict[str, Any]:
    app, access = _visible(db, user_id, app_id)
    shares = db.execute(select(AppShareRecord, UserRecord).join(UserRecord, UserRecord.id == AppShareRecord.user_id)
                        .where(AppShareRecord.app_id == app.id).order_by(UserRecord.email)).all()
    return {"id": app.id, "graph_id": app.id, "app_id": app.id, "workspace_id": app.workspace_id,
            "owner": _person(db.get(UserRecord, app.owner_id) if app.owner_id else None),
            "visibility": app.visibility, "shares": [{**_person(u), "access": s.access} for s, u in shares],
            "my_access": access}


def update_sharing(db: Session, user_id: int | None, app_id: int, visibility: str,
                   shares: list[dict[str, Any]]) -> tuple[dict[str, Any], dict[str, Any]]:
    app, _ = _visible(db, user_id, app_id, "manage")
    visibility = "private" if visibility == "shared" else visibility
    if visibility not in VISIBILITIES:
        raise ServiceError("Visibility must be private, shared or workspace.", 422)
    wanted: dict[int, str] = {}
    for item in shares:
        uid, level = int(item["user_id"]), item.get("access", "view")
        if level not in ("view", "edit"):
            raise ServiceError("Access must be view or edit.", 422)
        if uid == app.owner_id:
            continue
        if get_user_role_in_workspace(db, uid, app.workspace_id, enforce_mfa=False) is None:
            raise ServiceError("You can only share with members of this workspace.", 422)
        wanted[uid] = level
    current = {s.user_id: s for s in db.scalars(select(AppShareRecord).where(AppShareRecord.app_id == app.id))}
    for uid, share in current.items():
        if uid not in wanted:
            db.delete(share)
        elif share.access != wanted[uid]:
            share.access = wanted[uid]
    for uid, level in wanted.items():
        if uid not in current:
            db.add(AppShareRecord(app_id=app.id, user_id=uid, access=level, created_by=user_id))
    change = {"visibility": {"from": app.visibility, "to": visibility},
              "added": sorted(set(wanted) - set(current)), "removed": sorted(set(current) - set(wanted))}
    app.visibility = visibility
    db.commit()
    return sharing_view(db, user_id, app.id), change


def transfer(db: Session, user_id: int | None, app_id: int, new_owner_id: int) -> dict[str, Any]:
    app, _ = _visible(db, user_id, app_id, "manage")
    if get_user_role_in_workspace(db, new_owner_id, app.workspace_id, enforce_mfa=False) is None:
        raise ServiceError("The new owner must be a member of this workspace.", 422)
    if not can(db, new_owner_id, app.workspace_id, "apps.apps.build", enforce_mfa=False):
        raise ServiceError("The new owner must be able to build apps in this workspace.", 422)
    old = app.owner_id
    app.owner_id = new_owner_id
    for share in db.scalars(select(AppShareRecord).where(AppShareRecord.app_id == app.id,
                                                         AppShareRecord.user_id == new_owner_id)):
        db.delete(share)
    if old is not None and old != new_owner_id:
        db.add(AppShareRecord(app_id=app.id, user_id=old, access="edit", created_by=user_id))
    db.commit()
    db.refresh(app)
    return app_to_dict(db, app, app_access(db, user_id, app))


def _normalised(theme: Any) -> dict[str, Any] | None:
    from .app_theme import normalise_theme
    return normalise_theme(theme)


def version_theme(db: Session, app: AppRecord, version: str) -> Any:
    """The stored theme of the draft or of the live version."""
    if version == "draft":
        return app.theme
    if app.published_version is None:
        raise NotFound("This app is not published yet.")
    record = db.scalar(select(AppVersionRecord).where(AppVersionRecord.app_id == app.id,
                                                      AppVersionRecord.version == app.published_version))
    return record.theme if record else None
