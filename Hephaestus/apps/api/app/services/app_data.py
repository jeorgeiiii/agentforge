"""Data for app blocks, always fetched as the person viewing the app (spec: "viewing an app never grants more").

  table / metric with a saved query -> data_sources.run_query, with the viewer's masking, needs build.data.view
  task list / open-task count       -> tasks.list_tasks, needs operate.tasks.view
  run counts                        -> needs operate.runs.view
"""

from __future__ import annotations

import datetime as dt
import json
import re
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..models import AppRecord, DataSourceRecord, GraphRecord, RunRecord, UserRecord
from . import data_sources, tasks
from .apps import _visible, version_definition
from .authz import get_user_role_in_workspace
from .common import Forbidden, NotFound, ServiceError
from .permissions import require


def check_query_sources(db: Session, workspace_id: int, definition: dict[str, Any]) -> None:
    for query in definition.get("queries") or []:
        source = db.get(DataSourceRecord, query["data_source_id"])
        if source is None or source.deleted_at is not None or source.workspace_id != workspace_id:
            raise ServiceError(f"Query '{query['name']}' uses a database that is not in this workspace.", 422)


def _find_block(definition: dict[str, Any], block_id: str) -> dict[str, Any]:
    for page in definition.get("pages") or []:
        for row in page.get("rows") or []:
            for block in row.get("blocks") or []:
                if block.get("id") == block_id:
                    return block
    raise NotFound("That block is not on this version of the app.")


def query_sql(source: DataSourceRecord, query: dict[str, Any]) -> str:
    """The SQL for a saved query. "Pick a table" builds it from names checked against the database's own schema."""
    if query["mode"] == "sql":
        return query["sql"]
    tables = {name.lower(): set(cols) for name, cols in data_sources._columns_by_table(source.schema_cache).items()}
    table = query["table"]
    known = tables.get(table.lower())
    if known is None:
        raise ServiceError(f"The table '{table}' is not in {source.name}. Refresh the database or pick another table.", 422)
    columns = query.get("columns") or []
    lowered = {c.lower() for c in known}
    missing = [c for c in columns if c.lower() not in lowered]
    if missing:
        raise ServiceError(f"{source.name}.{table} has no column {', '.join(missing)}.", 422)
    return f"SELECT {', '.join(columns) if columns else '*'} FROM {table}"


def _params(sql: str, user: UserRecord | None) -> dict[str, Any]:
    builtins = {"today": dt.date.today().isoformat(), "me_email": user.email if user else None}
    return {k: v for k, v in builtins.items() if f":{k}" in sql}


def run_saved_query(db: Session, user_id: int | None, app: AppRecord, query: dict[str, Any]) -> tuple[dict[str, Any], dict]:
    source = db.get(DataSourceRecord, query["data_source_id"])
    if source is None or source.deleted_at is not None or source.workspace_id != app.workspace_id:
        raise NotFound("The database for this block is gone.")
    require(db, user_id, app.workspace_id, "build.data.view")
    role = get_user_role_in_workspace(db, user_id, app.workspace_id)
    unmasked = role in ((source.dictionary or {}).get("unmasked_roles") or [])
    sql = query_sql(source, query)
    result = data_sources.run_query(source, sql, _params(sql, db.get(UserRecord, user_id) if user_id else None),
                                    max_rows=query.get("limit"), unmasked=unmasked)
    access = data_sources.access_details(source, sql, result, by="app", role=role) or {
        "rows": result["row_count"], "data_source_id": source.id}
    return result, access


def _count(db: Session, user_id: int | None, app: AppRecord, name: str) -> int:
    if name == "open_tasks":
        return len(tasks.list_tasks(db, user_id, app.workspace_id, status="active"))
    require(db, user_id, app.workspace_id, "operate.runs.view")
    start = dt.datetime.combine(dt.date.today(), dt.time.min, tzinfo=dt.timezone.utc)
    query = (select(func.count(RunRecord.id)).join(GraphRecord, GraphRecord.id == RunRecord.graph_id)
             .where(GraphRecord.workspace_id == app.workspace_id, RunRecord.created_at >= start))
    if name == "failed_runs_today":
        query = query.where(RunRecord.status == "failed")
    return int(db.scalar(query) or 0)


OBJECT_BLOCKS = ("object_table", "object_detail", "object_form", "object_search", "object_related")
GRAPH_OFF = "Graph search is off or unavailable for this workspace right now; try again later."
UPDATING = "These records are being updated after a privacy change; try again in a few minutes."


