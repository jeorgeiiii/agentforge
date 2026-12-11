"""Keeps HelixDB's copy of the published ontology fresh (HelixDB slice, task 3).

For each mapped object type: read its records from its own database (the mapping's row filter applies, unmasked,
inside Hephaestus only), store one node per record with a vector of its searchable text, drop nodes whose records are
gone, then rebuild each link's edges from the `via` values - which is what lets links cross databases.

Searchable text = the record's text properties that have NO mask (property or database), as "Label: value" lines.
Masked values are never embedded. Each type remembers the masks it was built with (mask_print); when masks change,
search on that type waits for the next sync (stale_types).

Runs: after a publish or roll back, after a dictionary save or an applied write (schedule), every
HELIX_SYNC_MINUTES (main.py), and on "Sync now". One sync per workspace at a time; a sync asked for while one runs
runs again afterwards. Never raises into the caller: problems are recorded on the workspace's graph_syncs row.
"""

from __future__ import annotations

import hashlib
import json
import logging
import threading
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import get_settings
from ..models import DataSourceRecord, GraphSyncRecord
from .common import ServiceError, now_utc
from .helix import GraphNode, GraphUnavailable, get_store

log = logging.getLogger(__name__)
EMBED_BATCH = 64


def mask_print(entry: dict[str, Any], mapping: dict[str, Any], record: DataSourceRecord) -> str:
    from .objects import property_masks

    masks = sorted(property_masks(entry, mapping, record).items())
    return hashlib.sha256(json.dumps(masks).encode()).hexdigest()[:32]


def searchable_text(entry: dict[str, Any], masks: dict[str, str], row: dict[str, Any]) -> str:
    lines = []
    for name, prop in entry["properties"].items():
        if prop.get("type") != "text" or name in masks or name not in row:
            continue
        value = row.get(name)
        if value not in (None, ""):
            lines.append(f"{prop.get('label') or name.replace('_', ' ')}: {str(value)[:2000]}")
    return "\n".join(lines)


def _record(db: Session, workspace_id: int) -> GraphSyncRecord:
    record = db.scalars(select(GraphSyncRecord).where(GraphSyncRecord.workspace_id == workspace_id)).first()
    if record is None:
        record = GraphSyncRecord(workspace_id=workspace_id, status="idle", counts={}, capped=[], failed={},
                                 mask_prints={}, links=[])
        db.add(record)
        db.flush()
    return record


def _read_rows(db: Session, workspace_id: int, type_name: str, entry: dict[str, Any], record: DataSourceRecord,
               mapping: dict[str, Any], cap: int) -> tuple[list[dict[str, Any]], bool]:
    """Every record of the type (row filter applied), in key order, up to `cap`: (rows by property, capped)."""
    from .data_sources import run_query
    from .objects import compile_find

    key = entry["key"]
    rows: list[dict[str, Any]] = []
    last: Any = None
    while len(rows) < cap:
        # records without a key can't be told apart (or paged past): they are left out
        filters = [{"property": key, "op": "is_null", "value": False}]
        if last is not None:
            filters.append({"property": key, "op": ">", "value": last})
        page = min(record.max_rows, cap - len(rows))
        sql, params, rename = compile_find(record, mapping, type_name, filters, key, page)
        result = run_query(record, sql, params, page, unmasked=True)
        batch = [{prop: value for column, value in row.items() for prop in rename.get(column, [column])}
                 for row in result["rows"]]
        rows.extend(batch)
        if len(batch) < page or not batch:
            return rows, False
        last = batch[-1].get(key)
        if last is None:
            return rows, False
    return rows, True


def _embed(texts: list[str]) -> list[list[float]]:
    from . import embeddings

    vectors: list[list[float]] = []
    for start in range(0, len(texts), EMBED_BATCH):
        vectors.extend(embeddings.embed(texts[start:start + EMBED_BATCH]))
    return vectors


def _nodes(store, workspace_id: int, type_name: str, entry: dict, masks: dict, rows: list[dict], src: int,
           *, known: dict[str, str | None] | None = None) -> list[GraphNode]:
    known = store.node_hashes(workspace_id, type_name) if known is None else known
    nodes, todo = [], []
    for row in rows:
        key = row.get(entry["key"])
        if key in (None, ""):
            continue
        text = searchable_text(entry, masks, row)
        digest = hashlib.sha256(text.encode()).hexdigest()[:32] if text else None
        node = GraphNode(str(key), src, digest, None)
        if digest is None or known.get(str(key)) != digest:
            nodes.append(node)
            if digest is not None:
                todo.append((node, text))
    for (node, _), vector in zip(todo, _embed([t for _, t in todo])):
        node.vector = vector
    return nodes


