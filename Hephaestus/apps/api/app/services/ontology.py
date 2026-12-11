"""A workspace's ontology (spec part 3, slice 3a): one per workspace, a draft and published versions.

The ontology owns the data dictionaries' "concepts": publishing writes, into every database it maps, where each
object type lives there (services/data_sources.py readers keep working unchanged). A workspace's ontology is created on
first use from the standard concepts plus the concept mappings its dictionaries already hold.
"""

from __future__ import annotations

import copy
import re
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from agentforge_core.ontology import NAME, seed_from_concepts, validate_ontology

from ..models import DataSourceRecord, OntologyRecord, OntologyVersionRecord
from .common import now_utc


def as_name(text: Any) -> str:
    """Any dictionary name as an ontology name: 'Customer Payment' -> customer_payment, '2fa' -> c_2fa."""
    name = re.sub(r"[^a-z0-9_]+", "_", str(text).lower()).strip("_") or "unnamed"
    return (f"c_{name}" if not name[0].isalpha() else name)[:63]


def _from_dictionaries(db: Session, workspace_id: int) -> tuple[dict[str, Any], list[str]]:
    """The standard concepts, with every existing dictionary mapping added (fields they name become properties, the
    database's masks on mapped columns become the properties' masks). Returns notes on names that had to change."""
    from agentforge_core.ontology import MAX_PROPERTIES, MAX_TYPES

    from .objects import stricter

    definition = seed_from_concepts()
    notes: list[str] = []
    sources = db.scalars(select(DataSourceRecord).where(DataSourceRecord.workspace_id == workspace_id,
                                                        DataSourceRecord.deleted_at.is_(None))
                         .order_by(DataSourceRecord.id))
    for source in sources:
        db_masks = {k.lower(): v for k, v in ((source.dictionary or {}).get("masking") or {}).items()}
        for name, entry in ((source.dictionary or {}).get("concepts") or {}).items():
            if not isinstance(entry, dict) or not entry.get("table"):
                continue
            type_name = as_name(name)
            if type_name != name:
                notes.append(f"{name} → {type_name}")
            if type_name not in definition["types"] and len(definition["types"]) >= MAX_TYPES:
                notes.append(f"{name}: not carried over (more than {MAX_TYPES} types)")
                continue
            target = definition["types"].setdefault(type_name, {"label": str(name)[:200], "properties": {},
                                                                 "mappings": []})
            columns = {}
            for field, column in (entry.get("columns") or {}).items():
                prop = as_name(field)
                if prop not in target["properties"]:
                    if len(target["properties"]) >= MAX_PROPERTIES:
                        notes.append(f"{name}.{field}: not carried over (more than {MAX_PROPERTIES} properties)")
                        continue
                    target["properties"][prop] = {"type": "text"}
                if prop != field:
                    notes.append(f"{name}.{field} → {type_name}.{prop}")
                columns[prop] = str(column)
                mode = stricter(target["properties"][prop].get("mask"), db_masks.get(str(column).lower()))
                if mode:
                    target["properties"][prop]["mask"] = mode
            if not target.get("key"):
                target["key"] = "id" if "id" in target["properties"] else next(iter(target["properties"]), None)
                if target["key"] is None:
                    target.pop("key")
            mapping: dict[str, Any] = {"data_source_id": source.id, "table": str(entry["table"]), "columns": columns}
            for field in ("where", "notes"):
                if entry.get(field):
                    mapping[field] = str(entry[field])
            target["mappings"] = [m for m in target.get("mappings", []) if m["data_source_id"] != source.id] + [mapping]
    return validate_ontology(definition, complete=False)[0], notes