def path_types(definition: dict[str, Any], start: str, path: Any) -> list[str]:
    """The types a Related block's path walks through, start first. Each link must start at the type reached so far."""
    if not isinstance(path, list) or not 1 <= len(path) <= 3:
        raise ServiceError("A Related block follows 1 to 3 links.", 422)
    links = {l["name"]: l for l in definition.get("links") or []}
    types = [start]
    for number, name in enumerate(path, start=1):
        link = links.get(name)
        if link is None or types[-1] not in (link["from"], link["to"]):
            raise ServiceError(f"Step {number} ('{name}') doesn't start at '{types[-1]}'.", 422)
        types.append(link["to"] if link["from"] == types[-1] else link["from"])
    return types


def _object_allowed(definition: dict[str, Any], config: dict[str, Any]) -> list[str]:
    """A block may read its own type, the other ends of the links it shows, and the types along its path."""
    allowed = [config.get("object_type")]
    for link in definition.get("links") or []:
        if link["name"] in (config.get("links") or []):
            allowed += [link["from"], link["to"]]
    if config.get("path") and config.get("_block_type") == "object_related":
        allowed += path_types(definition, config.get("object_type"), config["path"])
    return [t for t in dict.fromkeys(allowed) if t]


def _graph_block_data(db: Session, app: AppRecord, block: dict[str, Any], definition: dict[str, Any],
                      allowed: list[str], options: dict[str, Any]) -> dict[str, Any]:
    """Search and Related: the objects 'search' / 'connections' requests, with graph trouble as a calm state."""
    from . import objects

    config = block.get("config") or {}
    type_name = config["object_type"]
    limit = max(1, min(int(config.get("limit") or (20 if block["type"] == "object_search" else 25)), 50))
    if block["type"] == "object_search":
        entry = definition["types"][type_name]
        shown = [p for p in config.get("properties") or [] if p in entry["properties"]]
        base = {"type": type_name, "key": entry.get("key"), "properties": shown, "rows": [], "truncated": False,
                "open_page": config.get("open_page")}
        text = str(options.get("search") or "").strip()
        if not text:
            return base
        if len(text) < 2:
            return {**base, "message": "Type at least 2 characters."}
        if len(text) > 500:
            return {**base, "message": "That search text is too long; use up to 500 characters."}
        request = {"action": "search", "type": type_name, "text": text, "limit": limit}
    else:
        end = path_types(definition, type_name, config.get("path"))[-1]
        entry = definition["types"][end]
        shown = [p for p in config.get("properties") or [] if p in entry["properties"]]
        base = {"type": end, "key": entry.get("key"), "properties": shown, "rows": [], "paths": [],
                "truncated": False, "open_page": config.get("open_page")}
        key = options.get("key")
        if key in (None, "") or isinstance(key, (dict, list)):
            return {**base, "state": "no_record", "message": "Open this page from a record to see what is linked."}
        request = {"action": "connections", "type": type_name, "key": key, "limit": limit,
                   "path": [{"link": name} for name in config["path"]]}
    try:
        result = objects.run_request(db, app.workspace_id, request, allowed)
    except objects.GraphStale:
        return {**base, "state": "updating", "message": UPDATING}
    except ServiceError as error:
        if error.status_code in (409, 502, 503):  # off, busy or refused: the graph can't answer now
            return {**base, "state": "graph_off", "message": GRAPH_OFF}
        raise
    key_prop = entry.get("key")
    if base["open_page"] and base["type"] in objects.masked_key_types(db, app.workspace_id, definition):
        base["open_page"] = None  # a masked key can't open its record page
    rows = [{p: r.get(p) for p in dict.fromkeys([*([key_prop] if key_prop else []), *shown]) if p in r}
            for r in result["rows"]]
    return {**base, "rows": rows, "truncated": result.get("truncated", False),
            **({"paths": result.get("paths") or []} if block["type"] == "object_related" else {})}


def _action_info(entry: dict[str, Any], names: list[str]) -> list[dict[str, Any]]:
    infos = []
    for action in entry.get("actions") or []:
        if action["name"] in names:
            infos.append({"name": action["name"], "label": action["label"], "kind": action["kind"],
                          "approval": action["approval"], "confirm": action.get("confirm"),
                          "inputs": [{**i, "type": entry["properties"][i["property"]]["type"]} for i in action["inputs"]]})
    return infos