def sync_workspace(db: Session, workspace_id: int) -> GraphSyncRecord:
    from .objects import _source, property_masks
    from .ontology import ensure_for_workspace, published_definition

    from ..models import WorkspaceRecord

    store = get_store()
    workspace = db.get(WorkspaceRecord, workspace_id)
    if workspace is None or workspace.deleted_at is not None:  # deleted: nothing is copied (purge removes the rest)
        if store is not None:
            forget_workspace(workspace_id)
        return GraphSyncRecord(workspace_id=workspace_id, status="idle", counts={}, capped=[], failed={},
                               mask_prints={}, links=[])
    record = _record(db, workspace_id)
    if store is None:
        return record
    record.status, record.started_at, record.error = "running", now_utc(), None
    db.commit()
    try:
        if not store.healthy():
            raise GraphUnavailable()
        definition = published_definition(db, ensure_for_workspace(db, workspace_id)) or {"types": {}, "links": []}
        db.commit()  # don't hold a transaction open through the long read and embed phase
        cap = get_settings().helix_max_records_per_type
        counts, capped, failed = dict(record.counts or {}), [], {}
        prints = dict(record.mask_prints or {})
        keys: dict[str, set[str]] = {}
        vias: dict[str, list[tuple[str, str]]] = {}
        for type_name, entry in definition["types"].items():
            try:
                source, mapping = _source(db, workspace_id, type_name, entry)
            except ServiceError:  # not mapped anywhere (any more): its copy goes
                if type_name in counts:
                    store.delete_nodes(workspace_id, type_name)
                    counts.pop(type_name, None)
                    prints.pop(type_name, None)
                continue
            try:
                masks = property_masks(entry, mapping, source)
                rows, was_capped = _read_rows(db, workspace_id, type_name, entry, source, mapping, cap)
                known = store.node_hashes(workspace_id, type_name)
                current_print = mask_print(entry, mapping, source)
                if prints.get(type_name) != current_print:
                    known = {}  # masks changed: rebuild every vector of this type
                store.upsert_nodes(workspace_id, type_name,
                                   _nodes(store, workspace_id, type_name, entry, masks, rows, source.id, known=known))
                seen = {str(r[entry["key"]]) for r in rows if r.get(entry["key"]) not in (None, "")}
                store.delete_nodes(workspace_id, type_name, set(store.node_hashes(workspace_id, type_name)) - seen)
                keys[type_name] = seen
                counts[type_name] = len(seen)
                prints[type_name] = current_print
                if was_capped:
                    capped.append(type_name)
                for link in definition.get("links") or []:
                    if link["from"] == type_name:
                        vias[link["name"]] = [(str(r[entry["key"]]), str(r[link["via"]])) for r in rows
                                              if r.get(entry["key"]) not in (None, "")
                                              and r.get(link["via"]) not in (None, "")]
            except GraphUnavailable:
                raise
            except Exception as error:  # one type failing keeps its previous copy
                log.warning("Graph sync of %s in workspace %s failed: %s", type_name, workspace_id, error)
                failed[type_name] = str(getattr(error, "message", error))[:300]
        for gone in set(counts) - set(definition["types"]) - set(failed):
            store.delete_nodes(workspace_id, gone)
            counts.pop(gone, None)
            prints.pop(gone, None)
        names = []
        for link in definition.get("links") or []:
            if link["name"] not in vias:
                continue  # its 'from' type failed or isn't mapped: keep the old edges
            targets = keys.get(link["to"])
            if targets is None:
                targets = set(store.node_hashes(workspace_id, link["to"]))
            try:
                store.replace_edges(workspace_id, link["name"], link["from"], link["to"],
                                    [(a, b) for a, b in vias[link["name"]] if b in targets])
                names.append(link["name"])
            except GraphUnavailable:
                raise
            except Exception as error:  # one link failing keeps its other edges and the rest of the sync
                failed[f"link {link['name']}"] = str(getattr(error, "message", error))[:300]
                names.append(link["name"])
        published_links = {l["name"] for l in definition.get("links") or []}
        for gone in set(record.links or []) - published_links:
            store.delete_link(workspace_id, gone)
        record.counts, record.capped, record.failed, record.mask_prints = counts, capped, failed, prints
        record.links = sorted(set(names) | (set(record.links or []) & published_links))
        record.status = "done"
    except GraphUnavailable:
        record.status, record.error = "unavailable", "The graph database could not be reached."
    except Exception as error:  # never into the caller
        log.exception("Graph sync of workspace %s failed", workspace_id)
        record.status, record.error = "failed", str(error)[:500]
    record.finished_at = now_utc()
    db.commit()
    return record


_queue: list[int] = []       # workspaces waiting, in order (each at most once)
_wanted: set[int] = set()
_worker: threading.Thread | None = None
_cond = threading.Condition()


def _work() -> None:
    """One worker for every workspace: syncs run one after another, so the API's connections and memory are never
    taken by many syncs at once."""
    from ..db import SessionLocal

    while True:
        with _cond:
            while not _queue:
                _cond.wait()
            workspace_id = _queue.pop(0)
            _wanted.discard(workspace_id)
        try:
            with SessionLocal() as db:
                sync_workspace(db, workspace_id)
        except Exception:
            log.exception("Graph sync of workspace %s failed", workspace_id)


