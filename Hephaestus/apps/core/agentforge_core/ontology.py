"""The ontology: a workspace's own model of its business (spec part 3, slice 3a).

    {"types": {"patient": {"label", "description", "key": "id",
                           "properties": {"id": {"type": "id"}, "name": {"type": "text", "sensitive": true,
                                                                         "mask": "initials"}, ...},
                           "mappings": [{"data_source_id": 3, "table": "patients",
                                         "columns": {"id": "mrn", "name": "full_name"}, "where": "...", "notes": "..."}]}},
     "links": [{"name": "appointment_patient", "from": "appointment", "to": "patient", "via": "patient"}]}

A mapping says where a type lives in one database or store (at most one mapping per database). A link is many-to-one:
`via` is a property of `from` that holds `to`'s key; the other direction is answered from the same link.
Column values may be expressions ("debit - credit"), written by owners only, as in the data dictionary.
"""

from __future__ import annotations

import re
from typing import Any

from .business_concepts import CONCEPTS
from .masking import MODES as MASK_MODES

NAME = re.compile(r"^[a-z][a-z0-9_]{0,62}$")
PROPERTY_TYPES = ("text", "number", "date", "datetime", "boolean", "id")
MAX_TYPES, MAX_PROPERTIES, MAX_LINKS, MAX_MAPPINGS, MAX_ACTIONS = 300, 200, 1000, 20, 20
ACTION_KINDS = ("update", "create")
PRIORITIES = ("critical", "high", "normal", "low")  # how much the company cares - auto tests weight by it
_PLAIN_COLUMN = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def _name(value: Any, what: str) -> str:
    if not isinstance(value, str) or not NAME.match(value):
        raise ValueError(f"{what} '{value}' is not a valid name: use lowercase letters, digits and _ "
                         "(start with a letter, at most 63 characters).")
    return value


def _priority(value: Any, what: str) -> str:
    if value not in PRIORITIES:
        raise ValueError(f"{what} has priority '{value}'; use one of {', '.join(PRIORITIES)}.")
    return value


def _text(value: Any, limit: int) -> str:
    return str(value or "").strip()[:limit]


def _property(type_name: str, name: str, raw: Any) -> dict[str, Any]:
    if not isinstance(raw, dict):
        raise ValueError(f"Property '{type_name}.{name}' must be a set of fields.")
    kind = raw.get("type", "text")
    if kind not in PROPERTY_TYPES:
        raise ValueError(f"Property '{type_name}.{name}' has type '{kind}'; use one of {', '.join(PROPERTY_TYPES)}.")
    prop: dict[str, Any] = {"type": kind}
    for field, limit in (("label", 200), ("description", 2000)):
        if raw.get(field):
            prop[field] = _text(raw[field], limit)
    if raw.get("sensitive"):
        prop["sensitive"] = True
    if raw.get("priority") not in (None, "", "normal"):
        prop["priority"] = _priority(raw["priority"], f"Property '{type_name}.{name}'")
    if raw.get("mask"):
        if raw["mask"] not in MASK_MODES:
            raise ValueError(f"Property '{type_name}.{name}' has mask '{raw['mask']}'; use one of "
                             f"{', '.join(MASK_MODES)}.")
        prop["mask"] = raw["mask"]
    return prop