def object_block_data(db: Session, user_id: int | None, app: AppRecord, block: dict[str, Any],
                      options: dict[str, Any]) -> dict[str, Any]:
    """Object blocks read the published ontology as the viewer: masked per property, only the block's types."""
    from . import objects

    require(db, user_id, app.workspace_id, "build.data.view")
    definition = objects._published(db, app.workspace_id)
    config = block.get("config") or {}
    type_name = config.get("object_type")
    entry = (definition.get("types") or {}).get(type_name)
    if entry is None:
        raise ServiceError(f"The object type '{type_name}' is not in the published ontology.", 422)
    allowed = _object_allowed(definition, {**config, "_block_type": block["type"]})
    if block["type"] in ("object_search", "object_related"):
        return _graph_block_data(db, app, block, definition, allowed, options)
    shown = [p for p in config.get("properties") or [] if p in entry["properties"]]
    key = entry.get("key")

    def pick(row: dict[str, Any] | None) -> dict[str, Any] | None:
        return None if row is None else {p: row.get(p) for p in dict.fromkeys([*([key] if key else []), *shown])
                                         if p in row}
    if block["type"] == "object_table":
        filters: list[dict[str, Any]] = []
        search = str(options.get("search") or "").strip()[:200]
        text_props = [p for p in shown if entry["properties"][p]["type"] in ("text", "id")]
        if search and text_props:  # a masked column is never searched: matches would reveal its values
            source, mapping = objects._source(db, app.workspace_id, type_name, entry)
            masked = objects.property_masks(entry, mapping, source)
            text_props = [p for p in text_props if p not in masked]
        if search and config.get("searchable") and text_props:  # the search box looks in every shown text column
            filters.append({"any": [{"property": p, "op": "contains", "value": search} for p in text_props]})
        result = objects.run_request(db, app.workspace_id, {"action": "find", "type": type_name, "filters": filters,
                                                             "limit": int(config.get("page_size") or 25)}, allowed)
        return {"type": type_name, "key": key, "properties": shown, "rows": [pick(r) for r in result["rows"]],
                "truncated": result["truncated"], "actions": _action_info(entry, config.get("row_actions") or []),
                "open_page": config.get("open_page")}
    if block["type"] == "object_detail":
        record_key = options.get("key")
        if record_key in (None, "") or isinstance(record_key, (dict, list)):
            return {"type": type_name, "key": key, "record": None, "links": {}, "actions": []}
        try:
            got = objects.run_request(db, app.workspace_id, {"action": "get", "type": type_name, "key": record_key},
                                      allowed)
        except ServiceError as error:  # e.g. a key that can't be one (text for a number): no such record
            if error.status_code != 422:
                raise
            return {"type": type_name, "key": key, "record": None, "links": {}, "actions": [], "error": error.message}
        record = pick(got["rows"][0]) if got["rows"] else None
        links = {}
        if record is not None:
            names = {l["name"]: l for l in definition.get("links") or []}
            for name in config.get("links") or []:
                link = names.get(name) or {}
                other = link.get("to") if link.get("from") == type_name else link.get("from")
                try:
                    related = objects.run_request(db, app.workspace_id, {"action": "related", "type": type_name,
                                                                         "key": record_key, "link": name, "limit": 50},
                                                  allowed)
                    links[name] = {"type": related["type"], "rows": related["rows"]}
                except ServiceError as error:  # one link that can't be read doesn't hide the record
                    links[name] = {"type": other, "rows": [], "error": error.message}
        return {"type": type_name, "key": key, "properties": shown, "record": record, "links": links,
                "actions": _action_info(entry, config.get("actions") or [])}
    return {"type": type_name, "actions": _action_info(entry, [config.get("action")]), "title": config.get("title")}


