"""Object requests (ontology slice 3a): agents ask for business objects by name, never in SQL.

    {"action": "find", "type": "referral", "filters": [{"property": "status", "op": "=", "value": "open"}],
     "order": "-sent_on", "limit": 20}
    {"action": "get", "type": "patient", "key": "P-104"}
    {"action": "related", "type": "patient", "key": "P-104", "link": "referral_patient"}

Each request becomes ONE read-only SELECT on the table the published ontology maps the type to. Property names, the
operator and the order are checked against the ontology (never pasted from the request); every value is a bound
parameter. The query runs through data_sources.run_query (read-only connection, row limits).

Masking happens HERE, per property, after the query: a property gets the stricter of its own ontology mask and the
database's mask for its column; a computed property (an expression) that mentions a masked column is hidden. So a
mask follows the property whatever the column or expression behind it. A block may only use the types it was built
with.
"""

from __future__ import annotations

import json
import re
from typing import Any

from sqlalchemy.orm import Session

from ..models import DataSourceRecord
from .common import Forbidden, ServiceError

class GraphStale(ServiceError):
    """A type's masks changed and its graph copy is being rebuilt (search waits for it)."""

    def __init__(self, type_name: str) -> None:
        super().__init__(f"'{type_name}' is being updated after a masking change; try again in a few minutes.", 409)


OPERATORS = ("=", "!=", "<", "<=", ">", ">=", "contains", "in", "is_null")
ACTIONS = ("describe", "find", "get", "related", "search", "connections", "count")
MAX_STEPS = 3
MAX_RESULTS = 200
MAX_IN = 500
DEFAULT_LIMIT = 50
_PLAIN = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
# stricter first: when two rules apply to one value, the stricter one wins
from agentforge_core.masking import MASK_STRENGTH  # noqa: E402  (one table, shared with discovery)


def stricter(*modes: str | None) -> str | None:
    present = [m for m in modes if m]
    return max(present, key=lambda m: MASK_STRENGTH.get(m, 0)) if present else None
_TABLE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*(\.[A-Za-z_][A-Za-z0-9_]*)?$")


def _quote(name: str, kind: str) -> str:
    if kind == "mysql":
        return "`" + name.replace("`", "``") + "`"
    return '"' + name.replace('"', '""') + '"'


def _real_columns(record: DataSourceRecord, table: str) -> list[str]:
    """The table's real column names, from the database's stored schema (Discover / Test connection)."""
    short = str(table or "").split(".")[-1].lower()
    for entry in (record.schema_cache or {}).get("tables") or []:
        if str(entry.get("name") or "").split(".")[-1].lower() == short:
            return [str(c.get("name")) for c in entry.get("columns") or []]
    return []


def _is_name(mapping: dict[str, Any], column: str) -> bool:
    """A column NAME (quoted) rather than an owner-written expression: plain names, and real columns whose names
    have spaces or symbols (e.g. "Academic Year", "Free Meal Count (K-12)")."""
    return bool(_PLAIN.match(column)) or column in (mapping.get("_names") or ())


def _published(db: Session, workspace_id: int) -> dict[str, Any]:
    from .ontology import ensure_for_workspace, published_definition

    definition = published_definition(db, ensure_for_workspace(db, workspace_id))
    if not definition:
        raise ServiceError("This workspace has no published ontology yet.", 422)
    return definition


def _type(definition: dict[str, Any], name: Any, allowed: list[str]) -> dict[str, Any]:
    if not isinstance(name, str) or name not in definition["types"]:
        raise ServiceError(f"There is no object type called '{name}'. Known types: "
                           f"{', '.join(sorted(t for t in definition['types'] if t in allowed)) or 'none'}.", 422)
    if name not in allowed:
        raise Forbidden(f"This block may not read '{name}'. Add it to the block's object types.")
    return definition["types"][name]


def _source(db: Session, workspace_id: int, type_name: str, entry: dict[str, Any]) -> tuple[DataSourceRecord, dict]:
    for mapping in entry.get("mappings") or []:  # the first mapping that still points at a live database here
        record = db.get(DataSourceRecord, mapping["data_source_id"])
        if record is not None and record.deleted_at is None and record.workspace_id == workspace_id:
            # a copy that also knows the table's real column names (see _is_name); the definition stays as it is
            return record, {**mapping, "_names": _real_columns(record, mapping.get("table", ""))}
    raise ServiceError(f"'{type_name}' is not in any database yet. Map it on the Ontology page.", 422)