def ensure_for_workspace(db: Session, workspace_id: int) -> OntologyRecord:
    record = db.scalar(select(OntologyRecord).where(OntologyRecord.workspace_id == workspace_id))
    if record is not None:
        return record
    definition, notes = _from_dictionaries(db, workspace_id)
    record = OntologyRecord(workspace_id=workspace_id, draft=definition, published_version=1, updated_at=now_utc())
    db.add(record)
    db.flush()
    note = "Started from the standard concepts and your data dictionaries"
    if notes:
        note += "; renamed: " + ", ".join(notes)
    db.add(OntologyVersionRecord(ontology_id=record.id, version=1, definition=copy.deepcopy(definition),
                                 note=note[:200]))
    _apply(db, workspace_id, None, definition)  # its masks are in force from the start, not only after a publish
    try:
        db.commit()
    except IntegrityError:  # another request created it at the same moment: use that one
        db.rollback()
        return db.scalar(select(OntologyRecord).where(OntologyRecord.workspace_id == workspace_id))
    db.refresh(record)
    return record


def published_definition(db: Session, record: OntologyRecord) -> dict[str, Any] | None:
    if record.published_version is None:
        return None
    return db.scalar(select(OntologyVersionRecord.definition).where(
        OntologyVersionRecord.ontology_id == record.id, OntologyVersionRecord.version == record.published_version))


def latest_version(db: Session, record: OntologyRecord) -> int:
    return db.scalar(select(func.max(OntologyVersionRecord.version)).where(
        OntologyVersionRecord.ontology_id == record.id)) or 0


# ------------------------------------------------------------------ draft, publish, versions

from .common import NotFound, ServiceError  # noqa: E402
from .permissions import require  # noqa: E402


def _iso(value) -> str | None:
    """Always with its time zone (SQLite hands datetimes back without one), so saved and loaded times compare."""
    from .common import as_utc

    return as_utc(value).isoformat() if value is not None else None


def _warnings_for(db: Session, workspace_id: int, definition: dict[str, Any]) -> list[str]:
    """Mappings that point at a table or column the database does not have (from its last table list)."""
    sources = {s.id: s for s in db.scalars(select(DataSourceRecord).where(DataSourceRecord.workspace_id == workspace_id,
                                                                          DataSourceRecord.deleted_at.is_(None)))}
    warnings = []
    for type_name, entry in definition.get("types", {}).items():
        mapping = next((m for m in entry.get("mappings") or [] if m["data_source_id"] in sources), None)
        if entry.get("actions") and mapping and sources[mapping["data_source_id"]].mode != "provisioned":
            source = sources[mapping["data_source_id"]]
            rules = {t.lower().removeprefix("public."): r
                     for t, r in ((source.dictionary or {}).get("writable") or {}).items()}
            rule = rules.get(mapping["table"].lower().removeprefix("public."))
            for action in entry["actions"]:
                if not source.encrypted_write_url:
                    warnings.append(f"Action '{type_name}.{action['name']}' can't run yet: {source.name} has no write "
                                    "login (add one on the Company data page).")
                    continue
                props = [*action["set"], *(i["property"] for i in action["inputs"])]
                unmapped = [p for p in props if p not in mapping["columns"]]
                if unmapped:
                    warnings.append(f"Action '{type_name}.{action['name']}' can't run yet: {', '.join(unmapped)} "
                                    f"is not mapped to a column of '{mapping['table']}'.")
                    continue
                needed = {mapping["columns"][p] for p in props}
                allowed = set((rule or {}).get("update" if action["kind"] == "update" else "insert") or [])
                if not rule or needed - allowed:
                    warnings.append(f"Action '{type_name}.{action['name']}' can't run yet: list {', '.join(sorted(needed - allowed)) or mapping['table']} "
                                    f"as writable for '{mapping['table']}' in {source.name}'s data dictionary.")
        for mapping in entry.get("mappings", []):
            source = sources.get(mapping["data_source_id"])
            if source is None:
                warnings.append(f"'{type_name}': database {mapping['data_source_id']} is not a database of this "
                                "workspace.")
                continue
            tables = {t["name"].lower().removeprefix("public."): {c["name"].lower() for c in t["columns"]}
                      for t in (source.schema_cache or {}).get("tables") or []}
            table = mapping["table"].lower().removeprefix("public.")
            if tables and table not in tables:
                warnings.append(f"'{type_name}': table '{mapping['table']}' is not in {source.name}.")
                continue
            for prop, column in mapping["columns"].items():
                if tables and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", column) and column.lower() not in tables[table]:
                    warnings.append(f"'{type_name}.{prop}': column '{column}' is not in {source.name}.{mapping['table']}.")
    return warnings


