"""Agent registry and agent cards (PRD R-05).

A card says what an agent is for and what it touches, so operators know what is running and builders can reuse it.
Most of a card is read from the agent's definition, so it never goes stale:

  inputs      every `input.<name>` the blocks read
  models      the AI blocks and the model each one uses
  data scope  databases, systems and saved keys it reads or writes
  triggers    how a run starts; whether a person approves a step

The owner adds what the definition cannot say: the purpose, named skills and tags (stored in graphs.card).
Published agents show their live version; drafts show the latest saved version, marked as a draft.
"""

from __future__ import annotations

import re
from typing import Any
from urllib.parse import urlparse

from sqlalchemy import select
from sqlalchemy.orm import Session

from agentforge_core.registry import UnknownNodeTypeError, get_node_type

from ..config import get_settings
from ..models import CredentialRecord, DataSourceRecord, GraphRecord, TriggerRecord, UserRecord
from .authz import graph_access
from .common import Forbidden, NotFound, ServiceError
from .graphs import get_latest_version_of_graph, get_published_version
from .permissions import require

INPUT_REF = re.compile(r"\binput\.([A-Za-z_][A-Za-z0-9_]*)")
WRITE_ACTIONS = re.compile(r"^(create|update|insert|upsert|delete|send|post|write|append|add|set|publish|close|comment)", re.I)
MAX_SKILLS, MAX_TAGS = 12, 12


def _walk_strings(value: Any):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for v in value.values():
            yield from _walk_strings(v)
    elif isinstance(value, list):
        for v in value:
            yield from _walk_strings(v)


def _spec(node_type: str):
    try:
        return get_node_type(node_type)
    except (UnknownNodeTypeError, KeyError):
        return None


def describe_definition(db: Session, definition: dict[str, Any], workspace_id: int | None = None) -> dict[str, Any]:
    """Everything a card can learn from the blocks alone."""
    nodes = definition.get("nodes") or []
    inputs: list[str] = []
    models: list[dict[str, Any]] = []
    data: dict[tuple[str, str], dict[str, Any]] = {}
    triggers: list[str] = []
    capabilities: set[str] = set()
    human_approval = False
    source_ids: set[int] = set()
    credential_ids: set[int] = set()
    kb_ids: set[int] = set()

    for node in nodes:
        ntype, config = node.get("type", ""), node.get("config") or {}
        spec = _spec(ntype)
        for text in _walk_strings(config):
            for name in INPUT_REF.findall(text):
                if name not in inputs:
                    inputs.append(name)
        if spec is None:
            continue
        if spec.category == "trigger":
            kind = {"webhook_trigger": "Webhook", "schedule_trigger": "Schedule", "chat_trigger": "Chat"}.get(ntype, "Manual")
            if kind not in triggers:
                triggers.append(kind)
        elif spec.category == "ai":
            models.append({"block": spec.display_name, "model": config.get("model") or None})
            capabilities.add(spec.display_name)
        elif ntype == "approval":
            human_approval = True
        action = str(config.get("action") or "")
        writes = bool(WRITE_ACTIONS.match(action)) or ntype in ("update_records", "create_task")
        if ntype in ("database", "update_records"):
            sid = config.get("data_source_id")
            if isinstance(sid, int) or (isinstance(sid, str) and sid.isdigit()):
                source_ids.add(int(sid))
                key = ("database", str(sid))
                entry = data.setdefault(key, {"kind": "database", "id": int(sid), "name": None, "access": "read", "tables": []})
                if ntype == "update_records" or re.match(r"\s*(insert|update|delete|merge)\b", str(config.get("sql") or ""), re.I):
                    entry["access"] = "write"
                for table in [config.get("table"), *(config.get("tables") or [])]:
                    if isinstance(table, str) and table and table not in entry["tables"]:
                        entry["tables"].append(table)
        elif spec.category == "integration" or ntype == "fhir":
            target = spec.display_name
            if ntype == "http":
                host = urlparse(str(config.get("url") or "")).hostname
                target = f"Website: {host}" if host and "{{" not in host else "Website (set at run time)"
            key = ("system", target)
            entry = data.setdefault(key, {"kind": "system", "name": target, "access": "read"})
            if writes or (ntype == "http" and str(config.get("method", "GET")).upper() not in ("GET", "HEAD")):
                entry["access"] = "write"
        elif ntype == "knowledge":
            kid = config.get("knowledge_base_id")
            if isinstance(kid, int) or (isinstance(kid, str) and str(kid).isdigit()):
                kb_ids.add(int(kid))
        elif ntype == "objects":
            for type_name in config.get("types") or []:
                if isinstance(type_name, str):
                    data.setdefault(("objects", type_name), {"kind": "objects", "name": type_name, "access": "read"})
        elif ntype == "create_task":
            data.setdefault(("system", "Tasks"), {"kind": "system", "name": "Hephaestus tasks", "access": "write"})
        cid = config.get("credential_id")
        if isinstance(cid, int) or (isinstance(cid, str) and cid.isdigit()):
            credential_ids.add(int(cid))

    names = {s.id: s.name for s in db.scalars(select(DataSourceRecord).where(DataSourceRecord.id.in_(source_ids), DataSourceRecord.deleted_at.is_(None)))
             if workspace_id is None or s.workspace_id == workspace_id} if source_ids else {}
    for entry in data.values():
        if entry["kind"] == "database":
            entry["name"] = names.get(entry["id"], f"Database #{entry['id']}")
    from ..models import KnowledgeBaseRecord
    found = {kb.id: kb for kb in db.scalars(select(KnowledgeBaseRecord).where(KnowledgeBaseRecord.id.in_(kb_ids)))} \
        if kb_ids else {}
    for kid in sorted(kb_ids):
        kb = found.get(kid)
        mine = kb is not None and kb.deleted_at is None and (workspace_id is None or kb.workspace_id == workspace_id)
        data[("knowledge", str(kid))] = {"kind": "knowledge", "name": kb.name if mine else f"Knowledge base #{kid}",
                                         "access": "read", "id": kid}
    keys = [{"id": c.id, "name": c.name if workspace_id is None or c.workspace_id in (None, workspace_id) else f"Saved key #{c.id}"}
            for c in db.scalars(select(CredentialRecord).where(CredentialRecord.id.in_(credential_ids)))] if credential_ids else []
    default_model = get_settings().hephaestus_model
    return {
        "inputs": inputs,
        "models": [{**m, "model": m["model"] or f"Default ({default_model})"} for m in models],
        "data_scope": sorted(data.values(), key=lambda e: (e["kind"], e["access"] != "write", e["name"] or "")),
        "saved_keys": keys,
        "triggers": triggers or ["Manual"],
        "human_approval": human_approval,
        "capabilities": sorted(capabilities),
        "blocks": len(nodes),
    }