def _column(mapping: dict[str, Any], prop: Any, type_name: str, kind: str) -> str:
    if not isinstance(prop, str) or prop not in mapping["columns"]:
        raise ServiceError(f"'{type_name}' has no property '{prop}' in this database. Its properties: "
                           f"{', '.join(sorted(mapping['columns']))}.", 422)
    column = mapping["columns"][prop]
    return _quote(column, kind) if _is_name(mapping, column) else f"({column})"  # else an owner-written expression


def _filters(raw: Any) -> list[dict[str, Any]]:
    if raw is None:
        return []
    if isinstance(raw, dict):  # shorthand: {"status": "open"}
        return [{"property": k, "op": "=", "value": v} for k, v in raw.items()]
    if isinstance(raw, list) and all(isinstance(f, dict) for f in raw):
        return raw
    raise ServiceError("filters must be a list of {property, op, value} (or {property: value}).", 422)


def _where(filters: list[dict[str, Any]], mapping: dict[str, Any], type_name: str, kind: str,
           params: dict[str, Any]) -> list[str]:
    parts = []
    for item in filters[:20]:
        if isinstance(item.get("any"), list):  # a group: any one of these (a search box over several properties)
            group = [g for g in item["any"][:10] if isinstance(g, dict) and "any" not in g]
            if group:
                parts.append("(" + " OR ".join(_where(group, mapping, type_name, kind, params)) + ")")
            continue
        column = _column(mapping, item.get("property"), type_name, kind)
        op, value = item.get("op", "="), item.get("value")
        if op not in OPERATORS:
            raise ServiceError(f"Unknown operator '{op}'. Use one of {', '.join(OPERATORS)}.", 422)
        name = f"p{len(params)}"
        if op == "is_null":
            parts.append(f"{column} IS {'' if value in (True, None, 'true') else 'NOT '}NULL")
        elif op == "in":
            if not isinstance(value, list) or not value:
                raise ServiceError("'in' needs a list of values.", 422)
            if len(value) > MAX_IN:
                raise ServiceError(f"'in' takes up to {MAX_IN} values.", 422)
            names = []
            for v in value:
                key = f"p{len(params)}"
                params[key] = v
                names.append(f":{key}")
            parts.append(f"{column} IN ({', '.join(names)})")
        elif op == "contains":  # as text on every database ('!' escapes: a backslash breaks MySQL's default mode)
            text_value = str(value or "").replace("!", "!!").replace("%", "!%").replace("_", "!_")
            params[name] = f"%{text_value.lower()}%"
            as_text = f"CAST({column} AS {'CHAR' if kind == 'mysql' else 'TEXT'})"
            parts.append(f"LOWER({as_text}) LIKE :{name} ESCAPE '!'")
        else:
            params[name] = value
            parts.append(f"{column} {op} :{name}")
    return parts


def _order(raw: Any, mapping: dict[str, Any], type_name: str, kind: str) -> str:
    if not raw:
        return ""
    items = raw if isinstance(raw, list) else [raw]
    parts = []
    for item in items[:3]:
        if not isinstance(item, str):
            raise ServiceError("order is a property name, with '-' in front for newest/largest first.", 422)
        desc = item.startswith("-")
        column = _column(mapping, item.lstrip("-"), type_name, kind)
        # empty values last, on EVERY database: Postgres would put NULLs first in "largest first", SQLite and MySQL
        # first in "smallest first" - so "top 5" never means "5 empty rows"
        if kind == "mysql":
            parts.append(f"({column} IS NULL), {column}{' DESC' if desc else ''}")
        else:
            parts.append(f"{column}{' DESC' if desc else ''} NULLS LAST")
    return " ORDER BY " + ", ".join(parts)


MAX_PAGE_OFFSET = 100_000   # deeper than this with a custom sort: narrow the filters instead


def _page_marker(type_name: str, **position: Any) -> str:
    """An opaque, encrypted "next page" marker: {"a": last key} (pages in key order) or {"o": offset} (custom sort).
    Encrypted because a key may be a masked value, and so it can't be altered."""
    from .credentials import encrypt_value

    return encrypt_value(json.dumps({"t": type_name, **position}, default=str))