def view(db: Session, user_id: int | None, workspace_id: int) -> dict[str, Any]:
    require(db, user_id, workspace_id, "build.ontology.view")
    record = ensure_for_workspace(db, workspace_id)
    published = published_definition(db, record)
    return {"workspace_id": workspace_id, "draft": record.draft, "published_version": record.published_version,
            "published": published, "updated_at": _iso(record.updated_at),
            "draft_changed": record.draft != published,
            "warnings": validate_ontology(record.draft, complete=False)[1] + _warnings_for(db, workspace_id, record.draft)}


def _check_base(record: OntologyRecord, base: Any) -> None:
    if base != _iso(record.updated_at):
        raise ServiceError("The ontology changed since you opened it (someone else saved). Reload, then make "
                           "your change again.", 409)


def save_draft(db: Session, user_id: int | None, workspace_id: int, draft: Any, base: Any) -> dict[str, Any]:
    require(db, user_id, workspace_id, "build.ontology.edit")
    record = ensure_for_workspace(db, workspace_id)
    _check_base(record, base)
    try:
        cleaned, _ = validate_ontology(draft, complete=False)
    except ValueError as error:
        raise ServiceError(str(error), 422) from error
    record.draft, record.updated_by, record.updated_at = cleaned, user_id, now_utc()
    db.commit()
    return view(db, user_id, workspace_id)


def _derived(definition: dict[str, Any] | None, source_id: int) -> tuple[dict[str, Any], dict[str, str]]:
    """What the ontology says about one database: its concepts (dictionary shape) and its column masks."""
    concepts: dict[str, Any] = {}
    masks: dict[str, str] = {}
    for type_name, entry in ((definition or {}).get("types") or {}).items():
        for mapping in entry.get("mappings", []):
            if mapping["data_source_id"] != source_id:
                continue
            concept: dict[str, Any] = {"table": mapping["table"], "columns": dict(mapping["columns"])}
            for field in ("where", "notes"):
                if mapping.get(field):
                    concept[field] = mapping[field]
            concepts[type_name] = concept
            for prop, column in mapping["columns"].items():
                mask = entry["properties"].get(prop, {}).get("mask")
                if mask and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", column):
                    masks[column.lower()] = mask
    return concepts, masks


def _derived_writable(definition: dict[str, Any] | None, source: DataSourceRecord) -> dict[str, Any]:
    """In a Hephaestus store, the tables and columns the ontology's actions change become writable (for actions
    and, still behind approval, for workflows). Never on a company's own database: there the owner lists them."""
    if source.mode != "provisioned":
        return {}
    writable: dict[str, Any] = {}
    for entry in ((definition or {}).get("types") or {}).values():
        mapping = next((m for m in entry.get("mappings") or [] if m["data_source_id"] == source.id), None)
        if mapping is None or not entry.get("actions") or not entry.get("key"):
            continue
        key_column = mapping["columns"].get(entry["key"])
        if not key_column:
            continue
        rule = writable.setdefault(mapping["table"], {"key": key_column, "update": [], "insert": [], "approval": True})
        for action in entry["actions"]:
            props = [*action["set"], *(i["property"] for i in action["inputs"])]
            target = rule["update"] if action["kind"] == "update" else rule["insert"]
            for prop in props:
                column = mapping["columns"].get(prop)
                if column and column not in target and not (action["kind"] == "update" and column == key_column):
                    target.append(column)
    return writable


def owned_writable(db: Session, source: DataSourceRecord) -> dict[str, Any]:
    record = db.scalar(select(OntologyRecord).where(OntologyRecord.workspace_id == source.workspace_id))
    return _derived_writable(published_definition(db, record), source) if record is not None else {}


