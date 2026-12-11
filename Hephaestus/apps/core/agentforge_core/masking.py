"""Column masking for sensitive data (names, dates of birth, phone, national ids, account numbers ...).

A company lists sensitive columns in its data dictionary:

    "masking": {"name": "initials", "date_of_birth": "age", "phone": "last4", "ssn": "hide", "visit_note": "redact"}

Every query result that leaves the API - to a workflow, an AI agent or a person without an unmasked role - has those
columns masked. Keys are column NAMES as they come back from a query (the same name masks it in every table).

Masking works on the columns a query returns. Queries that touch a masked column and also rename or compute result
columns are refused, so "SELECT name AS label" cannot slip past. This guards against accidental exposure (e.g. to an
AI provider); for a hard guarantee, give AgentForge's database login a view without the raw columns.
"""

from __future__ import annotations

import datetime as dt
import re
from typing import Any

from .memory import redact_pii

MODES = {
    "hide": "replace with [hidden]",
    "initials": "Jane Ann Doe -> J.A.D.",
    "last4": "only the last 4 characters (phone, SSN, account numbers)",
    "year": "a date -> its year only",
    "age": "a date of birth -> age in years",
    "redact": "free text: emails, phone and card numbers replaced",
}
HIDDEN = "[hidden]"
MASK_STRENGTH = {"hide": 6, "redact": 5, "initials": 4, "last4": 3, "age": 2, "year": 1}  # stricter = higher
_DATE = re.compile(r"^\s*(\d{4})-(\d{2})-(\d{2})")


def validate_masking(raw: Any) -> dict[str, str]:
    """{"Name": "initials"} -> {"name": "initials"}; raises ValueError with a readable reason."""
    if raw in (None, {}):
        return {}
    if not isinstance(raw, dict):
        raise ValueError('masking must be an object like {"name": "initials", "phone": "last4"}.')
    cleaned = {}
    for column, mode in raw.items():
        name = str(column).strip().lower()
        if "." in name:
            raise ValueError(f"masking: use the column name only ('{name.split('.')[-1]}'), not table.column - "
                             "the same column name is masked in every table.")
        if not re.fullmatch(r"[a-z_][a-z0-9_]*", name):
            raise ValueError(f"masking: '{column}' is not a column name.")
        if mode not in MODES:
            raise ValueError(f"masking: '{mode}' for '{column}' must be one of {', '.join(MODES)}.")
        cleaned[name] = mode
    return cleaned


def _as_date(value: Any) -> dt.date | None:
    if isinstance(value, dt.datetime):
        return value.date()
    if isinstance(value, dt.date):
        return value
    match = _DATE.match(str(value))
    if not match:
        return None
    try:
        return dt.date(int(match.group(1)), int(match.group(2)), int(match.group(3)))
    except ValueError:
        return None


def mask_value(value: Any, mode: str, today: dt.date | None = None) -> Any:
    if value is None or value == "":
        return value
    if mode == "hide":
        return HIDDEN
    if mode == "initials":
        parts = re.findall(r"[^\W\d_]+", str(value))
        return ".".join(p[0].upper() for p in parts) + "." if parts else HIDDEN
    if mode == "last4":
        text = re.sub(r"\s", "", str(value))
        return "••••" + text[-4:] if len(text) > 4 else "••••"
    if mode in ("year", "age"):
        date = _as_date(value)
        if date is None:
            return HIDDEN
        if mode == "year":
            return date.year
        today = today or dt.date.today()
        return today.year - date.year - ((today.month, today.day) < (date.month, date.day))
    if mode == "redact":
        return redact_pii(str(value))
    return HIDDEN


def mask_rows(rows: list[dict[str, Any]], masking: dict[str, str], today: dt.date | None = None) -> list[str]:
    """Masks the rows in place; returns the result columns that were masked."""
    if not masking or not rows:
        return []
    columns = {c: masking[c.lower()] for c in rows[0] if c.lower() in masking}
    for row in rows:
        for column, mode in columns.items():
            row[column] = mask_value(row.get(column), mode, today)
    return sorted(columns)


_WHOLE_ROW_FUNCTIONS = re.compile(
    r"\b(row_to_json|to_json|to_jsonb|json_agg|jsonb_agg|json_object_agg|jsonb_object_agg|json_populate_record|"
    r"jsonb_populate_record|hstore|record_out|row|textin|array_to_json)\s*\(")
_NOT_ALIASES = {"on", "where", "join", "left", "right", "inner", "outer", "cross", "full", "natural", "group",
                "order", "limit", "offset", "union", "except", "intersect", "using", "lateral", "having", "window",
                "fetch", "for", "as", "select", "from", "and", "or", "not", "with", "values"}
_STRINGS = re.compile(r"'(?:[^']|'')*'")