def _read_page(raw: Any, type_name: str) -> dict[str, Any] | None:
    if raw in (None, ""):
        return None
    from .credentials import decrypt_value

    try:
        page = json.loads(decrypt_value(str(raw)))
    except Exception as error:   # noqa: BLE001 - any broken or foreign marker
        raise ServiceError("That page marker is not valid. Ask again without 'page' to start from the first page.",
                           422) from error
    if not isinstance(page, dict) or page.get("t") != type_name:
        raise ServiceError(f"That page marker belongs to another request, not to '{type_name}'.", 422)
    if "o" in page and (not isinstance(page["o"], int) or not 0 <= page["o"] <= MAX_PAGE_OFFSET):
        raise ServiceError("That page marker is not valid. Narrow the filters instead.", 422)
    return page


def compile_find(record: DataSourceRecord, mapping: dict[str, Any], type_name: str, filters: list[dict[str, Any]],
                 order: Any, limit: Any, *, key_in: tuple[str, list[str]] | None = None, key_prop: str | None = None,
                 after: Any = None, offset: int = 0) -> tuple[str, dict[str, Any], dict[str, str]]:
    """SQL, params, and result column -> property. Plain columns keep their own names in the result so the
    database's masking (by column name) applies; they are renamed to properties afterwards."""
    kind = record.kind
    table = mapping["table"]
    if not _TABLE.match(table):
        raise ServiceError(f"The table name '{table}' for '{type_name}' is not a plain table name.", 422)
    select, rename = [], {}  # result column -> the properties it fills (one column may serve two properties)
    for prop, column in mapping["columns"].items():
        if _is_name(mapping, column):
            if column not in rename:
                select.append(_quote(column, kind))
            rename.setdefault(column, []).append(prop)
        else:
            alias = f"x_{prop}"
            select.append(f"({column}) AS {_quote(alias, kind)}")
            rename[alias] = [prop]
    if not select:
        raise ServiceError(f"The mapping of '{type_name}' has no columns.", 422)
    params: dict[str, Any] = {}
    where = _where(filters, mapping, type_name, kind, params)
    if mapping.get("where"):
        where.insert(0, f"({mapping['where']})")
    if key_in is not None:  # internal: records by key, as text (keys come back from the graph copy as text)
        prop, values = key_in
        names = []
        for value in values[:MAX_IN]:
            names.append(f":k{len(names)}")
            params[f"k{len(names) - 1}"] = str(value)
        column = _column(mapping, prop, type_name, kind)
        where.append(f"CAST({column} AS {'CHAR' if kind == 'mysql' else 'TEXT'}) IN ({', '.join(names) or 'NULL'})")
    wanted = find_limit(record, limit)
    ordering = _order(order, mapping, type_name, kind)
    if key_prop and key_prop in mapping["columns"]:
        key_column = _column(mapping, key_prop, type_name, kind)
        if after is not None:   # paging in key order: the rows after the last one already returned
            params["after_key"] = after
            where.append(f"{key_column} > :after_key")
        # the key settles ties (custom sort) or is the order itself: every page has a fixed, repeatable order
        ordering = f"{ordering}, {key_column}" if ordering else f" ORDER BY {key_column}"
    # one row MORE than wanted: run_query(..., max_rows=wanted) then sees it and reports "truncated" (more exist)
    sql = (f"SELECT {', '.join(select)} FROM {'.'.join(_quote(p, kind) for p in table.split('.'))}"
           + (f" WHERE {' AND '.join(where)}" if where else "") + ordering
           + f" LIMIT {wanted + 1}" + (f" OFFSET {int(offset)}" if offset else ""))
    return sql, params, rename


def find_limit(record: DataSourceRecord, limit: Any) -> int:
    """How many rows a find returns at most: the request's limit (default 50), capped by the database's max rows."""
    try:
        wanted = int(limit) if limit not in (None, "") else DEFAULT_LIMIT
    except (TypeError, ValueError) as error:
        raise ServiceError("limit must be a whole number.", 422) from error
    return max(1, min(wanted, record.max_rows))