def owned_parts(db: Session, source: DataSourceRecord) -> tuple[dict[str, Any], dict[str, str]] | None:
    """The concepts and masks the published ontology owns in this database (None before the ontology exists)."""
    record = db.scalar(select(OntologyRecord).where(OntologyRecord.workspace_id == source.workspace_id))
    if record is None:
        return None
    return _derived(published_definition(db, record), source.id)


def _apply(db: Session, workspace_id: int, old: dict[str, Any] | None, new: dict[str, Any]) -> None:
    """Rewrite every database's concepts and ontology-owned masks from the newly published ontology."""
    for source in db.scalars(select(DataSourceRecord).where(DataSourceRecord.workspace_id == workspace_id,
                                                            DataSourceRecord.deleted_at.is_(None))):
        from .objects import stricter

        concepts, masks = _derived(new, source.id)
        _, old_masks = _derived(old, source.id)
        dictionary = dict(source.dictionary or {})
        # drop what the previous version set (and nobody changed since); keep the owner's own rules
        masking = {k: v for k, v in (dictionary.get("masking") or {}).items() if old_masks.get(k) != v}
        for column, mode in masks.items():  # never weaker than a rule the owner set
            masking[column] = stricter(masking.get(column), mode)
        dictionary["concepts"] = concepts
        if masking:
            dictionary["masking"] = masking
        else:
            dictionary.pop("masking", None)
        old_writable, new_writable = _derived_writable(old, source), _derived_writable(new, source)
        if old_writable or new_writable:
            writable = {t: r for t, r in (dictionary.get("writable") or {}).items() if old_writable.get(t) != r}
            writable.update(new_writable)
            if writable:
                dictionary["writable"] = writable
            else:
                dictionary.pop("writable", None)
        source.dictionary = dictionary


def drop_dead_mappings(db: Session, workspace_id: int, definition: dict[str, Any]) -> list[str]:
    """Removes mappings to databases that are gone (or not this workspace's); returns 'type: database N' notes."""
    ours = set(db.scalars(select(DataSourceRecord.id).where(DataSourceRecord.workspace_id == workspace_id,
                                                            DataSourceRecord.deleted_at.is_(None))))
    dropped = []
    for type_name, entry in (definition.get("types") or {}).items():
        keep = [m for m in entry.get("mappings") or [] if m["data_source_id"] in ours]
        dropped += [f"{type_name}: database {m['data_source_id']}" for m in entry.get("mappings") or []
                    if m["data_source_id"] not in ours]
        entry["mappings"] = keep
    return dropped


def forget_database(db: Session, source: DataSourceRecord) -> None:
    """A database was removed: its mappings leave the draft (the published version simply skips it), and its
    records leave the graph copy."""
    from . import graph_sync

    graph_sync.forget_source(source.workspace_id, source.id)
    record = db.scalar(select(OntologyRecord).where(OntologyRecord.workspace_id == source.workspace_id))
    if record is None:
        return
    draft = copy.deepcopy(record.draft)
    changed = False
    for entry in (draft.get("types") or {}).values():
        keep = [m for m in entry.get("mappings") or [] if m["data_source_id"] != source.id]
        changed |= len(keep) != len(entry.get("mappings") or [])
        entry["mappings"] = keep
    if changed:
        record.draft, record.updated_at = draft, now_utc()


def _publish_definition(db: Session, user_id: int | None, record: OntologyRecord, definition: dict[str, Any],
                        note: str) -> None:
    try:
        cleaned, _ = validate_ontology(definition, complete=True)
    except ValueError as error:
        raise ServiceError(f"Not ready to publish: {error}", 422) from error
    ours = {s.id for s in db.scalars(select(DataSourceRecord).where(DataSourceRecord.workspace_id == record.workspace_id,
                                                                    DataSourceRecord.deleted_at.is_(None)))}
    for type_name, entry in cleaned["types"].items():
        for mapping in entry["mappings"]:
            if mapping["data_source_id"] not in ours:
                raise ServiceError(f"'{type_name}' is mapped to database {mapping['data_source_id']}, which is not a "
                                   "database of this workspace (or was deleted). Remove that mapping first.", 422)
    old = published_definition(db, record)
    version = latest_version(db, record) + 1
    db.add(OntologyVersionRecord(ontology_id=record.id, version=version, definition=copy.deepcopy(cleaned),
                                 note=note[:200], created_by=user_id))
    record.published_version = version
    _apply(db, record.workspace_id, old, cleaned)
    db.commit()
    from . import graph_sync

    graph_sync.safe_schedule(record.workspace_id)  # refresh the graph copy (no-op when graph search is off)


