"""Skills page: the workspace's SKILL.md files (agentforge_core/skills.py), and copying them into runs.

Seeing skills needs build.agents.view; writing them needs build.agents.create (the people who build agents).
When a run starts, every AI Agent block's chosen skills are copied into its config as "_skills" - so the run uses the
exact text it started with (editing a skill later never changes a running or finished run).
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from agentforge_core.skills import check, choices, parse_skill_md, slug, to_skill_md

from ..models import SkillRecord
from .common import NotFound, ServiceError, as_utc, now_utc
from .permissions import require

MAX_SKILLS_PER_WORKSPACE = 500


def to_dict(record: SkillRecord, *, body: bool = True) -> dict[str, Any]:
    out = {"id": record.id, "workspace_id": record.workspace_id, "name": record.name,
           "description": record.description, "created_by": record.created_by, "updated_by": record.updated_by,
           # marked as UTC: SQLite returns times without a zone, which browsers would read as local time
           "created_at": as_utc(record.created_at), "updated_at": as_utc(record.updated_at), "size": len(record.body)}
    if body:
        out["body"] = record.body
    return out


def list_skills(db: Session, user_id: int | None, workspace_id: int) -> list[SkillRecord]:
    require(db, user_id, workspace_id, "build.agents.view")
    return list(db.scalars(select(SkillRecord).where(SkillRecord.workspace_id == workspace_id)
                           .order_by(SkillRecord.name)))


def get_skill(db: Session, user_id: int | None, skill_id: int, permission: str = "build.agents.view") -> SkillRecord:
    record = db.get(SkillRecord, skill_id)
    if record is None:
        raise NotFound("Skill not found.")
    require(db, user_id, record.workspace_id, permission)
    return record


def _validated(name: Any, description: Any, body: Any) -> tuple[str, str, str]:
    name = slug(name) if isinstance(name, str) else name
    description = description.strip() if isinstance(description, str) else description
    body = body.strip() if isinstance(body, str) else body
    problems = check(name, description, body)
    if problems:
        raise ServiceError(" ".join(problems), 422)
    return name, description, body


def _check_name_free(db: Session, workspace_id: int, name: str, skill_id: int | None = None) -> None:
    """Checked BEFORE writing: a failed INSERT's rollback would also drop the request's signed-in user."""
    with db.no_autoflush:
        taken = db.scalar(select(SkillRecord.id).where(SkillRecord.workspace_id == workspace_id,
                                                       SkillRecord.name == name, SkillRecord.id != (skill_id or 0)))
    if taken is not None:
        raise ServiceError(f"A skill named '{name}' already exists in this workspace.", 409)


def _commit(db: Session, record: SkillRecord) -> SkillRecord:
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise ServiceError(f"A skill named '{record.name}' already exists in this workspace.", 409) from error
    db.refresh(record)
    return record


def create_skill(db: Session, user_id: int | None, workspace_id: int, *, name: Any, description: Any,
                 body: Any) -> SkillRecord:
    require(db, user_id, workspace_id, "build.agents.create")
    count = len(db.scalars(select(SkillRecord.id).where(SkillRecord.workspace_id == workspace_id)).all())
    if count >= MAX_SKILLS_PER_WORKSPACE:
        raise ServiceError(f"A workspace can have up to {MAX_SKILLS_PER_WORKSPACE} skills.", 422)
    name, description, body = _validated(name, description, body)
    _check_name_free(db, workspace_id, name)
    record = SkillRecord(workspace_id=workspace_id, name=name, description=description, body=body,
                         created_by=user_id, updated_by=user_id)
    db.add(record)
    return _commit(db, record)


def update_skill(db: Session, user_id: int | None, skill_id: int, changes: dict[str, Any]) -> SkillRecord:
    record = get_skill(db, user_id, skill_id, "build.agents.create")
    name, description, body = _validated(changes.get("name", record.name), changes.get("description", record.description),
                                         changes.get("body", record.body))
    _check_name_free(db, record.workspace_id, name, record.id)
    record.name, record.description, record.body = name, description, body
    record.updated_by, record.updated_at = user_id, now_utc()
    return _commit(db, record)


def delete_skill(db: Session, user_id: int | None, skill_id: int) -> SkillRecord:
    record = get_skill(db, user_id, skill_id, "build.agents.create")
    db.delete(record)
    db.commit()
    return record


def import_skill_md(db: Session, user_id: int | None, workspace_id: int, text: str, *,
                    replace: bool = False) -> SkillRecord:
    """A SKILL.md file -> a new skill (or, with replace, an update of the skill with that name)."""
    try:
        parsed = parse_skill_md(text)
    except ValueError as error:
        raise ServiceError(str(error), 422) from error
    existing = db.scalar(select(SkillRecord).where(SkillRecord.workspace_id == workspace_id,
                                                   SkillRecord.name == slug(parsed["name"])))
    if existing is not None:
        if not replace:
            raise ServiceError(f"A skill named '{existing.name}' already exists. Import it again with 'replace' to "
                               "update it.", 409)
        return update_skill(db, user_id, existing.id, parsed)
    return create_skill(db, user_id, workspace_id, **parsed)


def export_skill_md(db: Session, user_id: int | None, skill_id: int) -> tuple[str, str]:
    record = get_skill(db, user_id, skill_id)
    return f"{record.name}.SKILL.md", to_skill_md(record.name, record.description, record.body)


# ------------------------------------------------------------------------------------------------ runs

def _agent_configs(ir: dict[str, Any]):
    """Every AI Agent config in a compiled workflow, sub-agents (agents used as tools) included."""
    def walk(config: dict[str, Any]):
        yield config
        for tool in config.get("tools") or []:
            node = tool.get("node") if isinstance(tool, dict) else None
            if isinstance(node, dict) and node.get("type") == "agent" and isinstance(node.get("config"), dict):
                yield from walk(node["config"])

    for node in (ir.get("nodes") or {}).values():
        if node.get("type") == "agent" and isinstance(node.get("config"), dict):
            yield from walk(node["config"])


def attach_to_run(db: Session, workspace_id: int | None, ir: dict[str, Any]) -> list[str]:
    """Copies the chosen skills into each agent config ("_skills"); returns the skill names used.
    A skill that no longer exists (or belongs to another workspace) stops the run with a clear message."""
    used: list[str] = []
    for config in _agent_configs(ir):
        chosen = choices(config)
        config.pop("_skills", None)
        if not chosen:
            continue
        if workspace_id is None:
            raise ServiceError("Skills work in workflows that belong to a workspace.", 422)
        records = {r.id: r for r in db.scalars(select(SkillRecord).where(
            SkillRecord.workspace_id == workspace_id, SkillRecord.id.in_([c["id"] for c in chosen])))}
        missing = [c["id"] for c in chosen if c["id"] not in records]
        if missing:
            raise ServiceError(f"This workflow uses a skill that no longer exists (id {missing[0]}). Open the AI "
                               "Agent block and choose its skills again.", 422)
        config["_skills"] = [{"name": records[c["id"]].name, "description": records[c["id"]].description,
                              "body": records[c["id"]].body, "mode": c["mode"]} for c in chosen]
        used += [s["name"] for s in config["_skills"]]
    return used