def block_data(db: Session, user_id: int | None, app_id: int, block_id: str,
               version: str = "live", options: dict[str, Any] | None = None) -> tuple[dict[str, Any], dict[str, Any] | None]:
    """(data for the block, audit details or None). Draft data only for people who can edit the app."""
    app, _ = _visible(db, user_id, app_id, "edit" if version == "draft" else "view")
    definition = version_definition(db, app, version)
    block = _find_block(definition, block_id)
    config = block.get("config") or {}
    queries = {q["id"]: q for q in definition.get("queries") or []}

    if block["type"] in OBJECT_BLOCKS:
        return object_block_data(db, user_id, app, block, options or {}), None
    if block["type"] == "chart":
        if config.get("source") == "query" and version == "draft":
            query = queries.get(config.get("query_id"))
            if query is not None and query["mode"] == "sql":
                require(db, user_id, app.workspace_id, "build.data.write")
        return chart_data(db, user_id, app, block, version, queries)
    if block["type"] == "approvals":
        return {"items": approvals_for(db, user_id, app.workspace_id, int(config.get("limit") or 20))}, None
    if block["type"] == "latest_result":
        return latest_result(db, app, config), None
    if block["type"] == "task_list":
        rows = tasks.list_tasks(db, user_id, app.workspace_id, status=config.get("status") or "active",
                                assignee=config.get("assignee") or None)
        return {"tasks": [tasks.task_to_dict(t) for t in rows[: int(config.get("limit") or 50)]]}, None
    if block["type"] == "metric" and config.get("count"):
        return {"value": _count(db, user_id, app, config["count"])}, None
    if block["type"] in ("table", "metric") and config.get("query_id"):
        query = queries.get(config["query_id"])
        if query is None:
            raise NotFound("The saved query for this block is gone.")
        if version == "draft" and query["mode"] == "sql":
            # draft SQL is ad-hoc SQL: same permission as "Try a query" on Company data
            require(db, user_id, app.workspace_id, "build.data.write")
        result, access = run_saved_query(db, user_id, app, query)
        audit = {"app_id": app.id, "block_id": block_id, "query_id": query["id"], "version": version,
                 **{k: v for k, v in access.items() if k not in ("record_ids",)}}
        if block["type"] == "metric":
            first = result["rows"][0] if result["rows"] else {}
            return {"value": next(iter(first.values()), None)}, audit
        return result, audit
    return {}, None


def check_new_sql(db: Session, user_id: int | None, workspace_id: int, old: dict[str, Any], new: dict[str, Any]) -> None:
    """Adding or changing a SQL query is ad-hoc SQL, so it needs build.data.write ("Try a query" on Company data)."""
    before = {q["id"]: (q.get("data_source_id"), q.get("sql")) for q in old.get("queries") or [] if q.get("mode") == "sql"}
    changed = [q for q in new.get("queries") or []
               if q.get("mode") == "sql" and q.get("sql") and before.get(q["id"]) != (q.get("data_source_id"), q.get("sql"))]
    if changed:
        require(db, user_id, workspace_id, "build.data.write")


def check_tables_exist(db: Session, definition: dict[str, Any]) -> None:
    """At publish: every "pick a table" query names a table and columns that exist."""
    for query in definition.get("queries") or []:
        if query.get("mode") == "table":
            source = db.get(DataSourceRecord, query["data_source_id"])
            if source is not None and source.deleted_at is None:
                query_sql(source, query)


def check_charts(db: Session, definition: dict[str, Any]) -> None:
    """At publish: a chart over a "pick a table" query names columns the query has."""
    queries = {q["id"]: q for q in definition.get("queries") or []}
    for page in definition.get("pages") or []:
        for row in page.get("rows") or []:
            for block in row.get("blocks") or []:
                config = block.get("config") or {}
                query = queries.get(config.get("query_id"))
                if block.get("type") != "chart" or config.get("source") != "query" or not query or query["mode"] != "table":
                    continue
                columns = query.get("columns") or []
                if not columns:
                    source = db.get(DataSourceRecord, query["data_source_id"])
                    tables = data_sources._columns_by_table(source.schema_cache) if source else {}
                    columns = next((cols for name, cols in tables.items() if name.lower() == query["table"].lower()), [])
                lowered = {c.lower() for c in columns}
                for name in (config.get("x"), config.get("y")):
                    if str(name).lower() not in lowered:
                        raise ServiceError(f"Chart '{block['id']}': the query '{query['name']}' has no column '{name}'.", 422)


def check_agents(db: Session, workspace_id: int, definition: dict[str, Any], complete: bool,
                 user_id: int | None = None, previous: dict[str, Any] | None = None) -> None:
    """Agents used by blocks must be in this workspace, and whoever places an agent in an app must be able to edit it
    (an app lets other people run it). To publish they must be published (and chat-capable).
    One message for "missing" and "no access", so saving never reveals that a private agent exists."""
    from ..models import GraphRecord
    from .authz import graph_access
    from .graphs import get_published_version
    from .app_blocks import agent_refs

    already = {agent_id for _, _, agent_id in agent_refs(previous or {})}
    for block, key, agent_id in agent_refs(definition):
        graph = db.get(GraphRecord, agent_id)
        usable = graph is not None and graph.deleted_at is None and graph.workspace_id == workspace_id
        if usable and agent_id not in already:  # newly placed: the builder needs edit access to the agent
            usable = graph_access(db, user_id, graph) in ("edit", "manage")
        if not usable:
            raise ServiceError("A block uses an agent you can't use here. Choose one you can edit.", 422)
        if not complete:
            continue
        published = get_published_version(db, graph)
        if published is None:
            raise ServiceError(f"Publish the agent '{graph.name}' first: apps run published agents only.", 422)
        if block["type"] == "agent_chat" and not any(
                n.get("type") == "chat_trigger" for n in (published.definition.get("nodes") or [])):
            raise ServiceError(f"The agent '{graph.name}' has no chat trigger, so it cannot be used in a chat block.", 422)