def check_masked_use(filters: list[dict[str, Any]], order: Any, masks: dict[str, str], type_name: str) -> None:
    """A masked property may only be matched as a whole value (=): partial matches, ranges, lists, null checks and
    ordering would let someone work its value out piece by piece."""
    def refuse(prop: str) -> None:
        raise ServiceError(f"'{prop}' of '{type_name}' is masked: only a whole-value match (=) is allowed.", 422)

    for item in filters[:20]:
        if isinstance(item.get("any"), list):
            for member in item["any"][:10]:
                if isinstance(member, dict) and member.get("property") in masks:
                    refuse(member["property"])
            continue
        if item.get("property") in masks and item.get("op", "=") != "=":
            refuse(item["property"])
    for name in (order if isinstance(order, list) else [order] if order else [])[:3]:
        if isinstance(name, str) and name.lstrip("-") in masks:
            refuse(name.lstrip("-"))


def property_masks(entry: dict[str, Any], mapping: dict[str, Any], record: DataSourceRecord) -> dict[str, str]:
    """property -> mask: the stricter of the property's own mask and the database's mask for its column; a
    computed property that mentions a masked column is hidden."""
    db_masks = {k.lower(): v for k, v in ((record.dictionary or {}).get("masking") or {}).items()}
    masks = {}
    for prop, column in mapping["columns"].items():
        own = entry["properties"].get(prop, {}).get("mask")
        if _PLAIN.match(column):
            mode = stricter(own, db_masks.get(column.lower()))
        else:
            words = {w.lower() for w in re.findall(r"[A-Za-z_][A-Za-z0-9_]*", column)}
            mode = stricter(own, "hide" if words & set(db_masks) else None)
        if mode:
            masks[prop] = mode
    return masks


def _find(db: Session, workspace_id: int, definition: dict[str, Any], type_name: str, filters: list, order: Any,
          limit: Any, allowed: list[str], reads: list | None = None, *, raw: bool = False,
          key_in: list[str] | None = None, with_keys: bool = False, page: Any = None) -> dict[str, Any]:
    """`reads` collects (database, sql, result) for the field-access audit. `raw` (internal use only: the key of a
    linked object) skips masking. `page`: the "next_page" marker of the previous answer."""
    from agentforge_core.masking import mask_rows

    from .data_sources import parse_today, run_query

    entry = _type(definition, type_name, allowed)
    record, mapping = _source(db, workspace_id, type_name, entry)
    if not raw:
        check_masked_use(filters, order, property_masks(entry, mapping, record), type_name)
    key = entry.get("key")
    # paging: in key order -> continue AFTER the last key (nothing skipped or repeated); custom sort -> by position
    by_key = not order or order in (key, [key])
    position = _read_page(page, type_name)
    if position is not None and (("a" in position) != by_key):
        raise ServiceError("That page marker was made for a different sort. Ask again with the same 'order' as the "
                           "first page.", 422)
    sql, params, rename = compile_find(record, mapping, type_name, filters, order, limit,
                                       key_in=None if key_in is None else (key or "id", key_in), key_prop=key,
                                       after=(position or {}).get("a"), offset=(position or {}).get("o", 0))
    # max_rows = the find's limit: the query asks for one more, so "truncated" is true when more records exist
    result = run_query(record, sql, params, find_limit(record, limit), unmasked=True)  # masked below, per property
    rows = [{prop: value for column, value in row.items() for prop in rename.get(column, [column])}
            for row in result["rows"]]
    keys = [str(r.get(entry.get("key") or "id")) for r in rows] if with_keys else None  # internal: before masking
    next_page = None
    if result.get("truncated") and rows and key:   # the marker holds the REAL last key (encrypted), before masking
        next_page = (_page_marker(type_name, a=rows[-1].get(key)) if by_key
                     else _page_marker(type_name, o=(position or {}).get("o", 0) + len(rows)))
    masked = [] if raw else mask_rows(rows, property_masks(entry, mapping, record),
                                      parse_today(record.dictionary or {}))
    if reads is not None:
        reads.append((record, sql, {**result, "masked_columns": masked}))
    found = {"type": type_name, "rows": rows, "row_count": len(rows), "truncated": result.get("truncated", False),
             **({"next_page": next_page} if next_page else {}),
             "source": record.name, "masked_columns": masked,
             "key_property": entry.get("key")}   # lets the worker check an agent's [type:key] citations
    if keys is not None:
        found["keys"] = keys  # never returned to people or agents: search/connections pop it
    return found


def _key_filter(entry: dict[str, Any], type_name: str, key: Any) -> list[dict[str, Any]]:
    if key in (None, "") or isinstance(key, (dict, list)):
        raise ServiceError(f"Say which {type_name} (key).", 422)
    return [{"property": entry.get("key") or "id", "op": "=", "value": key}]


