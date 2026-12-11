"""Sensitive-data guard: personal, health or financial data may only go to AI providers the company has a
data-protection agreement with (a HIPAA BAA in US healthcare, a GDPR DPA in the EU, a DPDP agreement in India ...).

What is sensitive is marked by the company, not assumed by AgentForge:
  - a database: "sensitive_data": true in its data dictionary
  - a block, e.g. 'Read document' for KYC forms or claims: its "sensitive_data" tick box
  - blocks that are sensitive by nature: health records (FHIR) - except, in local development only, a FHIR key
    marked "synthetic_data": true (a demo EHR with invented patients)
An AI key is marked as covered with "data_agreement": true in the key's data.

Before a run starts, every AI block in a workflow that touches sensitive data must use a covered key - otherwise the
run is refused, naming the blocks to fix. The agreement itself is a contract the company signs; marking a key is the
company's statement that it has one.
"""

from __future__ import annotations

import json
import logging
from typing import Any, Iterator

from sqlalchemy.orm import Session

from ..models import CredentialRecord, DataSourceRecord, GraphRecord, KnowledgeBaseRecord
from .common import ServiceError
from .credentials import decrypt_value


log = logging.getLogger("agentforge.sensitive")
SENSITIVE_BLOCK_TYPES = ("fhir",)  # blocks whose data is sensitive by nature (health records)


def _walk(value: Any, label: str = "") -> Iterator[tuple[str, str, dict[str, Any]]]:
    """Every block config in the graph, including tools nested inside agent blocks: (label, type, config)."""
    if isinstance(value, dict):
        name = str(value.get("label") or value.get("id") or label)
        config = value.get("config")
        if isinstance(config, dict):
            yield name, str(value.get("type") or ""), config
        for key, child in value.items():
            if key != "config" or not isinstance(child, dict):
                yield from _walk(child, name)
            else:
                for inner in child.values():
                    yield from _walk(inner, name)
    elif isinstance(value, list):
        for item in value:
            yield from _walk(item, label)


def source_is_sensitive(record: DataSourceRecord) -> bool:
    """A database holds sensitive data when its dictionary says so - or, by default, when it masks any column
    (masking a column is the company saying it holds personal data). Only an explicit "sensitive_data": false
    (e.g. synthetic test data) turns that default off."""
    dictionary = record.dictionary or {}
    flag = dictionary.get("sensitive_data")
    if flag is not None:
        return flag is True
    return bool(dictionary.get("masking"))


def _as_id(value: Any) -> int | None:
    return int(value) if isinstance(value, int) or (isinstance(value, str) and value.isdigit()) else None


def credential_has_agreement(db: Session, credential_id: int) -> bool:
    record = db.get(CredentialRecord, credential_id)
    if record is None:
        return False
    try:
        data = json.loads(decrypt_value(record.encrypted_data))
    except (ValueError, TypeError):
        return False
    if data.get("data_agreement") is True:   # the company's statement: a BAA / DPA with this provider
        return True
    # a model on the company's own servers (admin-approved PRIVATE_MODEL_URLS): the data never leaves
    from agentforge_core.model_hosts import is_private_model

    from ..config import get_settings

    return is_private_model(str(data.get("base_url") or ""), get_settings().private_model_urls)


def _sensitive_object_types(db: Session, workspace_id: int | None, types: list[Any]) -> set[str]:
    """An Objects block reads sensitive data when a type it may read has a sensitive property, or lives in a database
    marked sensitive (the published ontology says which)."""
    from .ontology import ensure_for_workspace, published_definition

    if workspace_id is None:
        return set()
    definition = published_definition(db, ensure_for_workspace(db, workspace_id)) or {}
    found = set()
    for name in types:
        entry = (definition.get("types") or {}).get(name) if isinstance(name, str) else None
        if not entry:
            continue
        records = [db.get(DataSourceRecord, m["data_source_id"]) for m in entry.get("mappings") or []]
        records = [r for r in records if r and r.workspace_id == workspace_id]
        # the same rule as a direct database read: private properties make a type sensitive, unless EVERY database
        # behind it is explicitly marked "sensitive_data": false by its owner (synthetic / test data)
        declared_not_sensitive = bool(records) and all((r.dictionary or {}).get("sensitive_data") is False for r in records)
        if any(prop.get("sensitive") for prop in entry["properties"].values()) and not declared_not_sensitive:
            found.add(f"'{name}'")
        for record in records:
            if source_is_sensitive(record):
                found.add(record.name)
    return found