def _clean_card(raw: dict[str, Any]) -> dict[str, Any]:
    purpose = str(raw.get("purpose") or "").strip()
    if len(purpose) > 600:
        raise ServiceError("Keep the purpose under 600 characters.", 422)
    skills = []
    for item in raw.get("skills") or []:
        name = str((item or {}).get("name") or "").strip()[:80]
        if name:
            skills.append({"name": name, "description": str(item.get("description") or "").strip()[:300]})
    if len(skills) > MAX_SKILLS:
        raise ServiceError(f"An agent card can list up to {MAX_SKILLS} skills.", 422)
    tags = list(dict.fromkeys(str(t).strip().lower()[:30] for t in raw.get("tags") or [] if str(t).strip()))
    if len(tags) > MAX_TAGS:
        raise ServiceError(f"An agent card can have up to {MAX_TAGS} tags.", 422)
    return {"purpose": purpose, "skills": skills, "tags": tags}


def build_card(db: Session, graph: GraphRecord, access: str | None, owners: dict[int, UserRecord] | None = None) -> dict[str, Any]:
    published = get_published_version(db, graph)
    record = published or get_latest_version_of_graph(db, graph)
    owner = (owners or {}).get(graph.owner_id) if owners is not None else (db.get(UserRecord, graph.owner_id) if graph.owner_id else None)
    stored = _clean_card(graph.card or {})
    active_triggers = db.scalar(select(TriggerRecord.id).where(TriggerRecord.graph_id == graph.id, TriggerRecord.active.is_(True)).limit(1))
    return {
        "id": graph.id,
        "workspace_id": graph.workspace_id,
        "name": graph.name,
        "description": graph.description,
        **stored,
        "status": "paused" if graph.paused_at else ("live" if published else "draft"),
        "version": record.version,
        "published_version": graph.published_version,
        "owner": {"id": owner.id, "name": owner.name or owner.email.split("@")[0], "email": owner.email} if owner else None,
        "visibility": graph.visibility,
        "listening": active_triggers is not None,
        "updated_at": graph.updated_at,
        "my_access": access,
        **describe_definition(db, record.definition, graph.workspace_id),
    }