def _mapping(type_name: str, raw: Any, properties: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(raw, dict):
        raise ValueError(f"A mapping of '{type_name}' must be a set of fields.")
    source = raw.get("data_source_id")
    if isinstance(source, bool) or not isinstance(source, int) or source < 1:
        raise ValueError(f"A mapping of '{type_name}' needs a database (data_source_id as a number).")
    table = _text(raw.get("table"), 200)
    if not table:
        raise ValueError(f"The mapping of '{type_name}' to database {source} needs a table.")
    columns = raw.get("columns") or {}
    if not isinstance(columns, dict):
        raise ValueError(f"The mapping of '{type_name}': columns must be property: column.")
    unknown = [p for p in columns if p not in properties]
    if unknown:
        raise ValueError(f"The mapping of '{type_name}' names '{unknown[0]}', which is not one of its properties.")
    mapping: dict[str, Any] = {"data_source_id": source, "table": table,
                               "columns": {p: _text(c, 500) for p, c in columns.items() if _text(c, 500)}}
    for field, limit in (("where", 500), ("notes", 1000)):
        if raw.get(field):
            mapping[field] = _text(raw[field], limit)
    return mapping


def _action(type_name: str, entry: dict[str, Any], raw: Any, complete: bool) -> dict[str, Any]:
    """An approved way to change one object (update, by its key) or make a new one (create)."""
    if not isinstance(raw, dict):
        raise ValueError(f"An action of '{type_name}' must be a set of fields.")
    name = _name(raw.get("name"), f"Action of '{type_name}'")
    where = f"Action '{type_name}.{name}'"
    kind = raw.get("kind", "update")
    if kind not in ACTION_KINDS:
        raise ValueError(f"{where} has kind '{kind}'; use update or create (actions never delete).")
    properties, key = entry["properties"], entry.get("key")
    fixed = raw.get("set") or {}
    if not isinstance(fixed, dict):
        raise ValueError(f"{where}: 'set' must be property: value.")
    raw_inputs = raw.get("inputs") or []
    if not isinstance(raw_inputs, list):
        raise ValueError(f"{where}: 'inputs' must be a list of properties the person fills.")
    inputs = []
    for item in raw_inputs:
        prop = item.get("property") if isinstance(item, dict) else item
        inputs.append({"property": prop, "required": bool(item.get("required")) if isinstance(item, dict) else False})
    for prop in [*fixed, *(i["property"] for i in inputs)]:
        if prop not in properties:
            raise ValueError(f"{where} changes '{prop}', which is not a property of '{type_name}'.")
        if prop == key and kind == "update":
            raise ValueError(f"{where} would change the key '{key}'; an update finds the record by its key.")
    for prop, value in fixed.items():
        if value is not None and not isinstance(value, (str, int, float, bool)):
            raise ValueError(f"{where}: the value for '{prop}' must be text, a number, true/false or empty.")
    both = set(fixed) & {i["property"] for i in inputs}
    if both:
        raise ValueError(f"{where}: '{sorted(both)[0]}' is both fixed and filled in; choose one.")
    if not fixed and not inputs:
        raise ValueError(f"{where} doesn't change anything: give it fixed values (set) or inputs.")
    if complete:
        for mapping in entry.get("mappings") or []:
            for prop in [*fixed, *(i["property"] for i in inputs)]:
                column = mapping["columns"].get(prop)
                if column is None:
                    raise ValueError(f"{where} changes '{prop}', which is not mapped to a column in database "
                                     f"{mapping['data_source_id']}.")
                if not _PLAIN_COLUMN.match(column):
                    raise ValueError(f"{where} changes '{prop}', which is an expression there; only plain columns "
                                     "can be changed.")
    action: dict[str, Any] = {"name": name, "label": _text(raw.get("label"), 200) or name.replace("_", " ").capitalize(),
                              "kind": kind, "set": dict(fixed), "inputs": inputs,
                              "approval": raw.get("approval", True) is not False}
    if raw.get("confirm"):
        action["confirm"] = _text(raw["confirm"], 300)
    return action


def validate_ontology(definition: Any, *, complete: bool) -> tuple[dict[str, Any], list[str]]:
    """Cleaned definition and warnings. `complete` (publishing) also needs keys and links that resolve."""
    if not isinstance(definition, dict):
        raise ValueError("The ontology must be a set of fields with 'types' and 'links'.")
    raw_types = definition.get("types") or {}
    if not isinstance(raw_types, dict) or len(raw_types) > MAX_TYPES:
        raise ValueError(f"'types' must map up to {MAX_TYPES} object type names to their definitions.")
    warnings: list[str] = []
    types: dict[str, Any] = {}
    for type_name, raw in raw_types.items():
        _name(type_name, "Object type")
        if not isinstance(raw, dict):
            raise ValueError(f"Object type '{type_name}' must be a set of fields.")
        raw_props = raw.get("properties") or {}
        if not isinstance(raw_props, dict) or len(raw_props) > MAX_PROPERTIES:
            raise ValueError(f"'{type_name}' must have up to {MAX_PROPERTIES} properties.")
        properties = {_name(p, f"Property of '{type_name}'"): _property(type_name, p, v) for p, v in raw_props.items()}
        entry: dict[str, Any] = {"label": _text(raw.get("label"), 200) or type_name.replace("_", " ").capitalize(),
                                 "properties": properties}
        if raw.get("description"):
            entry["description"] = _text(raw["description"], 2000)
        if raw.get("priority") not in (None, "", "normal"):
            entry["priority"] = _priority(raw["priority"], f"Object type '{type_name}'")
        key = raw.get("key")
        if key:
            if key not in properties:
                raise ValueError(f"The key of '{type_name}' is '{key}', which is not one of its properties.")
            entry["key"] = key
        elif complete:
            raise ValueError(f"Object type '{type_name}' needs a key property (what identifies one of them).")
        raw_maps = raw.get("mappings") or []
        if not isinstance(raw_maps, list) or len(raw_maps) > MAX_MAPPINGS:
            raise ValueError(f"'{type_name}' can live in up to {MAX_MAPPINGS} databases.")
        mappings = [_mapping(type_name, m, properties) for m in raw_maps]
        sources = [m["data_source_id"] for m in mappings]
        if len(sources) != len(set(sources)):
            raise ValueError(f"'{type_name}' can be mapped to each database only once.")
        entry["mappings"] = mappings
        if complete and not mappings:
            warnings.append(f"'{type_name}' is in no database yet: agents can't look it up.")
        raw_actions = raw.get("actions") or []
        if not isinstance(raw_actions, list) or len(raw_actions) > MAX_ACTIONS:
            raise ValueError(f"'{type_name}' can have up to {MAX_ACTIONS} actions.")
        actions = [_action(type_name, entry, a, complete) for a in raw_actions]
        if len({a["name"] for a in actions}) != len(actions):
            raise ValueError(f"'{type_name}' has two actions with the same name.")
        if actions:
            entry["actions"] = actions
        types[type_name] = entry
    raw_links = definition.get("links") or []
    if not isinstance(raw_links, list) or len(raw_links) > MAX_LINKS:
        raise ValueError(f"'links' must be a list of up to {MAX_LINKS} links.")
    links, seen = [], set()
    for raw in raw_links:
        if not isinstance(raw, dict):
            raise ValueError("A link must be a set of fields: name, from, to, via.")
        name = _name(raw.get("name"), "Link")
        if name in seen:
            raise ValueError(f"The link '{name}' is defined twice.")
        seen.add(name)
        link = {"name": name, "from": _name(raw.get("from"), f"Link '{name}': from"),
                "to": _name(raw.get("to"), f"Link '{name}': to"), "via": _name(raw.get("via"), f"Link '{name}': via")}
        if raw.get("label"):
            link["label"] = _text(raw["label"], 200)
        if complete:
            for end in ("from", "to"):
                if link[end] not in types:
                    raise ValueError(f"The link '{name}' points at '{link[end]}', which is not an object type.")
            if link["via"] not in types[link["from"]]["properties"]:
                raise ValueError(f"The link '{name}' goes through '{link['via']}', which is not a property of "
                                 f"'{link['from']}'.")
        links.append(link)
    return {"types": types, "links": links}, warnings


# ------------------------------------------------------------------ the starting ontology

_ALIASES = {"payment": "customer_payment", "settlement": "gateway_settlement", "entry": "ledger_entry",
            "account": "ledger_account", "primary_clinician": "clinician", "ordered_by": "clinician",
            "order": "order"}
# where a field name means something else in one concept: (concept, field) -> target, or None for "not a link"
_SPECIAL = {("lab_result", "order"): "lab_order", ("vendor", "bank_account"): None}
_PATIENT_MASKS = {"name": "initials", "date_of_birth": "age", "phone": "last4"}
_NUMBER_WORDS = ("amount", "tax", "paid", "balance", "rate", "price", "stock", "quantity", "principal", "emi",
                 "penalty", "fee", "gross", "net", "debit", "credit", "limit", "value", "tds", "min_", "overdraft",
                 "reorder", "applied", "dose_")


def _link_target(concept: str, field: str) -> str | None:
    if (concept, field) in _SPECIAL:
        return _SPECIAL[(concept, field)]
    target = field if field in CONCEPTS else _ALIASES.get(field)
    return target if target in CONCEPTS and field != "id" else None


def _guess_type(field: str, concept: str) -> str:
    if field == "id" or _link_target(concept, field):
        return "id"
    if field.startswith(("is_", "has_")) or field in ("damaged",):
        return "boolean"
    if field.endswith("_at") or field in ("start", "end"):
        return "datetime"
    if field in ("date", "due_date", "date_of_birth") or field.endswith("_on"):
        return "date"
    if any(word in field for word in _NUMBER_WORDS) or field == "number":
        return "number"
    return "text"


def seed_from_concepts() -> dict[str, Any]:
    """The 38 standard business concepts as object types, with the links their field names imply."""
    types: dict[str, Any] = {}
    links: list[dict[str, str]] = []
    for name, info in sorted(CONCEPTS.items()):
        properties: dict[str, Any] = {}
        for field in info["fields"]:
            prop: dict[str, Any] = {"type": _guess_type(field, name)}
            if name == "patient" and field in _PATIENT_MASKS:
                prop.update(sensitive=True, mask=_PATIENT_MASKS[field])
            properties[field] = prop
        entry: dict[str, Any] = {"label": info["label"], "key": "id" if "id" in properties else info["fields"][0],
                                 "properties": properties, "mappings": []}
        if info.get("about"):
            entry["description"] = info["about"]
        types[name] = entry
        for field in info["fields"]:
            target = _link_target(name, field)
            if target:
                links.append({"name": f"{name}_{field}"[:63], "from": name, "to": target, "via": field,
                              "label": f"{info['label']} → {CONCEPTS[target]['label']}"})
    return {"types": types, "links": links}