# ------------------------------------------------------------------ agents inside apps (slice 2)

def _block_agent(db: Session, user_id: int | None, app_id: int, block_id: str, version: str):
    """(app, block, agent) for an agent block, after every access check that applies to the viewer."""
    from ..models import GraphRecord
    from .authz import graph_access

    app, _ = _visible(db, user_id, app_id, "edit" if version == "draft" else "view")
    block = _find_block(version_definition(db, app, version), block_id)
    config = block.get("config") or {}
    agent_id = config.get("agent_id") if block["type"] in ("agent_form", "agent_chat") else config.get("row_action_agent_id")
    if not agent_id:
        raise NotFound("This block does not run an agent.")
    require(db, user_id, app.workspace_id, "apps.agents.run")
    graph = db.get(GraphRecord, agent_id)
    if graph is None or graph.deleted_at is not None or graph.workspace_id != app.workspace_id:
        raise NotFound("The agent for this block is gone.")
    if graph_access(db, user_id, graph) is None:
        raise Forbidden("You don't have access to the agent this block runs.")
    return app, block, graph


def agent_info(db: Session, user_id: int | None, app_id: int, block_id: str, version: str) -> dict[str, Any]:
    from .graphs import get_published_version
    from .registry import describe_definition

    _, block, graph = _block_agent(db, user_id, app_id, block_id, version)
    published = get_published_version(db, graph)
    nodes = (published.definition.get("nodes") or []) if published else []
    return {"agent": {"id": graph.id, "name": graph.name, "published_version": graph.published_version,
                      "paused": graph.paused_at is not None},
            "inputs": describe_definition(db, published.definition)["inputs"] if published else [],
            "chat": any(n.get("type") == "chat_trigger" for n in nodes)}


MAX_VALUE_CHARS, MAX_INPUT_BYTES, MAX_FIELDS = 4000, 32_000, 60


def _clean_input(raw: Any) -> dict[str, Any]:
    """Form and row input: a flat set of short values. No session id - that is not the browser's to choose."""
    if not isinstance(raw, dict):
        raise ServiceError("The input must be a set of fields.", 422)
    if len(raw) > MAX_FIELDS:
        raise ServiceError(f"Send at most {MAX_FIELDS} fields.", 422)
    clean: dict[str, Any] = {}
    for key, value in raw.items():
        key = str(key)[:63]
        if key == "session_id":
            continue
        if value is not None and not isinstance(value, (str, int, float, bool)):
            raise ServiceError(f"'{key}' must be text, a number or yes/no.", 422)
        if isinstance(value, str) and len(value) > MAX_VALUE_CHARS:
            raise ServiceError(f"'{key}' is too long (at most {MAX_VALUE_CHARS} characters).", 422)
        clean[key] = value
    if len(json.dumps(clean, default=str)) > MAX_INPUT_BYTES:
        raise ServiceError("The input is too large.", 422)
    return clean


async def start_agent_run(db: Session, user_id: int | None, app_id: int, block_id: str, version: str,
                          payload: dict[str, Any]) -> tuple[RunRecord, dict[str, Any]]:
    """Run the agent's published version as the viewer. Returns (run, audit details without the input)."""
    from .runs import start_run

    app, block, graph = _block_agent(db, user_id, app_id, block_id, version)
    if graph.published_version is None:
        raise ServiceError(f"Publish the agent '{graph.name}' first: apps run published agents only.", 409)
    if block["type"] == "agent_chat":
        message = str(payload.get("message") or "").strip()
        if not message:
            raise ServiceError("Type a message first.", 422)
        if len(message) > MAX_VALUE_CHARS:
            raise ServiceError(f"Keep the message under {MAX_VALUE_CHARS} characters.", 422)
        # The session is built here, never taken from the browser: one person's chat history is theirs alone.
        client_part = re.sub(r"[^A-Za-z0-9_-]", "", str(payload.get("session_id") or ""))[:40] or "default"
        run_input = {"message": message, "session_id": f"app:{app.id}:{block_id}:u{user_id}:{client_part}"}
    else:
        run_input = _clean_input(payload.get("input") or {})
    run = await start_run(db, graph, run_input, user_id=user_id, check_access=False, trigger_kind="app",
                          use_published=True, started_by=user_id)
    return run, {"app_id": app.id, "block_id": block_id, "agent_id": graph.id, "run_id": run.id,
                 "kind": block["type"], "fields": sorted(run_input)}