def _visible(db: Session, user_id: int | None, graph_id: int) -> tuple[GraphRecord, str]:
    graph = db.get(GraphRecord, graph_id)
    access = graph_access(db, user_id, graph) if graph is not None and graph.deleted_at is None else None
    if access is None:
        raise NotFound("Agent not found.")
    return graph, access


def registry(db: Session, user_id: int | None, workspace_id: int, include_drafts: bool = False) -> list[dict[str, Any]]:
    require(db, user_id, workspace_id, "operate.registry.view")
    query = select(GraphRecord).where(GraphRecord.workspace_id == workspace_id, GraphRecord.deleted_at.is_(None))
    if not include_drafts:
        query = query.where(GraphRecord.published_version.is_not(None))
    graphs = list(db.scalars(query.order_by(GraphRecord.name)))
    owner_ids = {g.owner_id for g in graphs if g.owner_id}
    owners = {u.id: u for u in db.scalars(select(UserRecord).where(UserRecord.id.in_(owner_ids)))} if owner_ids else {}
    cards = []
    for graph in graphs:
        access = graph_access(db, user_id, graph)
        if access is not None:
            cards.append(build_card(db, graph, access, owners))
    return cards


def get_card(db: Session, user_id: int | None, graph_id: int) -> dict[str, Any]:
    graph, access = _visible(db, user_id, graph_id)
    return build_card(db, graph, access)


def update_card(db: Session, user_id: int | None, graph_id: int, raw: dict[str, Any]) -> dict[str, Any]:
    graph, access = _visible(db, user_id, graph_id)
    if access not in ("edit", "manage"):
        raise Forbidden("Only people who can edit this agent can change its card.")
    graph.card = _clean_card(raw)
    db.commit()
    db.refresh(graph)
    return build_card(db, graph, access)


def a2a_card(db: Session, user_id: int | None, graph_id: int, base_url: str) -> dict[str, Any]:
    """The same card in the A2A AgentCard shape, ready for agent-to-agent discovery (R-07)."""
    card = get_card(db, user_id, graph_id)
    skills = card["skills"] or [{"name": card["name"], "description": card["purpose"] or card["description"]}]
    return {
        "name": card["name"],
        "description": card["purpose"] or card["description"] or "",
        "version": str(card["published_version"] or card["version"]),
        "url": f"{base_url.rstrip('/')}/graphs/{card['id']}",
        "provider": {"organization": "Hephaestus by Aavya"},
        "capabilities": {"streaming": False, "pushNotifications": False},
        "defaultInputModes": ["application/json"],
        "defaultOutputModes": ["application/json"],
        "skills": [{"id": re.sub(r"[^a-z0-9]+", "-", s["name"].lower()).strip("-") or f"skill-{i}",
                    "name": s["name"], "description": s.get("description") or "", "tags": card["tags"]}
                   for i, s in enumerate(skills, 1)],
    }


def router_candidates(db: Session, workspace_id: int, tags: list[str] | None = None,
                      exclude_graph_id: int | None = None) -> list[dict[str, Any]]:
    """The fixed list the 'Route to agent' block may pick from: this workspace's PUBLISHED, not paused agents whose
    card says what they are for (purpose), optionally only those with one of `tags`. Never the routing agent itself.
    Built by code from the registry - the AI only ever chooses from this list."""
    wanted = {str(t).strip().lower() for t in tags or [] if str(t).strip()}
    query = select(GraphRecord).where(GraphRecord.workspace_id == workspace_id, GraphRecord.deleted_at.is_(None),
                                      GraphRecord.published_version.is_not(None), GraphRecord.paused_at.is_(None))
    candidates = []
    for graph in db.scalars(query.order_by(GraphRecord.name)):
        if graph.id == exclude_graph_id:
            continue
        card = _clean_card(graph.card or {})
        if not card["purpose"] or (wanted and not wanted.intersection(card["tags"])):
            continue
        candidates.append({"id": graph.id, "name": graph.name, "purpose": card["purpose"], "skills": card["skills"],
                           "tags": card["tags"]})
    return candidates