def run_request(db: Session, workspace_id: int, request: Any, allowed_types: list[str],
                reads: list | None = None) -> dict[str, Any]:
    if not isinstance(request, dict):
        raise ServiceError("The request must be a set of fields: action, type, ...", 422)
    action = request.get("action", "find")
    if action not in ACTIONS:
        raise ServiceError(f"Unknown action '{action}'. Use find, get, related, search, connections or count.", 422)
    if not isinstance(allowed_types, list) or not allowed_types:
        raise Forbidden("This block has no object types to read.")
    definition = _published(db, workspace_id)
    type_name = request.get("type")
    entry = _type(definition, type_name, allowed_types)
    if action == "describe":  # what the AI can ask about this type: its properties, key and links
        links = []
        for link in definition.get("links") or []:
            if link["from"] == type_name and link["to"] in allowed_types:
                links.append({"name": link["name"], "to": link["to"], "via": link["via"], "direction": "to one"})
            elif link["to"] == type_name and link["from"] in allowed_types:
                links.append({"name": link["name"], "to": link["from"], "via": link["via"], "direction": "to many"})
        from .helix import get_store

        store = get_store()
        return {"type": type_name, "label": entry.get("label"), "description": entry.get("description"),
                "key": entry.get("key"), "links": links, "graph": bool(store is not None and store.healthy()),
                "properties": {name: {k: v for k, v in prop.items() if k in ("type", "label", "description", "mask")}
                               for name, prop in entry["properties"].items()}}
    if action == "find":
        return _find(db, workspace_id, definition, type_name, _filters(request.get("filters")), request.get("order"),
                     request.get("limit"), allowed_types, reads, page=request.get("page"))
    if action == "count":
        return _count(db, workspace_id, definition, type_name, entry, request, allowed_types, reads)
    if action == "search":
        return _search(db, workspace_id, definition, type_name, entry, request, allowed_types, reads)
    if action == "connections":
        return _connections(db, workspace_id, definition, type_name, entry, request, allowed_types, reads)
    if action == "get":
        return _find(db, workspace_id, definition, type_name, _key_filter(entry, type_name, request.get("key")),
                     None, 1, allowed_types, reads)
    link = next((l for l in definition.get("links") or [] if l["name"] == request.get("link")), None)
    if link is None or type_name not in (link["from"], link["to"]):
        names = [l["name"] for l in definition.get("links") or [] if type_name in (l["from"], l["to"])]
        raise ServiceError(f"'{type_name}' has no link '{request.get('link')}'. Its links: {', '.join(names) or 'none'}.",
                           422)
    if link["from"] == type_name:  # many-to-one: this object's `via` holds the other one's key
        target = _type(definition, link["to"], allowed_types)
        # the real (unmasked) key of the linked object is needed to find it; it is never returned
        this = _find(db, workspace_id, definition, type_name, _key_filter(entry, type_name, request.get("key")),
                     None, 1, allowed_types, reads, raw=True)
        if not this["rows"] or this["rows"][0].get(link["via"]) in (None, ""):
            return {"type": link["to"], "rows": [], "row_count": 0, "truncated": False, "source": this["source"]}
        return _find(db, workspace_id, definition, link["to"],
                     _key_filter(target, link["to"], this["rows"][0][link["via"]]), None, 1, allowed_types, reads)
    # one-to-many: the other objects whose `via` is this key
    _type(definition, link["from"], allowed_types)
    _key_filter(entry, type_name, request.get("key"))  # refuses a missing or non-scalar key
    return _find(db, workspace_id, definition, link["from"],
                 [{"property": link["via"], "op": "=", "value": request.get("key")}], request.get("order"),
                 request.get("limit"), allowed_types, reads, page=request.get("page"))


def _limit(raw: Any, default: int) -> int:
    if raw in (None, ""):
        return default
    try:
        value = int(raw)
    except (TypeError, ValueError) as error:
        raise ServiceError("limit must be a whole number.", 422) from error
    return max(1, min(value, MAX_RESULTS))