def publish(db: Session, user_id: int | None, workspace_id: int, base: Any) -> dict[str, Any]:
    require(db, user_id, workspace_id, "build.ontology.edit")
    record = ensure_for_workspace(db, workspace_id)
    _check_base(record, base)
    _publish_definition(db, user_id, record, record.draft, "Published")
    return view(db, user_id, workspace_id)


def versions(db: Session, user_id: int | None, workspace_id: int) -> list[dict[str, Any]]:
    require(db, user_id, workspace_id, "build.ontology.view")
    record = ensure_for_workspace(db, workspace_id)
    rows = db.scalars(select(OntologyVersionRecord).where(OntologyVersionRecord.ontology_id == record.id)
                      .order_by(OntologyVersionRecord.version.desc()))
    return [{"version": v.version, "note": v.note, "created_at": _iso(v.created_at), "created_by": v.created_by,
             "types": len(v.definition.get("types", {})), "live": v.version == record.published_version} for v in rows]


def rollback(db: Session, user_id: int | None, workspace_id: int, version: int) -> dict[str, Any]:
    """Publishes an earlier version again, as a NEW version (history is never rewritten); the draft follows."""
    require(db, user_id, workspace_id, "build.ontology.edit")
    record = ensure_for_workspace(db, workspace_id)
    old = db.scalar(select(OntologyVersionRecord).where(OntologyVersionRecord.ontology_id == record.id,
                                                       OntologyVersionRecord.version == version))
    if old is None:
        raise NotFound("That version does not exist.")
    definition = copy.deepcopy(old.definition)
    dropped = drop_dead_mappings(db, workspace_id, definition)
    note = f"Rolled back to version {version}"
    if dropped:
        note += f"; left out mappings to databases that no longer exist ({', '.join(dropped)})"
    _publish_definition(db, user_id, record, definition, note)
    record.draft, record.updated_by, record.updated_at = copy.deepcopy(definition), user_id, now_utc()
    db.commit()
    return view(db, user_id, workspace_id)


# ------------------------------------------------------------------ OKF export

def export_okf(db: Session, user_id: int | None, workspace_id: int) -> bytes:
    """The published ontology as an OKF bundle: one page per object type (properties, links, where it lives by
    database name and table - never an address), plus index.md. People and agents read the same definitions."""
    import io
    import zipfile

    import yaml

    require(db, user_id, workspace_id, "build.ontology.view")
    record = ensure_for_workspace(db, workspace_id)
    definition = published_definition(db, record) or {"types": {}, "links": []}
    names = {s.id: s.name for s in db.scalars(select(DataSourceRecord).where(DataSourceRecord.workspace_id == workspace_id))}
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as bundle:
        index = ["---\ntype: index\ntitle: Ontology\n---\n", f"# Ontology (version {record.published_version})\n"]
        for type_name, entry in sorted(definition["types"].items()):
            meta = {"type": "object_type", "title": entry["label"], "name": type_name,
                    "version": record.published_version}
            if entry.get("key"):
                meta["key"] = entry["key"]
            lines = [f"# {entry['label']}\n"]
            if entry.get("description"):
                lines.append(entry["description"] + "\n")
            lines += ["## Properties\n", "| Property | Type | Notes |", "|---|---|---|"]
            for prop, info in entry["properties"].items():
                notes = "; ".join(filter(None, [info.get("description"), "sensitive" if info.get("sensitive") else "",
                                                f"masked: {info['mask']}" if info.get("mask") else "",
                                                "key" if prop == entry.get("key") else ""]))
                lines.append(f"| {prop} | {info['type']} | {notes.replace('|', '/')} |")
            links = [l for l in definition.get("links") or [] if type_name in (l["from"], l["to"])]
            if links:
                lines += ["", "## Links\n"]
                for link in links:
                    other = link["to"] if link["from"] == type_name else link["from"]
                    many = "one" if link["from"] == type_name else "many"
                    lines.append(f"- `{link['name']}`: to {many} [{other}]({other}.md) through `{link['via']}`")
            if entry.get("mappings"):
                lines += ["", "## Where it lives\n"]
                for mapping in entry["mappings"]:
                    lines.append(f"- {names.get(mapping['data_source_id'], 'a deleted database')}: table "
                                 f"`{mapping['table']}`" + (f" ({mapping['notes']})" if mapping.get("notes") else ""))
            bundle.writestr(f"objects/{type_name}.md",
                            "---\n" + yaml.safe_dump(meta, sort_keys=False, allow_unicode=True) + "---\n"
                            + "\n".join(lines) + "\n")
            index.append(f"- [{entry['label']}](objects/{type_name}.md)")
        bundle.writestr("index.md", "\n".join(index) + "\n")
    return buf.getvalue()