def read_agent_run(db: Session, user_id: int | None, app_id: int, block_id: str, run_id: int,
                   version: str) -> dict[str, Any]:
    _, _, graph = _block_agent(db, user_id, app_id, block_id, version)
    run = db.get(RunRecord, run_id)
    if run is None or run.graph_id != graph.id or run.trigger_kind != "app" or run.started_by != user_id:
        raise NotFound("Run not found.")
    return {"run_id": run.id, "status": run.status, "output": run.output, "error": (run.error or "")[:500] or None}


def check_objects(db: Session, workspace_id: int, definition: dict[str, Any]) -> None:
    """At publish: every object block names types, properties, links and actions the published ontology has."""
    from . import objects

    blocks = [b for page in definition.get("pages") or [] for row in page.get("rows") or []
              for b in row.get("blocks") or [] if b.get("type") in OBJECT_BLOCKS
              or (b.get("type") == "chart" and (b.get("config") or {}).get("source") == "objects")]
    if not blocks:
        return
    onto = objects._published(db, workspace_id)
    for block in blocks:
        config = block.get("config") or {}
        type_name = config.get("object_type")
        entry = (onto.get("types") or {}).get(type_name)
        if entry is None:
            raise ServiceError(f"Block '{block['id']}': there is no object type '{type_name}' in the published "
                               "ontology.", 422)
        pages = {page.get("path") for page in definition.get("pages") or []}
        if config.get("open_page") and config["open_page"] not in pages:
            raise ServiceError(f"Block '{block['id']}': this app has no page '{config['open_page']}'.", 422)
        if block["type"] == "object_related":
            try:
                end = path_types(onto, type_name, config.get("path"))[-1]
            except ServiceError as error:
                raise ServiceError(f"Block '{block['id']}': {error.message}", 422) from error
            entry, type_name = onto["types"][end], end  # its columns are the end type's properties
        for prop in config.get("properties") or []:
            if prop not in entry["properties"]:
                raise ServiceError(f"Block '{block['id']}': '{type_name}' has no property '{prop}'.", 422)
        if block["type"] == "chart":
            _check_object_chart(db, workspace_id, block, type_name, entry)
            continue
        names = {l["name"]: l for l in onto.get("links") or []}
        for link in config.get("links") or []:
            if link not in names or type_name not in (names[link]["from"], names[link]["to"]):
                raise ServiceError(f"Block '{block['id']}': '{type_name}' has no link '{link}'.", 422)
        actions = {a["name"]: a for a in entry.get("actions") or []}
        wanted = [*(config.get("row_actions") or []), *(config.get("actions") or [])]
        for name in wanted:
            if name not in actions:
                raise ServiceError(f"Block '{block['id']}': '{type_name}' has no action '{name}'.", 422)
            if actions[name]["kind"] != "update":
                raise ServiceError(f"Block '{block['id']}': '{name}' makes new {type_name}s; use an Object form for it.",
                                   422)
        if block["type"] == "object_form":
            action = actions.get(config.get("action"))
            if action is None or action["kind"] != "create":
                raise ServiceError(f"Block '{block['id']}': an Object form needs a 'create' action of '{type_name}' "
                                   f"(not '{config.get('action')}').", 422)


def _check_object_chart(db: Session, workspace_id: int, block: dict[str, Any], type_name: str,
                        entry: dict[str, Any]) -> None:
    from . import objects

    config = block.get("config") or {}
    for key in ("group_by", "filter_property"):
        prop = config.get(key)
        if prop and prop not in entry["properties"]:
            raise ServiceError(f"Block '{block['id']}': '{type_name}' has no property '{prop}'.", 422)
    record, mapping = objects._source(db, workspace_id, type_name, entry)
    if config.get("group_by") in objects.property_masks(entry, mapping, record):
        raise ServiceError(f"Block '{block['id']}': '{config['group_by']}' is masked, so it can't be grouped on.", 422)
    if config.get("bucket") and entry["properties"][config["group_by"]].get("type") not in ("date", "datetime"):
        raise ServiceError(f"Block '{block['id']}': only a date property can be counted per {config['bucket']}.", 422)