def _row_names(text: str) -> set[str]:
    """Table names, table aliases and CTE/subquery aliases a query defines (each can stand for a WHOLE row)."""
    names = set()
    for table, alias in re.findall(r"\b(?:from|join)\s+(?:lateral\s+)?([\w.\"]+)(?:\s+(?:as\s+)?([a-z_]\w*))?", text):
        names.add(table.strip('"').split(".")[-1])
        if alias and alias not in _NOT_ALIASES:
            names.add(alias)
    names.update(re.findall(r"\b([a-z_]\w*)\s+as\s*(?:not\s+)?(?:materialized\s+)?\(", text))   # WITH x AS (
    names.update(_subquery_aliases(text))
    return {n for n in names if n and n not in _NOT_ALIASES}


def _subquery_aliases(text: str) -> set[str]:
    """Aliases right after a parenthesised SELECT: '(SELECT ...) t' -> {'t'} (not 'count(*) AS n')."""
    found = set()
    for start in (m.start() for m in re.finditer(r"\(\s*(?:select|with|values)\b", text)):
        depth = 0
        for index in range(start, len(text)):
            depth += {"(": 1, ")": -1}.get(text[index], 0)
            if depth == 0:
                alias = re.match(r"\s*(?:as\s+)?([a-z_]\w*)", text[index + 1:])
                if alias and alias.group(1) not in _NOT_ALIASES:
                    found.add(alias.group(1))
                break
    return found


def _whole_row_problem(text: str, masked_tables: set[str]) -> str | None:
    """Ways to read every column of a row without naming any column - so name-based masking would never see them:
    row_to_json(p), to_jsonb(t), ROW(p.*), SELECT p / p::text, column alias lists (AS t(a, b)), U&"..." names."""
    if re.search(r"\bu&\"", text):
        return "Escaped column names (U&\"...\") are not allowed on a database with masked columns."
    if not any(re.search(rf"\b{re.escape(t)}\b", text) for t in masked_tables):
        return None
    code = _STRINGS.sub("''", text)
    if _WHOLE_ROW_FUNCTIONS.search(code):
        return ("This query reads a table with masked columns as a whole row (row_to_json, to_jsonb, ROW(...) ...). "
                "Select the columns you need by name so they can be masked.")
    if re.search(r"\)\s*(?:as\s+)?(?!over\b|filter\b|within\b)[a-z_]\w*\s*\(", code):
        return ("This query renames columns with an alias list (AS t(a, b)) on a table with masked columns. "
                "Select the columns by their own names so they can be masked.")
    names = _row_names(code)
    for part in re.findall(r"\bselect\b(.*?)(?:\bfrom\b|$)", code, re.S):
        for name in names:
            if re.search(rf"(?<![\w.\"]){re.escape(name)}(?![\w\"])(?!\s*\.)", part):
                return (f"This query returns the whole row '{name}' of a table with masked columns. "
                        f"Select its columns by name ({name}.column) so they can be masked.")
    return None


def evasion_problem(sql: str, result_columns: list[str], masking: dict[str, str],
                    real_columns: set[str], masked_tables: set[str] | None = None) -> str | None:
    """A query that mentions a masked column may only return real, un-renamed columns (then masking applies).

    Catches 'name AS label', 'upper(name) x', 'phone || ''' and other ways a masked value could come back under a
    different column name - and, for tables that hold masked columns (`masked_tables`), whole-row reads that never
    name a column (row_to_json(p), SELECT p, alias lists, escaped names). Returns the reason to refuse, or None.
    This is the backup check: the hard guarantee is a database view that already holds masked values."""
    text = sql.lower()
    if masking:
        problem = _whole_row_problem(text, {t.lower().split(".")[-1] for t in (masked_tables or set())})
        if problem:
            return problem
    touched = sorted(c for c in masking if re.search(rf"\b{re.escape(c)}\b", text))
    if not touched:
        return None
    # only the SELECT lists matter: 'FROM customers AS c' / 'JOIN orders o' are table aliases and fine
    renamed = False
    for part in re.findall(r"\bselect\b(.*?)(?:\bfrom\b|$)", text, re.S):
        items = " ".join(part.split()).removeprefix("distinct ").split(",")
        # an item with two words ("name label", "upper(name) x", "name as label") renames its column
        renamed = renamed or any(re.search(r"[\w\)\]\"`]\s+[\"`\[]?[a-z_]", item.strip()) for item in items)
    computed = [c for c in result_columns if c.lower() not in real_columns]
    if renamed or computed:
        return (f"This query uses masked column(s) {', '.join(touched)} and renames or computes result columns"
                f"{' (' + ', '.join(computed[:5]) + ')' if computed else ''}. Select masked columns as they are "
                "(no AS / functions on them) so they can be masked.")
    return None