def propose_from_database(db: Session, user_id: int | None, workspace_id: int, source_id: Any,
                          ai: dict[str, Any] | None = None) -> dict[str, Any]:
    """Step 3c: discover a database (code only) and propose Ontology types/links for it. Nothing is saved: the person
    picks what to add to the draft on the Ontology page, then publishes. Every name comes from the real schema."""
    from agentforge_core.discovery import check_against_report, propose_ontology

    from .common import NotFound
    from .discovery import discover

    require(db, user_id, workspace_id, "build.ontology.edit")
    try:
        source = db.get(DataSourceRecord, int(source_id))
    except (TypeError, ValueError):
        source = None
    if source is None or source.workspace_id != workspace_id or source.deleted_at is not None:
        raise NotFound("Database not found in this workspace.")
    report = discover(db, user_id, source.id)
    record = ensure_for_workspace(db, workspace_id)
    existing_types = dict((record.draft or {}).get("types") or {})
    existing = set(existing_types)
    # the full types, so an EMPTY standard concept (e.g. "loan") gets the company's loan table instead of a skip
    proposal = propose_ontology(report, source.id, existing_types, kind=source.kind)
    ai_result = None
    if ai:  # step 3b: the AI may improve names/labels/masks of the code proposal - checked by code, never trusted
        proposal, ai_result = _improve_with_ai(db, workspace_id, source, report, proposal, existing, ai)
    problems = check_against_report(proposal, report)
    if problems:  # cannot happen for a code-built proposal; kept as the hard rule for later AI-assisted proposals
        raise ServiceError("The proposal names tables or columns that do not exist: " + "; ".join(problems[:5]), 422)
    try:
        validate_ontology({"types": proposal["types"], "links": proposal["links"]}, complete=False)
    except ValueError as error:
        raise ServiceError(f"The proposal is not a valid Ontology: {error}", 422) from error
    return {"proposal": {"types": proposal["types"], "links": proposal["links"]}, "skipped": proposal["skipped"],
            "linked": proposal.get("linked", []), "renamed": proposal.get("renamed", []),
            "skipped_links": proposal.get("skipped_links", []),
            "report": report, "ai": ai_result}


def _llm_endpoint(base_url: str) -> str:
    """The saved key's own server: https on a public host only (never Hephaestus's own network)."""
    import ipaddress
    import socket
    from urllib.parse import urlsplit

    from agentforge_core.model_hosts import is_private_model

    from ..config import get_settings
    from .common import ServiceError

    if is_private_model(base_url, get_settings().private_model_urls):   # admin-approved model on own servers
        return base_url.rstrip("/") + "/chat/completions"
    parsed = urlsplit(base_url.strip())
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
        raise ServiceError("The AI key needs an https base_url (e.g. https://api.groq.com/openai/v1).", 422)
    try:
        addresses = {info[4][0] for info in socket.getaddrinfo(parsed.hostname, 443, type=socket.SOCK_STREAM)}
    except socket.gaierror as error:
        raise ServiceError(f"The AI server '{parsed.hostname}' could not be found.", 422) from error
    if not addresses or any(not ipaddress.ip_address(a.split("%", 1)[0]).is_global for a in addresses):
        raise ServiceError("The AI server must be on a public address.", 422)
    return base_url.rstrip("/") + "/chat/completions"


