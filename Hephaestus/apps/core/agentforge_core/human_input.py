"""Reads integration settings the way a person types them, before they are checked or sent.

People don't write JSON. In a block's settings (or through a {{ }} value that becomes text at run time) they type:
  How many        "10", "10 results", "ten"          -> 10
  Issue number    "#42"                              -> 42
  Labels          "bug, urgent"                      -> ["bug", "urgent"]
  Fields          "Name: Ada, Score: 9"  (or lines)  -> {"Name": "Ada", "Score": 9}
  Rows            "Ada, 9" one row per line          -> [["Ada", "9"]]
  Yes/no          "yes", "on", "true"                -> True
  Owner / repo    a pasted https://github.com/octocat/hello-world link -> "octocat" + "hello-world"
  Database ID     a pasted Notion link               -> the 32-character id in it
Values that are already the right type, JSON text ('["bug"]', '{"Name": "Ada"}') and unresolved {{ }} expressions
are left as they are. Only fields that exist on the chosen action are touched. Pure functions, no I/O.
"""

from __future__ import annotations

import json
import re
from typing import Any

_WORD_NUMBERS = {w: i for i, w in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen "
    "seventeen eighteen nineteen twenty".split())}
_WORD_NUMBERS.update({"thirty": 30, "forty": 40, "fifty": 50, "hundred": 100, "a hundred": 100})
_YES = {"yes", "y", "true", "on", "1", "enabled", "enable", "sure"}
_NO = {"no", "n", "false", "off", "0", "disabled", "disable", "none"}
_NUMBER = re.compile(r"-?\d[\d,]*(?:\.\d+)?")
_GITHUB = re.compile(r"(?:https?://)?(?:www\.)?github\.com/([^/\s?#]+)(?:/([^/\s?#]+))?", re.I)
_GITLAB = re.compile(r"(?:https?://)?(?:www\.)?gitlab\.com/([^\s?#]+?)(?:/-/.*)?/?$", re.I)
_NOTION_ID = re.compile(r"([0-9a-f]{32})|([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})", re.I)


def _is_expression(value: Any) -> bool:
    return isinstance(value, str) and "{{" in value and "}}" in value


def _number(text: str, integer: bool) -> Any:
    cleaned = text.strip().lower().lstrip("#")
    if cleaned in _WORD_NUMBERS:
        return _WORD_NUMBERS[cleaned]
    match = _NUMBER.search(cleaned)
    first = cleaned.split()[0] if cleaned.split() else ""
    if not match and first in _WORD_NUMBERS:   # "five results", "ten please"
        return _WORD_NUMBERS[first]
    if not match:
        return text
    raw = match.group(0).replace(",", "")
    try:
        value = float(raw)
    except ValueError:
        return text
    if integer:
        return int(value) if value == int(value) else text   # "2.5" for a whole number stays wrong: say so
    return int(value) if value == int(value) and "." not in raw else value


def _json(text: str, kind: type) -> Any:
    stripped = text.strip()
    if stripped[:1] in "[{":
        try:
            value = json.loads(stripped)
            return value if isinstance(value, kind) else None
        except ValueError:
            return None
    return None


def _scalar(text: str) -> Any:
    """A typed cell value: "9" -> 9, "9.5" -> 9.5, "yes" -> True; everything else stays text."""
    t = text.strip()
    if re.fullmatch(r"-?\d+", t) and not (len(t) > 1 and t.lstrip("-").startswith("0")):   # "007" stays text
        return int(t)
    if re.fullmatch(r"-?\d+\.\d+", t):
        return float(t)
    if t.lower() in ("true", "yes"):
        return True
    if t.lower() in ("false", "no"):
        return False
    return t


def _list(text: str) -> list[str]:
    parts = re.split(r"\n|,|;", text) if "\n" in text or "," in text or ";" in text else [text]
    return [p.strip().strip("\"'").lstrip("•-* ").strip() for p in parts if p.strip().strip("\"'")]


def _pairs(text: str) -> Any:
    """ "Name: Ada, Score: 9" / one "Key = value" per line -> {"Name": "Ada", "Score": 9}; a piece without a
    key (e.g. "Smith, John") is kept as part of the value before it."""
    pieces = text.split("\n") if "\n" in text.strip() else text.split(",")
    result: dict[str, Any] = {}
    last: str | None = None
    for piece in pieces:
        if not piece.strip():
            continue
        match = re.match(r"\s*[\"']?([^:=\"']+?)[\"']?\s*[:=]\s*(.*)$", piece)
        if match:
            last = match.group(1).strip()
            result[last] = match.group(2).strip().strip("\"'")
        elif last is not None:
            result[last] = f"{result[last]}, {piece.strip()}"
        else:
            return text   # not key/value text at all: leave it, the check will explain
    return {k: _scalar(v) if isinstance(v, str) else v for k, v in result.items()} or text


