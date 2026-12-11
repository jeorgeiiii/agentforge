"""Block types for the App builder (PRD A-02) and validation of an app definition.

Each block type declares its settings as a JSON schema. The web inspector draws its form from that schema, so a new
block type needs no new inspector code. `"x-ref": "query"` marks a field that picks one of the app's saved queries.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from typing import Any

from agentforge_core.registry import _validate

from .common import ServiceError
from .data_sources import check_read_only_sql

SLUG = re.compile(r"^[a-z0-9][a-z0-9-]{1,59}$")
IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,62}(\.[A-Za-z_][A-Za-z0-9_]{0,62})?$")
WIDTHS = (3, 4, 6, 8, 12)
COUNTS = ("open_tasks", "runs_today", "failed_runs_today")
MAX_PAGES, MAX_ROWS, MAX_BLOCKS_PER_ROW, MAX_QUERIES = 30, 40, 4, 50


@dataclass(frozen=True)
class BlockType:
    type: str
    label: str
    description: str
    settings_schema: dict[str, Any]
    data: str  # none | query | tasks | count


def _schema(props: dict[str, Any], required: list[str] | None = None) -> dict[str, Any]:
    return {"type": "object", "properties": props, "required": required or []}


TITLE = {"type": "string", "title": "Title", "maxLength": 120}
QUERY = {"type": "string", "title": "Data", "x-ref": "query"}
AGENT = {"type": "integer", "title": "Agent", "x-ref": "agent", "description": "A published agent"}
OBJECT_TYPE = {"type": "string", "title": "Object type", "x-ref": "object_type", "maxLength": 63,
               "description": "From the Ontology page (published)"}
NAMES = {"type": "array", "items": {"type": "string", "maxLength": 63}, "maxItems": 30}

BLOCK_TYPES: dict[str, BlockType] = {b.type: b for b in (
    BlockType("text", "Text", "A heading and a few lines of text", _schema({
        "markdown": {"type": "string", "title": "Text", "format": "markdown", "maxLength": 5000},
    }, ["markdown"]), "none"),
    BlockType("metric", "Metric", "One number with a label", _schema({
        "label": {"type": "string", "title": "Label", "maxLength": 80},
        "query_id": {**QUERY, "description": "The first column of the first row is shown"},
        "count": {"type": "string", "title": "Or a built-in count", "enum": list(COUNTS)},
        "format": {"type": "string", "title": "Format", "enum": ["number", "money", "percent"]},
    }, ["label"]), "count"),
    BlockType("table", "Table", "Rows from a saved query, with search and paging", _schema({
        "title": TITLE, "query_id": QUERY,
        "page_size": {"type": "integer", "title": "Rows per page", "minimum": 5, "maximum": 100},
        "searchable": {"type": "boolean", "title": "Show a search box"},
        "row_action_agent_id": {**AGENT, "title": "Button on each row runs", "description": "The agent gets the row's values"},
        "row_action_label": {"type": "string", "title": "Row button label", "maxLength": 40},
    }, ["query_id"]), "query"),
    BlockType("task_list", "Task list", "Open tasks from the Inbox", _schema({
        "title": TITLE,
        "assignee": {"type": "string", "title": "Only tasks for (person or role)", "maxLength": 120},
        "status": {"type": "string", "title": "Which tasks", "enum": ["active", "all"]},
        "limit": {"type": "integer", "title": "How many", "minimum": 1, "maximum": 100},
    }), "tasks"),
    BlockType("approvals", "Approvals", "Workflow steps and record changes waiting for MY decision (approve / reject "
              "here)", _schema({
        "title": TITLE,
        "limit": {"type": "integer", "title": "How many", "minimum": 1, "maximum": 50},
    }), "approvals"),
    BlockType("latest_result", "Latest result", "The last answer of a workflow - e.g. this morning's briefing made by a "
              "schedule. Shown as it is; opening the page never runs the workflow again", _schema({
        "title": TITLE, "agent_id": {**AGENT, "title": "Workflow"},
    }, ["agent_id"]), "latest"),
    BlockType("agent_form", "Agent form", "Fields for an agent's inputs, then its answer", _schema({
        "title": TITLE, "agent_id": AGENT,
        "submit_label": {"type": "string", "title": "Button label", "maxLength": 40},
        "show_output": {"type": "boolean", "title": "Show the agent's answer"},
    }, ["agent_id"]), "agent"),
    BlockType("object_table", "Object table", "Business objects (referrals, patients …) with search and row actions",
              _schema({
                  "title": TITLE, "object_type": OBJECT_TYPE,
                  "properties": {**NAMES, "title": "Columns (properties)", "x-ref": "object_properties"},
                  "searchable": {"type": "boolean", "title": "Show a search box"},
                  "page_size": {"type": "integer", "title": "Rows", "minimum": 5, "maximum": 100},
                  "open_page": {"type": "string", "title": "Clicking a row opens page (path)", "maxLength": 60},
                  "row_actions": {**NAMES, "title": "Buttons on each row (actions)", "x-ref": "object_actions"},
              }, ["object_type", "properties"]), "objects"),
    BlockType("object_detail", "Record page", "One object with its linked records and actions; the record comes "
              "from the page address (?key=…)", _schema({
                  "title": TITLE, "object_type": OBJECT_TYPE,
                  "properties": {**NAMES, "title": "Fields (properties)", "x-ref": "object_properties"},
                  "links": {**NAMES, "title": "Linked records (links)", "x-ref": "object_links"},
                  "actions": {**NAMES, "title": "Buttons (actions)", "x-ref": "object_actions"},
              }, ["object_type", "properties"]), "objects"),
    BlockType("object_form", "Object form", "A form that makes a new object through a 'create' action", _schema({
        "title": TITLE, "object_type": OBJECT_TYPE,
        "action": {"type": "string", "title": "Action", "x-ref": "object_action", "maxLength": 63},
        "submit_label": {"type": "string", "title": "Button label", "maxLength": 40},
    }, ["object_type", "action"]), "objects"),
    BlockType("chart", "Chart", "Bars or a line: from a saved query, or counting business objects", _schema({
        "title": TITLE,
        "kind": {"type": "string", "title": "Chart", "enum": ["bar", "line"]},
        "source": {"type": "string", "title": "Data from", "enum": ["query", "objects"]},
        "query_id": {**QUERY, "description": "Saved query (it does the grouping)", "x-show-when": {"source": "query"}},
        "x": {"type": "string", "title": "Column along the bottom (X)", "maxLength": 130, "x-show-when": {"source": "query"}},
        "y": {"type": "string", "title": "Column for the value (Y)", "maxLength": 130, "x-show-when": {"source": "query"}},
        "object_type": {**OBJECT_TYPE, "title": "Object type to count", "x-show-when": {"source": "objects"}},
        "group_by": {"type": "string", "title": "Group by (property)", "x-ref": "object_property", "maxLength": 63, "x-show-when": {"source": "objects"}},
        "bucket": {"type": "string", "title": "For a date: per", "enum": ["", "day", "week", "month"], "x-show-when": {"source": "objects"}},
        "last": {"type": "integer", "title": "Only the last … days/weeks/months", "minimum": 1, "maximum": 100, "x-show-when": {"source": "objects"}},
        "filter_property": {"type": "string", "title": "Only where (property)", "x-ref": "object_property", "maxLength": 63, "x-show-when": {"source": "objects"}},
        "filter_value": {"type": "string", "title": "… equals", "maxLength": 200, "x-show-when": {"source": "objects"}},
        "limit": {"type": "integer", "title": "Most groups", "minimum": 1, "maximum": 100, "x-show-when": {"source": "objects"}},
    }, ["kind", "source"]), "chart"),
    BlockType("object_search", "Search", "Find business objects by meaning and words (graph search)", _schema({
        "title": TITLE, "object_type": OBJECT_TYPE,
        "properties": {**NAMES, "title": "Columns (properties)", "x-ref": "object_properties"},
        "open_page": {"type": "string", "title": "Clicking a row opens page (path)", "maxLength": 60},
        "placeholder": {"type": "string", "title": "Placeholder", "maxLength": 80},
        "limit": {"type": "integer", "title": "Most results", "minimum": 1, "maximum": 50},
    }, ["object_type", "properties"]), "objects"),
    BlockType("object_related", "Related", "Records 1-3 links away from the page's record (graph); the record comes "
              "from the page address (?key=…)", _schema({
                  "title": TITLE, "object_type": {**OBJECT_TYPE, "title": "The page's object type"},
                  "path": {**NAMES, "title": "Follow these links (in order)", "x-ref": "object_path",
                           "minItems": 1, "maxItems": 3},
                  "properties": {**NAMES, "title": "Columns (of the records at the end)",
                                 "x-ref": "object_path_properties"},
                  "open_page": {"type": "string", "title": "Clicking a row opens page (path)", "maxLength": 60},
                  "limit": {"type": "integer", "title": "Most records", "minimum": 1, "maximum": 50},
              }, ["object_type", "path", "properties"]), "objects"),
    BlockType("agent_chat", "Agent chat", "A chat with an agent that has a chat trigger", _schema({
        "title": TITLE, "agent_id": AGENT,
        "placeholder": {"type": "string", "title": "Placeholder", "maxLength": 80},
    }, ["agent_id"]), "agent"),
)}

AGENT_KEYS = ("agent_id", "row_action_agent_id")


def agent_refs(definition: dict[str, Any]) -> list[tuple[dict[str, Any], str, int]]:
    """(block, config key, agent id) for every agent a definition uses."""
    refs = []
    for page in definition.get("pages") or []:
        for row in page.get("rows") or []:
            for block in row.get("blocks") or []:
                for key in AGENT_KEYS:
                    value = (block.get("config") or {}).get(key)
                    if isinstance(value, int) and not isinstance(value, bool):
                        refs.append((block, key, value))
    return refs

QUERY_SCHEMA = _schema({
    "id": {"type": "string", "maxLength": 40},
    "name": {"type": "string", "maxLength": 80},
    "data_source_id": {"type": "integer"},
    "mode": {"type": "string", "enum": ["table", "sql"]},
    "table": {"type": "string", "maxLength": 130},
    "columns": {"type": "array", "items": {"type": "string", "maxLength": 63}},
    "sql": {"type": "string", "maxLength": 8000},
    "limit": {"type": "integer", "minimum": 1, "maximum": 500},
}, ["id", "name", "data_source_id", "mode"])


def block_types() -> list[dict[str, Any]]:
    return [asdict(b) for b in BLOCK_TYPES.values()]


def default_definition() -> dict[str, Any]:
    return {"pages": [{"id": "p1", "title": "Home", "path": "home", "rows": []}], "queries": []}


TEMPLATES = ("blank", "command_center")


def command_center_definition(important_types: list[tuple[str, str]]) -> dict[str, Any]:
    """A general Command center - for a physician, a CFO, a sales lead ...: today's result, numbers, MY approvals and
    tasks, and the company's most important business objects (from the Ontology's critical/high priorities). The
    builder then picks the briefing workflow and the chat agent - nothing here is industry-specific."""
    rows: list[dict[str, Any]] = [
        {"id": "r1", "blocks": [{"id": "b1", "type": "text", "width": 12, "config": {
            "markdown": "## Command center\nToday's briefing, what needs your decision, and your open work."}}]},
        {"id": "r2", "blocks": [
            {"id": "b2", "type": "latest_result", "width": 8, "config": {"title": "Today's briefing"}},
            {"id": "b3", "type": "metric", "width": 4, "config": {"label": "Open tasks", "count": "open_tasks"}}]},
        {"id": "r3", "blocks": [
            {"id": "b4", "type": "approvals", "width": 6, "config": {"title": "Waiting for my decision", "limit": 20}},
            {"id": "b5", "type": "task_list", "width": 6, "config": {"title": "My open tasks", "status": "active", "limit": 20}}]},
    ]
    for index, (type_name, label) in enumerate(important_types[:2], 1):
        rows.append({"id": f"r{3 + index}", "blocks": [{"id": f"o{index}", "type": "object_table", "width": 12,
                                                        "config": {"title": label, "object_type": type_name}}]})
    rows.append({"id": "r9", "blocks": [
        {"id": "b9", "type": "metric", "width": 4, "config": {"label": "Runs today", "count": "runs_today"}},
        {"id": "b10", "type": "metric", "width": 4, "config": {"label": "Failed runs today", "count": "failed_runs_today"}},
        {"id": "b11", "type": "agent_chat", "width": 4, "config": {"title": "Ask"}}]})
    return {"pages": [{"id": "p1", "title": "Command center", "path": "home", "rows": rows}], "queries": []}


def _fail(message: str) -> None:
    raise ServiceError(message, 422)


def check_slug(slug: str, what: str = "slug") -> str:
    slug = (slug or "").strip()
    if not SLUG.match(slug):
        _fail(f"The {what} must be 2 to 60 lowercase letters, numbers or dashes, starting with a letter or number.")
    return slug


def check_query(query: dict[str, Any], complete: bool = True) -> None:
    errors: list[str] = []
    _validate(query, QUERY_SCHEMA, f"query {query.get('id', '?')}", errors)
    if errors:
        _fail(errors[0])
    if query["mode"] == "sql":
        if not query.get("sql") and not complete:
            return  # still being written; publish needs it
        if not query.get("sql"):
            _fail(f"Query '{query['name']}' needs its SQL.")
        try:
            check_read_only_sql(query["sql"])
        except ServiceError as error:
            _fail(f"Query '{query['name']}': {error.message}")
    else:
        if not query.get("table") and not complete:
            return
        if not IDENT.match(str(query.get("table") or "")):
            _fail(f"Query '{query['name']}' needs a table name (letters, numbers and _ only).")
        bad = [c for c in query.get("columns") or [] if not IDENT.match(c) or "." in c]
        if bad:
            _fail(f"Query '{query['name']}' has column names that are not allowed: {', '.join(bad)}.")


def validate_definition(definition: Any, *, complete: bool = True) -> dict[str, Any]:
    """Raise a 422 naming the first problem, or return the definition unchanged.

    Safety checks (block types, widths, paths, read-only SQL) always run. `complete=False` is for drafts: a block may
    still be missing required settings while someone builds it; publishing needs `complete=True`."""
    if not isinstance(definition, dict) or not isinstance(definition.get("pages"), list):
        _fail("The app definition needs a list of pages.")
    queries = definition.get("queries") or []
    if not isinstance(queries, list) or len(queries) > MAX_QUERIES:
        _fail(f"An app can have up to {MAX_QUERIES} saved queries.")
    query_ids: set[str] = set()
    for query in queries:
        if not isinstance(query, dict):
            _fail("Each saved query must be an object.")
        check_query(query, complete)
        if query["id"] in query_ids:
            _fail(f"Two saved queries share the id '{query['id']}'.")
        query_ids.add(query["id"])
    pages = definition["pages"]
    if not pages or len(pages) > MAX_PAGES:
        _fail(f"An app needs 1 to {MAX_PAGES} pages.")
    paths: set[str] = set()
    ids: set[str] = set()
    for page in pages:
        if not isinstance(page, dict) or not str(page.get("title") or "").strip():
            _fail("Each page needs a title.")
        path = check_slug(str(page.get("path") or ""), "page path")
        if path in paths:
            _fail(f"Two pages use the path '{path}'. Each page path must be different.")
        paths.add(path)
        rows = page.get("rows") or []
        if len(rows) > MAX_ROWS:
            _fail(f"A page can have up to {MAX_ROWS} rows.")
        for row in rows:
            blocks = row.get("blocks") or []
            if len(blocks) > MAX_BLOCKS_PER_ROW:
                _fail(f"A row can hold up to {MAX_BLOCKS_PER_ROW} blocks.")
            if sum(int(b.get("width") or 0) for b in blocks) > 12:
                _fail(f"The blocks in a row on page '{page['title']}' are wider than 12 columns.")
            for block in blocks:
                bid, btype = str(block.get("id") or ""), block.get("type")
                if not bid or bid in ids:
                    _fail("Each block needs its own id.")
                ids.add(bid)
                if btype not in BLOCK_TYPES:
                    _fail(f"'{btype}' is not a block type. Use one of: {', '.join(BLOCK_TYPES)}.")
                if block.get("width") not in WIDTHS:
                    _fail(f"Block width must be one of {', '.join(map(str, WIDTHS))} (got {block.get('width')}).")
                config = block.get("config") or {}
                errors: list[str] = []
                schema = BLOCK_TYPES[btype].settings_schema
                _validate(config, schema if complete else {**schema, "required": []}, f"{BLOCK_TYPES[btype].label} block", errors)
                if errors:
                    _fail(errors[0])
                ref = config.get("query_id")
                if complete and ref and ref not in query_ids:
                    _fail(f"{BLOCK_TYPES[btype].label} block uses a saved query that does not exist ('{ref}').")
                if complete and btype == "metric" and not (ref or config.get("count")):
                    _fail("A metric block needs a saved query or a built-in count.")
                if complete and btype == "chart":
                    if config.get("source") == "query":
                        if not ref:
                            _fail("A chart from a query needs a saved query.")
                        if not config.get("x") or not config.get("y"):
                            _fail("A chart from a query needs a column for x and one for y.")
                    elif not config.get("object_type") or not config.get("group_by"):
                        _fail("A chart of business objects needs an object type and a property to group by.")
    return definition