def run_block_action(db: Session, user_id: int | None, app_id: int, block_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    """An action from a published app: only one the block offers, as the person, with apps.actions.run."""
    from . import actions

    app, _ = _visible(db, user_id, app_id, "view")
    definition = version_definition(db, app, "live")
    block = _find_block(definition, block_id)
    config = block.get("config") or {}
    if block.get("type") not in OBJECT_BLOCKS:
        raise ServiceError("This block has no actions.", 422)
    offered = config.get("row_actions") or config.get("actions") or ([config["action"]] if config.get("action") else [])
    name = payload.get("action")
    if name not in offered:
        raise Forbidden("This block doesn't offer that action.")
    return actions.run(db, user_id, app.workspace_id, config.get("object_type"), name, payload.get("key"),
                       payload.get("inputs") or {}, app_id=app.id)


MAX_POINTS = 200
SMALL = 5  # chart values 1-4 are shown as "<5": a small count can identify a patient


def small_values(points: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Whole numbers above 0 and below 5 (small counts) never leave the server as numbers. Fractions (rates,
    averages) are not counts and are shown as they are."""
    return [{"x": p["x"], "y": None, "small": True}
            if p["y"] is not None and float(p["y"]).is_integer() and 0 < p["y"] < SMALL else p for p in points]


def _number(value: Any) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    import math

    if isinstance(value, int):
        return value
    try:
        number = float(value) if isinstance(value, float) else float(str(value).strip().replace("_", "!"))  # "1_000" is not a number here
    except (ValueError, OverflowError):
        return None
    if not math.isfinite(number):  # "nan", "inf", 1e999: not a value to draw
        return None
    return int(number) if number.is_integer() else number


def _x_kind(values: list[Any]) -> str:
    def is_time(v: Any) -> bool:
        if isinstance(v, (dt.date, dt.datetime)):
            return True
        try:
            dt.date.fromisoformat(str(v)[:10])
            return len(str(v)) >= 10
        except ValueError:
            return False
    present = [v for v in values if v not in (None, "")]
    return "time" if present and all(is_time(v) for v in present) else "category"


def chart_data(db: Session, user_id: int | None, app: AppRecord, block: dict[str, Any], version: str,
               queries: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    """Points for a chart block, plus the audit details (never values)."""
    config = block.get("config") or {}
    if config.get("source") != "query":
        return object_chart_data(db, user_id, app, block, version)
    query = queries.get(config.get("query_id"))
    if query is None:
        raise NotFound("The saved query for this chart is gone.")
    result, access = run_saved_query(db, user_id, app, query)
    columns = result.get("columns") or (list(result["rows"][0]) if result["rows"] else [])
    by_lower = {str(c).lower(): c for c in columns}
    picked = {}
    for axis in ("x", "y"):  # matched without regard to case, as the publish check does
        name = config.get(axis)
        if not name:
            raise ServiceError(f"Choose the column for {axis} in the chart's settings.", 422)
        if result["rows"] and str(name).lower() not in by_lower:
            raise ServiceError(f"The query has no column '{name}'.", 422)
        picked[axis] = by_lower.get(str(name).lower(), name)
    points, skipped = [], 0
    for row in result["rows"]:
        y = _number(row.get(picked["y"]))
        if y is None:
            skipped += 1
            continue
        x = row.get(picked["x"])
        points.append({"x": x.isoformat() if isinstance(x, (dt.date, dt.datetime)) else x, "y": y})
    truncated = len(points) > MAX_POINTS or bool(result.get("truncated"))
    points = points[:MAX_POINTS]
    audit = {"app_id": app.id, "block_id": block["id"], "query_id": query["id"], "version": version,
             "points": len(points), **{k: v for k, v in access.items() if k not in ("record_ids",)}}
    return ({"points": small_values(points), "truncated": truncated, "skipped": skipped,
             "x_kind": _x_kind([p["x"] for p in points]), "y_label": config["y"]}, audit)


def object_chart_data(db: Session, user_id: int | None, app: AppRecord, block: dict[str, Any],
                      version: str) -> tuple[dict[str, Any], dict[str, Any]]:
    """A chart counting business objects: the published ontology's rules, as an object table reads them."""
    from . import objects

    require(db, user_id, app.workspace_id, "build.data.view")  # as object tables and saved queries

    config = block.get("config") or {}
    type_name = config.get("object_type")
    request: dict[str, Any] = {"action": "count", "type": type_name, "group_by": config.get("group_by"),
                               "bucket": config.get("bucket") or None, "limit": config.get("limit") or 50}
    if config.get("last") and config.get("bucket"):
        request["last"] = config["last"]
    if config.get("filter_property"):
        request["filters"] = [{"property": config["filter_property"], "op": "=", "value": config.get("filter_value")}]
    reads: list = []
    result = objects.run_request(db, app.workspace_id, request, [type_name], reads)
    points = [{"x": g["key"], "y": g["count"], **({"small": True} if g.get("small") else {})} for g in result["groups"]]
    audit = {"app_id": app.id, "block_id": block["id"], "version": version, "object_type": type_name,
             "group_by": config.get("group_by"), "points": len(points)}
    return ({"points": points, "truncated": result["truncated"], "skipped": 0,
             "x_kind": "time" if result["bucket"] else "category",
             "y_label": f"Number of {type_name.replace('_', ' ')} records"}, audit)


# ---------------------------------------------------------------- Command center blocks (general, any industry)

def approvals_for(db: Session, user_id: int | None, workspace_id: int, limit: int = 20) -> list[dict[str, Any]]:
    """What waits for THIS viewer's decision: paused workflow runs they may approve, and record-change requests
    (Ontology actions) if they hold the approver permission. Decisions use the existing endpoints."""
    from ..models import GraphRecord, RunRecord
    from .authz import can_user_edit_graph
    from .permissions import role_has
    from .authz import get_user_role_in_workspace

    items: list[dict[str, Any]] = []
    runs = db.scalars(select(RunRecord).join(GraphRecord, GraphRecord.id == RunRecord.graph_id).where(
        GraphRecord.workspace_id == workspace_id, RunRecord.status == "paused").order_by(RunRecord.id.desc()).limit(200))
    for run in runs:
        waiting = (run.state or {}).get("waiting_for") or {}
        if not waiting.get("node_id") or not can_user_edit_graph(db, user_id, run.graph):
            continue
        items.append({"kind": "run", "id": run.id, "graph_id": run.graph_id, "node_id": waiting["node_id"],
                      "title": run.graph.name, "message": str(waiting.get("message") or "Approve this step?")[:500],
                      "created_at": run.created_at.isoformat() if run.created_at else None})
    role = get_user_role_in_workspace(db, user_id, workspace_id) if user_id is not None else "owner"
    if role and role_has(workspace_id, role, "apps.actions.approve"):
        from ..models import ActionRequestRecord

        for request in db.scalars(select(ActionRequestRecord).where(
                ActionRequestRecord.workspace_id == workspace_id, ActionRequestRecord.status == "pending")
                .order_by(ActionRequestRecord.id.desc()).limit(100)):
            items.append({"kind": "action", "id": request.id, "title": request.label or request.action,
                          "message": f"{request.object_type} {request.record_key or ''}".strip(),
                          "created_at": request.created_at.isoformat() if getattr(request, "created_at", None) else None})
    items.sort(key=lambda i: i.get("created_at") or "", reverse=True)
    return items[:limit]


def latest_result(db: Session, app: AppRecord, config: dict[str, Any]) -> dict[str, Any]:
    """The last successful run of the chosen workflow (in the app's workspace) - shown, never re-run."""
    from ..models import GraphRecord, RunRecord

    try:
        graph = db.get(GraphRecord, int(config.get("agent_id")))
    except (TypeError, ValueError):
        graph = None
    if graph is None or graph.workspace_id != app.workspace_id or graph.deleted_at is not None:
        raise NotFound("Choose the workflow for this block in its settings.")
    run = db.scalar(select(RunRecord).where(RunRecord.graph_id == graph.id, RunRecord.status == "success")
                    .order_by(RunRecord.id.desc()).limit(1))
    if run is None:
        return {"workflow": graph.name, "text": None, "finished_at": None}
    output = run.output
    text = output.get("text") if isinstance(output, dict) and isinstance(output.get("text"), str) else output
    return {"workflow": graph.name, "run_id": run.id, "text": text if isinstance(text, str) else None,
            "data": None if isinstance(text, str) else output,
            "finished_at": (run.updated_at or run.created_at).isoformat() if (run.updated_at or run.created_at) else None,
            "citations": output.get("citations") if isinstance(output, dict) else None}