def _rows(text: str) -> Any:
    lines = [line for line in text.strip().splitlines() if line.strip()]
    if not lines:
        return text
    sep = "\t" if any("\t" in line for line in lines) else ","   # pasted from a spreadsheet -> tabs
    return [[cell.strip() for cell in line.split(sep)] for line in lines]


def read_value(kind: str, value: Any) -> Any:
    """One field value as typed -> the type the field needs (or unchanged when it can't be read)."""
    if not isinstance(value, str) or _is_expression(value) or not value.strip():
        return value
    if kind in ("integer", "number"):
        return _number(value, kind == "integer")
    if kind == "boolean":
        word = value.strip().lower()
        return True if word in _YES else False if word in _NO else value
    if kind == "array":
        parsed = _json(value, list)
        return parsed if parsed is not None else _list(value)
    if kind == "object":
        parsed = _json(value, dict)
        return parsed if parsed is not None else _pairs(value)
    if kind == "rows":
        parsed = _json(value, list)
        if parsed is not None:
            return [row if isinstance(row, list) else [row] for row in parsed]
        return _rows(value)
    return value.strip() if kind == "string" else value


def read_settings(fields: list[tuple[str, str]], config: dict[str, Any]) -> dict[str, Any]:
    """All settings of one action: field types + a few well-known pasted links. Returns a new dict."""
    out = dict(config)
    for name, kind in fields:
        if name in out:
            out[name] = read_value(kind, out[name])
    names = {n for n, _ in fields}
    # a pasted repository link in Owner (or Repository): split it into owner + repo
    for key in ("owner", "repo"):
        value = out.get(key)
        if isinstance(value, str) and not _is_expression(value):
            gh = _GITHUB.search(value)
            if gh and "owner" in names:
                out["owner"] = gh.group(1)
                if gh.group(2) and "repo" in names and (key == "repo" or not out.get("repo") or
                                                        _GITHUB.search(str(out.get("repo")))):
                    out["repo"] = re.sub(r"\.git$", "", gh.group(2))
    # Vercel team: a pasted vercel.com/<team>/<project> link -> the team part
    if isinstance(out.get("team"), str) and not _is_expression(out["team"]) and "vercel.com/" in out["team"]:
        part = out["team"].split("vercel.com/", 1)[1].strip("/").split("/")[0]
        if part:
            out["team"] = part
    # GitLab project: "group/project" or its link (the connector encodes it as one path segment)
    if isinstance(out.get("project"), str) and not _is_expression(out["project"]):
        gl = _GITLAB.search(out["project"].strip())
        if gl:
            out["project"] = gl.group(1).strip("/")
    # Notion ids: a pasted page/database link -> the id inside it
    for key in ("database_id", "page_id"):
        value = out.get(key)
        if isinstance(value, str) and not _is_expression(value) and ("notion." in value or "-" in value or "?" in value):
            found = _NOTION_ID.search(value.split("?")[0]) or _NOTION_ID.search(value)
            if found:
                out[key] = (found.group(1) or found.group(2)).replace("-", "")
    return out


def notion_properties(columns: dict[str, Any], values: dict[str, Any]) -> dict[str, Any]:
    """Plain values ({"Name": "Write report", "Status": "Done"}) -> Notion property values, using the database's
    columns (GET /databases/{id} "properties"). Values already in Notion's form (dicts) are kept. Column names
    match without caring about upper/lower case. Raises ValueError naming an unknown column."""
    by_name = {name.lower(): (name, (col or {}).get("type")) for name, col in columns.items()}
    out: dict[str, Any] = {}
    for key, value in values.items():
        if isinstance(value, dict):
            out[key] = value
            continue
        if key.lower() not in by_name:
            raise ValueError(f"Notion: the database has no column “{key}”. Its columns: {', '.join(columns)}.")
        name, kind = by_name[key.lower()]
        text = "" if value is None else str(value)
        if kind in ("title", "rich_text"):
            out[name] = {kind: [{"text": {"content": text[:2000]}}]}
        elif kind == "number":
            number = read_value("number", text) if isinstance(value, str) else value
            if not isinstance(number, (int, float)) or isinstance(number, bool):
                raise ValueError(f"Notion: “{name}” is a number column, got “{text}”.")
            out[name] = {"number": number}
        elif kind in ("select", "status"):
            out[name] = {kind: {"name": text}}
        elif kind == "multi_select":
            items = value if isinstance(value, list) else _list(text)
            out[name] = {"multi_select": [{"name": str(i)} for i in items]}
        elif kind == "checkbox":
            flag = read_value("boolean", text) if isinstance(value, str) else value
            out[name] = {"checkbox": bool(flag is True)}
        elif kind == "date":
            out[name] = {"date": {"start": text}}
        elif kind in ("url", "email", "phone_number"):
            out[name] = {kind: text}
        else:
            raise ValueError(f"Notion: column “{name}” ({kind}) can't be filled from plain text; "
                             "write its value in Notion's own format.")
    return out