def _search(db: Session, workspace_id: int, definition: dict[str, Any], type_name: str, entry: dict[str, Any],
            request: dict[str, Any], allowed: list[str], reads: list | None) -> dict[str, Any]:
    """Records of one type by meaning (vectors of their unmasked text) plus plain word matches on the same text,
    narrowed by exact filters, read back from their database (masked like find)."""
    from . import embeddings, graph_sync
    from .helix import require_store

    text = request.get("text")
    if not isinstance(text, str) or not text.strip() or len(text) > 500:
        raise ServiceError("search needs 'text': what to look for, in words (up to 500 characters).", 422)
    limit = _limit(request.get("limit"), 20)
    filters = _filters(request.get("filters"))
    record, mapping = _source(db, workspace_id, type_name, entry)
    masks = property_masks(entry, mapping, record)
    check_masked_use(filters, None, masks, type_name)
    store = require_store()
    if type_name in graph_sync.stale_types(db, workspace_id, definition):
        raise GraphStale(type_name)
    room = min(MAX_IN, record.max_rows)
    scores = dict(store.similar(workspace_id, type_name, embeddings.embed([text.strip()])[0], min(limit * 5, room)))
    words = [p for p, prop in entry["properties"].items()
             if prop.get("type") == "text" and p not in masks and p in mapping["columns"]]
    if words:  # the same text, matched as words (finds exact terms the vectors rank low)
        found = _find(db, workspace_id, definition, type_name,
                      [{"any": [{"property": p, "op": "contains", "value": text.strip()} for p in words[:10]]}],
                      None, room, allowed, raw=True)
        whole = re.compile(rf"\b{re.escape(text.strip())}\b", re.IGNORECASE)
        for row in found["rows"]:  # the words asked for: a whole-word match beats meaning-only guesses, a part less so
            key = str(row.get(entry["key"]))
            exact = any(isinstance(row.get(p), str) and whole.search(row[p]) for p in words[:10])
            scores[key] = scores.get(key, 0.0) + (1.0 if exact else 0.3)
    ranked = sorted(scores, key=lambda k: -scores[k])[:room]
    if not ranked:
        return {"type": type_name, "rows": [], "row_count": 0, "truncated": False, "source": record.name,
                "masked_columns": []}
    result = _find(db, workspace_id, definition, type_name, filters, None, room, allowed, reads, key_in=ranked,
                   with_keys=True)
    order = {k: i for i, k in enumerate(ranked)}
    keyed = list(zip(result.pop("keys"), result["rows"]))
    rows = []
    for real_key, row in sorted(keyed, key=lambda pair: order.get(pair[0], len(order))):
        rows.append({**row, "_score": round(scores.get(real_key, 0.0), 4)})
    return {**result, "rows": rows[:limit], "row_count": len(rows[:limit]), "truncated": len(rows) > limit}