def schedule(workspace_id: int) -> None:
    """Sync this workspace in the background, after any already waiting (no-op when graph search is off)."""
    global _worker
    if get_store() is None:
        return
    with _cond:
        if workspace_id not in _wanted:
            _wanted.add(workspace_id)
            _queue.append(workspace_id)
        if _worker is None or not _worker.is_alive():
            _worker = threading.Thread(target=_work, daemon=True, name="graph-sync")
            _worker.start()
        _cond.notify()


def workspaces_to_refresh(db: Session) -> list[int]:
    """Workspaces the timer refreshes: a published ontology and not deleted."""
    from ..models import OntologyRecord, WorkspaceRecord

    return list(db.scalars(select(OntologyRecord.workspace_id)
                           .join(WorkspaceRecord, WorkspaceRecord.id == OntologyRecord.workspace_id)
                           .where(OntologyRecord.published_version.is_not(None), WorkspaceRecord.deleted_at.is_(None))))


def safe_schedule(workspace_id: int | None) -> None:
    """For hooks: never lets a scheduling problem reach the caller."""
    if workspace_id is None:
        return
    try:
        schedule(workspace_id)
    except Exception:
        log.warning("Could not schedule a graph sync for workspace %s", workspace_id, exc_info=True)


def forget_source(workspace_id: int, source_id: int) -> None:
    store = get_store()
    if store is None:
        return
    try:
        store.delete_source(workspace_id, source_id)
    except Exception:
        log.warning("Could not remove database %s from the graph", source_id, exc_info=True)


def forget_workspace(workspace_id: int) -> None:
    store = get_store()
    if store is None:
        return
    try:
        store.delete_workspace(workspace_id)
    except Exception:
        log.warning("Could not remove workspace %s from the graph", workspace_id, exc_info=True)


def status(db: Session, workspace_id: int) -> dict[str, Any]:
    record = db.scalars(select(GraphSyncRecord).where(GraphSyncRecord.workspace_id == workspace_id)).first()
    if record is None:
        return {"status": "never", "counts": {}, "capped": [], "failed": {}, "started_at": None, "finished_at": None,
                "error": None}
    return {"status": record.status, "counts": record.counts or {}, "capped": record.capped or [],
            "failed": record.failed or {}, "started_at": record.started_at, "finished_at": record.finished_at,
            "error": record.error}


def stale_types(db: Session, workspace_id: int, definition: dict[str, Any]) -> set[str]:
    """Mapped types whose masks differ from the ones their copy was built with (or that were never synced)."""
    from .objects import _source

    record = db.scalars(select(GraphSyncRecord).where(GraphSyncRecord.workspace_id == workspace_id)).first()
    prints = (record.mask_prints or {}) if record else {}
    stale = set()
    for type_name, entry in definition["types"].items():
        try:
            source, mapping = _source(db, workspace_id, type_name, entry)
        except ServiceError:
            continue
        if prints.get(type_name) != mask_print(entry, mapping, source):
            stale.add(type_name)
    return stale


def explore(db: Session, workspace_id: int, request: Any) -> dict[str, Any]:
    """The Explore tab: records of a type by meaning (text), or one record (key) with its neighbours over every link
    that touches its type. Same compiler, masking and rules as an agent with every published type."""
    from . import objects

    if not isinstance(request, dict):
        raise ServiceError("Say which type, and a key or some text.", 422)
    definition = objects._published(db, workspace_id)
    allowed = list(definition["types"])
    type_name = request.get("type")
    objects._type(definition, type_name, allowed)
    if request.get("text") not in (None, ""):
        found = objects.run_request(db, workspace_id, {"action": "search", "type": type_name,
                                                       "text": request["text"], "limit": 20}, allowed)
        return {**found, "keys_masked": objects.masked_key_types(db, workspace_id, definition)}
    if request.get("key") in (None, ""):
        raise ServiceError("Say which record (key) or what to look for (text).", 422)
    got = objects.run_request(db, workspace_id, {"action": "get", "type": type_name, "key": request["key"]}, allowed)
    record = got["rows"][0] if got["rows"] else None
    links: dict[str, Any] = {}
    if record is not None:
        for link in definition.get("links") or []:
            if type_name not in (link["from"], link["to"]):
                continue
            result = objects.run_request(db, workspace_id, {"action": "connections", "type": type_name,
                                                            "key": request["key"], "limit": 50,
                                                            "path": [{"link": link["name"]}]}, allowed)
            links[link["name"]] = {"type": result["type"], "rows": result["rows"], "truncated": result["truncated"],
                                   "direction": "out" if link["from"] == type_name else "in"}
    return {"type": type_name, "record": record, "links": links,
            "keys_masked": objects.masked_key_types(db, workspace_id, definition)}