def _improve_with_ai(db: Session, workspace_id: int, source, report: dict[str, Any], proposal: dict[str, Any],
                     existing: set[str], ai: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    """One chat call with the company's own saved AI key. Sends names, types, keys, links and row counts only."""
    import json

    import httpx

    from agentforge_core.business_concepts import CONCEPTS
    from agentforge_core.discovery import ai_limits, ai_messages, apply_ai_suggestions

    from ..models import CredentialRecord
    from .common import NotFound, ServiceError
    from .credentials import decrypt_value
    from .sensitive import credential_has_agreement, source_is_sensitive

    try:
        credential = db.get(CredentialRecord, int(ai.get("credential_id")))
    except (TypeError, ValueError):
        credential = None
    if credential is None or credential.workspace_id != workspace_id:
        raise NotFound("AI key not found in this workspace.")
    model = str(ai.get("model") or "").strip()
    if not model:
        raise ServiceError("Say which AI model to use (e.g. openai/gpt-oss-120b).", 422)
    if source_is_sensitive(source) and not credential_has_agreement(db, credential.id):
        raise ServiceError(f"'{source.name}' holds sensitive data, so only an AI key marked as covered by a "
                           "data-protection agreement (\"data_agreement\": true) may describe it.", 422)
    try:
        data = json.loads(decrypt_value(credential.encrypted_data))
    except (ValueError, TypeError) as error:
        raise ServiceError("The AI key could not be read.", 422) from error
    from agentforge_core.claude_format import is_claude_key

    claude = is_claude_key(data)   # native Claude (gap 8a): address optional, official SDK
    if not data.get("api_key") or not (data.get("base_url") or claude):
        raise ServiceError("The AI key needs an api_key and a base_url.", 422)
    url = _llm_endpoint(str(data.get("base_url") or "https://api.anthropic.com/v1"))   # also checks the address
    from . import ai_usage

    ai_usage.check_quota(db, workspace_id)   # counts toward the workspace's token limits (platform gap 5)
    concepts = sorted(CONCEPTS)
    body = {"model": model, "temperature": 0, "response_format": {"type": "json_object"},
            "messages": ai_messages(report, concepts)}
    try:
        if claude:
            from .claude_chat import complete_sync

            status, answer = complete_sync(str(data["api_key"]), body, data.get("base_url"))
            if status != 200:
                raise ServiceError(f"The AI did not answer ({status}). The code proposal works without AI - untick "
                                   "'Improve names with AI' to use it.", 502)
        else:
            response = httpx.post(url, json=body, headers={"Authorization": f"Bearer {data['api_key']}"}, timeout=60)
            response.raise_for_status()
            answer = response.json()
    except (httpx.HTTPError, ValueError) as error:
        status = getattr(getattr(error, "response", None), "status_code", None)
        raise ServiceError(f"The AI did not answer ({status or type(error).__name__}). The code proposal works "
                           "without AI - untick 'Improve names with AI' to use it.", 502) from error
    reply = ((answer.get("choices") or [{}])[0].get("message") or {}).get("content") or ""
    improved, applied, ignored = apply_ai_suggestions(proposal, report, reply, concepts, existing)
    usage = answer.get("usage") or {}
    ai_usage.record(db, workspace_id, None, "ontology_proposal", model, usage)
    return improved, {"model": model, "applied": applied, "ignored": ignored, "limits": ai_limits(report),
                      "tokens": {"input": usage.get("prompt_tokens", 0), "output": usage.get("completion_tokens", 0)}}