def _connections(db: Session, workspace_id: int, definition: dict[str, Any], type_name: str, entry: dict[str, Any],
                 request: dict[str, Any], allowed: list[str], reads: list | None) -> dict[str, Any]:
    """From one record, follow up to 3 named links (filters at each step); the records at the end, masked, with the
    path that led to each."""
    from .helix import require_store

    path = request.get("path")
    if not isinstance(path, list) or not 1 <= len(path) <= MAX_STEPS or not all(isinstance(p, dict) for p in path):
        raise ServiceError(f"connections needs 'path': 1 to {MAX_STEPS} steps like {{\"link\": \"...\"}}.", 422)
    limit = _limit(request.get("limit"), 50)
    start = _key_filter(entry, type_name, request.get("key"))[0]["value"]
    links = {l["name"]: l for l in definition.get("links") or []}
    steps = []
    current = type_name
    for step in path:  # check the whole path before reading anything
        link = links.get(step.get("link"))
        if link is None or current not in (link["from"], link["to"]):
            names = [l["name"] for l in links.values() if current in (l["from"], l["to"])]
            raise ServiceError(f"'{current}' has no link '{step.get('link')}'. Its links: {', '.join(names) or 'none'}.",
                               422)
        direction = "out" if link["from"] == current else "in"
        nxt = link["to"] if direction == "out" else link["from"]
        target = _type(definition, nxt, allowed)
        filters = _filters(step.get("filters"))
        record, mapping = _source(db, workspace_id, nxt, target)
        check_masked_use(filters, None, property_masks(target, mapping, record), nxt)
        steps.append((link["name"], current, direction, nxt, target, filters, record))
        current = nxt
    store = require_store()
    first = _find(db, workspace_id, definition, type_name, [], None, 1, allowed, reads, raw=True, key_in=[str(start)])
    paths = {str(r.get(entry["key"])): [[type_name, str(r.get(entry["key"]))]] for r in first["rows"]}
    truncated = False
    end = steps[-1]
    for index, (link, here, direction, nxt, target, filters, record) in enumerate(steps):
        found = store.neighbours(workspace_id, link, here, list(paths), direction)
        following: dict[str, list] = {}
        for parent, children in found.items():
            for child in children:
                following.setdefault(child, paths[parent] + [[nxt, child]])
        room = min(MAX_IN, record.max_rows)
        truncated = truncated or len(following) > room
        keys = list(following)[:room]
        if not keys:
            return {"type": end[3], "rows": [], "paths": {}, "row_count": 0, "truncated": False,
                    "source": end[6].name, "masked_columns": []}
        if index < len(steps) - 1:  # keep only records that exist, pass the row filter and match this step
            kept = _find(db, workspace_id, definition, nxt, filters, None, room, allowed, reads, raw=True, key_in=keys)
            paths = {str(r.get(target["key"])): following[str(r.get(target["key"]))] for r in kept["rows"]
                     if str(r.get(target["key"])) in following}
            continue
        shown = _find(db, workspace_id, definition, nxt, filters, None, room, allowed, reads, key_in=keys,
                      with_keys=True)
        ends = shown.pop("keys")
        rows = shown["rows"][:limit]
        # one path per row (same order), each key shown as that type's key is shown: masked keys stay masked
        shown_key = _key_masker(db, workspace_id, definition)
        return {**shown, "type": nxt, "rows": rows, "row_count": len(rows),
                "truncated": truncated or len(shown["rows"]) > limit,
                "paths": [[[t, shown_key(t, k)] for t, k in following.get(k, [])] for k in ends[:limit]]}
    raise AssertionError("unreachable")


def _key_masker(db: Session, workspace_id: int, definition: dict[str, Any]):
    """(type, key) -> the key as people and agents may see it (its key property's mask applied)."""
    from agentforge_core.masking import mask_value

    from .data_sources import parse_today

    cache: dict[str, tuple[str | None, Any]] = {}

    def shown(type_name: str, key: Any) -> Any:
        if type_name not in cache:
            entry = definition["types"][type_name]
            record, mapping = _source(db, workspace_id, type_name, entry)
            mode = property_masks(entry, mapping, record).get(entry.get("key") or "id")
            cache[type_name] = (mode, parse_today(record.dictionary or {}))
        mode, today = cache[type_name]
        return key if mode is None else mask_value(key, mode, today)
    return shown


def masked_key_types(db: Session, workspace_id: int, definition: dict[str, Any]) -> list[str]:
    """Types whose key is masked: their records can be shown but not opened by key."""
    masked = []
    for type_name, entry in definition["types"].items():
        try:
            record, mapping = _source(db, workspace_id, type_name, entry)
        except ServiceError:
            continue
        if (entry.get("key") or "id") in property_masks(entry, mapping, record):
            masked.append(type_name)
    return sorted(masked)


BUCKETS = ("day", "week", "month")
SMALL_COUNT = 5  # counts 1-4 are reported as "<5": a small count can identify a patient


def _bucketed(kind: str, column: str, bucket: str | None) -> str:
    if bucket is None:
        return column
    if kind in ("postgres", "duckdb"):
        return f"CAST(date_trunc('{bucket}', CAST({column} AS TIMESTAMP)) AS DATE)"
    if kind == "mysql":
        return {"day": f"DATE({column})", "week": f"DATE_SUB(DATE({column}), INTERVAL WEEKDAY({column}) DAY)",
                "month": f"DATE_FORMAT({column}, '%Y-%m-01')"}[bucket]
    return {"day": f"date({column})",  # sqlite (tests and demos)
            "week": f"date({column}, '-' || ((CAST(strftime('%w', {column}) AS INTEGER) + 6) % 7) || ' days')",
            "month": f"strftime('%Y-%m-01', {column})"}[bucket]