def _synthetic_ehr(db: Session, graph: GraphRecord, config: dict[str, Any]) -> bool:
    """A local demo over a synthetic EHR: the FHIR key says "synthetic_data": true AND this is development with the
    local-FHIR switch on (FHIR_ALLOW_PRIVATE_HOSTS, which production refuses). Anywhere else health records stay
    sensitive, whatever a key says."""
    from agentforge_core.fhir import DEV_ENVIRONMENTS, dev_host_allowed

    from ..config import get_settings

    settings = get_settings()
    if not settings.fhir_allow_private_hosts or settings.app_env.strip().lower() not in DEV_ENVIRONMENTS:
        return False
    credential_id = _as_id(config.get("credential_id"))
    record = db.get(CredentialRecord, credential_id) if credential_id else None
    if record is None or record.workspace_id != graph.workspace_id:
        return False
    try:
        data = json.loads(decrypt_value(record.encrypted_data))
    except (ValueError, TypeError):
        return False
    # the mark only counts for a server on this machine (or a listed demo host): a real EHR stays sensitive
    if data.get("synthetic_data") is not True or not dev_host_allowed(str(data.get("base_url") or ""),
                                                                       settings.fhir_dev_hosts):
        return False
    log.warning("Health records from saved key %s treated as synthetic demo data (local development only).",
                record.id)
    return True


def check_sensitive_data(db: Session, graph: GraphRecord, ir: dict[str, Any]) -> None:
    configs = list(_walk(ir.get("nodes") or {}))
    sources = set()
    for label, block_type, config in configs:
        if config.get("sensitive_data") is True or (block_type in SENSITIVE_BLOCK_TYPES
                                                    and not _synthetic_ehr(db, graph, config)):
            sources.add(f"'{label}'")
        kb_id = _as_id(config.get("knowledge_base_id"))
        kb = db.get(KnowledgeBaseRecord, kb_id) if kb_id else None
        if kb and kb.workspace_id == graph.workspace_id and kb.sensitive:
            sources.add(kb.name)
        if block_type == "objects" and isinstance(config.get("types"), list):
            sources.update(_sensitive_object_types(db, graph.workspace_id, config["types"]))
        source_id = _as_id(config.get("data_source_id"))
        record = db.get(DataSourceRecord, source_id) if source_id else None
        if record and record.workspace_id == graph.workspace_id and source_is_sensitive(record):
            sources.add(record.name)
    if not sources:
        return
    problems = []
    for label, _, config in configs:
        if "model" not in config:  # not an AI block
            continue
        credential_id = _as_id(config.get("credential_id"))
        if credential_id is None:
            problems.append(f"'{label}' must use a fixed saved AI key (not an expression)")
        elif not credential_has_agreement(db, credential_id):
            problems.append(f"'{label}' uses an AI key not marked as covered by a data-protection agreement")
    if problems:
        raise ServiceError(
            f"This workflow handles sensitive data ({', '.join(sorted(sources))}), so its AI blocks may only use a "
            f"provider you have a data-protection agreement with: {'; '.join(problems)}. Use such a provider "
            "(e.g. Azure OpenAI or AWS Bedrock under your HIPAA BAA / GDPR DPA) and mark its key "
            "\"data_agreement\": true.", 422)