def _since(bucket: str, last: int):
    import datetime as dt

    today = dt.datetime.now(dt.timezone.utc).date()
    if bucket == "day":
        return today - dt.timedelta(days=last - 1)
    if bucket == "week":
        return today - dt.timedelta(days=today.weekday(), weeks=last - 1)
    month = today.year * 12 + today.month - 1 - (last - 1)
    return dt.date(month // 12, month % 12 + 1, 1)


def _count(db: Session, workspace_id: int, definition: dict[str, Any], type_name: str, entry: dict[str, Any],
           request: dict[str, Any], allowed: list[str], reads: list | None) -> dict[str, Any]:
    """How many records, per value of one property, or per day / week (Monday) / month of a date property (UTC).
    One GROUP BY query; never groups on a masked property; counts 1-4 come back as "<5"."""
    from .data_sources import run_query

    group_by = request.get("group_by")
    record, mapping = _source(db, workspace_id, type_name, entry)
    if not isinstance(group_by, str) or group_by not in entry["properties"] or group_by not in mapping["columns"]:
        raise ServiceError(f"count needs 'group_by': a property of '{type_name}' (one of "
                           f"{', '.join(sorted(mapping['columns']))}).", 422)
    masks = property_masks(entry, mapping, record)
    if group_by in masks:
        raise ServiceError(f"'{group_by}' of '{type_name}' is masked: it can't be grouped on.", 422)
    bucket = request.get("bucket") or None
    if bucket is not None and bucket not in BUCKETS:
        raise ServiceError(f"bucket must be one of {', '.join(BUCKETS)}.", 422)
    if bucket and entry["properties"][group_by].get("type") not in ("date", "datetime"):
        raise ServiceError("Only a date or date-and-time property can be counted per day, week or month.", 422)
    try:
        limit = int(request["limit"]) if request.get("limit") not in (None, "") else 50
        last = int(request["last"]) if request.get("last") not in (None, "") else None
    except (TypeError, ValueError) as error:
        raise ServiceError("limit and last must be whole numbers.", 422) from error
    if not 1 <= limit <= 100 or (last is not None and not 1 <= last <= 100):
        raise ServiceError("limit and last must be between 1 and 100.", 422)
    if last is not None and not bucket:
        raise ServiceError("'last' needs a bucket (day, week or month).", 422)
    filters = _filters(request.get("filters"))
    check_masked_use(filters, None, masks, type_name)
    kind = record.kind
    table = mapping["table"]
    if not _TABLE.match(table):
        raise ServiceError(f"The table name '{table}' for '{type_name}' is not a plain table name.", 422)
    params: dict[str, Any] = {}
    group = _bucketed(kind, _column(mapping, group_by, type_name, kind), bucket)
    where = _where(filters, mapping, type_name, kind, params)
    if mapping.get("where"):
        where.insert(0, f"({mapping['where']})")
    where.append(f"{_column(mapping, group_by, type_name, kind)} IS NOT NULL")
    if last is not None:
        since = _since(bucket, last)
        params["since"] = since.isoformat() if kind == "sqlite" else since
        where.append(f"{group} >= :since")
    order = "1 DESC" if bucket else "2 DESC, 1"
    sql = (f"SELECT {group} AS g, COUNT(*) AS n FROM {'.'.join(_quote(p, kind) for p in table.split('.'))}"
           f" WHERE {' AND '.join(where)} GROUP BY 1 ORDER BY {order} LIMIT {limit + 1}")
    result = run_query(record, sql, params, limit + 1, unmasked=True)
    if reads is not None:
        reads.append((record, sql, {**result, "masked_columns": []}))
    rows = result["rows"]
    truncated = len(rows) > limit
    rows = rows[:limit]
    if bucket:
        rows = list(reversed(rows))  # newest kept, shown oldest first
    else:  # small groups go last, by name: their order must not tell their sizes apart
        big = [r for r in rows if int(r.get("n") or 0) >= SMALL_COUNT]
        small = sorted((r for r in rows if int(r.get("n") or 0) < SMALL_COUNT), key=lambda r: str(r.get("g")))
        rows = big + small
    groups = []
    for row in rows:
        key, n = row.get("g"), int(row.get("n") or 0)
        key = key.isoformat() if hasattr(key, "isoformat") else key
        if bucket and isinstance(key, str):
            key = key[:10]
        groups.append({"key": key, "count": None, "small": True} if 0 < n < SMALL_COUNT else {"key": key, "count": n})
    return {"type": type_name, "group_by": group_by, "bucket": bucket, "groups": groups, "truncated": truncated,
            "source": record.name}
