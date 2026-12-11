"""Building blocks for everyday company data work - exact and repeatable (same input -> same answer), no AI.

  clean_table      #1 Clean & organise: filter, sort, dedupe, select/rename, remove listed rows, fix formats, limit
  reconcile        #3 Match & reconcile: compare two lists -> matched / amount mismatch / only in A / only in B / duplicates
  check_rules      #4 Check against rules: list of rules over many rows -> violations with severity
(#6 Monitor & alert = a schedule trigger + check_rules + IF "violation_count > 0" + a message.)

Rows are plain dicts (e.g. a Company database block's output rows). Everything here is pure Python, so it is easy
to test and safe to run anywhere. India-specific formats are built in: GSTIN (with check digit), PAN, +91 phones,
Indian date styles (12/11/2026, 12-Nov-2026 ...).
"""

from __future__ import annotations

import datetime as dt
import re
from decimal import Decimal, InvalidOperation
from typing import Any

MAX_ROWS = 50_000

# --------------------------------------------------------------------------- values


def _number(value: Any) -> float | None:
    """'1,25,000.50', '₹ 500', 'INR 99' -> float; None if not a number."""
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if value is None:
        return None
    text = re.sub(r"(?i)^\s*(rs\.?|inr|₹)\s*", "", str(value)).replace(",", "").strip()
    try:
        return float(Decimal(text))
    except (InvalidOperation, ValueError):
        return None


_DATE_FORMATS = ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y", "%d-%b-%Y", "%d %b %Y", "%d %B %Y", "%b %d, %Y",
                 "%Y/%m/%d", "%d/%m/%y", "%d-%m-%y")


def parse_date(value: Any) -> dt.date | None:
    """Indian-style dates first (day before month): 05/11/2026 = 5 November."""
    if isinstance(value, dt.datetime):
        return value.date()
    if isinstance(value, dt.date):
        return value
    if value is None:
        return None
    text = str(value).strip()
    if re.match(r"^\d{4}-\d{2}-\d{2}[T ]", text):  # ISO timestamp
        text = text[:10]
    for fmt in _DATE_FORMATS:
        try:
            return dt.datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    return None


def _text(value: Any) -> str:
    return "" if value is None else str(value).strip()


def loose_key(value: Any) -> str:
    """For matching typed references: case, spaces, dashes, slashes ignored; O->0, I/L->1, S->5 inside digits."""
    text = re.sub(r"[\s\-_/.]", "", _text(value).upper())
    # letters that people type for digits, only when surrounded by digits/at number positions
    return re.sub(r"(?<=\d)[OIL]|[OIL](?=\d)", lambda m: {"O": "0", "I": "1", "L": "1"}[m.group(0)], text)


FORMATS = ("trim", "upper", "lower", "title", "number", "date", "phone_in", "gstin", "pan", "email")

# --------------------------------------------------------------------------- India formats

_GSTIN_CHARS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
_GSTIN_RE = re.compile(r"^\d{2}[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z]$")
_PAN_RE = re.compile(r"^[A-Z]{5}\d{4}[A-Z]$")


def gstin_check_digit(first14: str) -> str:
    """GSTIN check character (mod-36 weighted sum, alternating weights 1 and 2)."""
    total = 0
    for index, char in enumerate(first14):
        product = _GSTIN_CHARS.index(char) * (2 if index % 2 else 1)
        total += product // 36 + product % 36
    return _GSTIN_CHARS[(36 - total % 36) % 36]


def check_gstin(value: Any) -> tuple[str | None, str | None]:
    """-> (clean GSTIN, None) or (None, reason)."""
    text = re.sub(r"\s", "", _text(value).upper())
    if not text:
        return None, "missing"
    if not _GSTIN_RE.match(text):
        return None, "wrong format (expect 15 characters like 29ABCDE1234F1Z5)"
    if not 1 <= int(text[:2]) <= 38 and text[:2] != "97":
        return None, f"unknown state code {text[:2]}"
    if gstin_check_digit(text[:14]) != text[14]:
        return None, "check digit does not match (typo?)"
    return text, None


def _fix(value: Any, kind: str) -> tuple[Any, str | None]:
    """Normalise one value. Returns (new value, problem or None). Empty values are left alone - use a rule with the
    'empty' check to find missing values."""
    if kind not in FORMATS:
        raise ValueError(f"Unknown format '{kind}'. Use {', '.join(FORMATS)}.")
    if value is None or (isinstance(value, str) and not value.strip()):
        return value, None
    if kind == "trim":
        return re.sub(r"\s+", " ", _text(value)), None
    if kind == "upper":
        return _text(value).upper(), None
    if kind == "lower":
        return _text(value).lower(), None
    if kind == "title":
        return _text(value).title(), None
    if kind == "number":
        number = _number(value)
        return (number, None) if number is not None or value in (None, "") else (value, "not a number")
    if kind == "date":
        parsed = parse_date(value)
        return (parsed.isoformat(), None) if parsed else (value, "not a date")
    if kind == "phone_in":
        digits = re.sub(r"\D", "", _text(value))
        if digits.startswith("91") and len(digits) == 12:
            digits = digits[2:]
        if digits.startswith("0") and len(digits) == 11:
            digits = digits[1:]
        if len(digits) == 10 and digits[0] in "6789":
            return "+91" + digits, None
        return value, "not a valid Indian mobile number"
    if kind == "gstin":
        clean, problem = check_gstin(value)
        return (clean, None) if clean else (value, f"GSTIN {problem}")
    if kind == "pan":
        text = re.sub(r"\s", "", _text(value).upper())
        return (text, None) if _PAN_RE.match(text) else (value, "PAN wrong format (expect ABCDE1234F)")
    if kind == "email":
        text = _text(value).lower()
        return (text, None) if re.match(r"^[^@\s]+@[^@\s]+\.[a-z]{2,}$", text) else (value, "not a valid email")
    raise ValueError(f"Unknown format '{kind}'. Use trim, upper, lower, title, number, date, phone_in, gstin, pan or email.")



# --------------------------------------------------------------------------- conditions (shared by filter and rules)

OPERATORS = ("equals", "not_equals", "contains", "not_contains", "starts_with", "gt", "gte", "lt", "lte", "between",
             "in", "not_in", "empty", "not_empty", "older_than_days", "newer_than_days")


def matches(row: dict[str, Any], condition: dict[str, Any], today: dt.date) -> bool:
    """One condition: {"field": "amount", "op": "gt", "value": 5000}. Text compares ignore case and outer spaces."""
    field, op, target = condition.get("field"), condition.get("op", "equals"), condition.get("value")
    if op not in OPERATORS:
        raise ValueError(f"Unknown operator '{op}'. Use one of: {', '.join(OPERATORS)}.")
    if field is None:
        raise ValueError("Each condition needs a field.")
    value = row.get(field)
    if op == "empty":
        return value in (None, "") or (isinstance(value, str) and not value.strip())
    if op == "not_empty":
        return not matches(row, {**condition, "op": "empty"}, today)
    if op in ("older_than_days", "newer_than_days"):
        date = parse_date(value)
        if date is None or _number(target) is None:
            return False
        age = (today - date).days
        return age > _number(target) if op == "older_than_days" else age <= _number(target)
    if op in ("gt", "gte", "lt", "lte", "between"):
        left = _number(value)
        if left is None:
            left_date = parse_date(value)
            if left_date is None:
                return False
            bounds = target if op == "between" else [target]
            dates = [parse_date(b) for b in bounds]
            if None in dates:
                return False
            left, bounds_n = left_date.toordinal(), [d.toordinal() for d in dates]
        else:
            bounds = target if op == "between" else [target]
            bounds_n = [_number(b) for b in bounds]
            if None in bounds_n:
                return False
        if op == "between":
            return len(bounds_n) == 2 and bounds_n[0] <= left <= bounds_n[1]
        right = bounds_n[0]
        return {"gt": left > right, "gte": left >= right, "lt": left < right, "lte": left <= right}[op]
    if op in ("in", "not_in"):
        options = {_text(t).lower() for t in (target if isinstance(target, list) else [target])}
        return (_text(value).lower() in options) == (op == "in")
    left_text, right_text = _text(value).lower(), _text(target).lower()
    left_num, right_num = _number(value), _number(target)
    if op in ("equals", "not_equals"):
        same = left_num == right_num if left_num is not None and right_num is not None else left_text == right_text
        return same == (op == "equals")
    if op == "contains":
        return right_text in left_text
    if op == "not_contains":
        return right_text not in left_text
    return left_text.startswith(right_text)  # starts_with


def _all(row, conditions, today) -> bool:
    return all(matches(row, c, today) for c in conditions)


# --------------------------------------------------------------------------- #1 clean & organise


def rows_from(value: Any) -> list[dict[str, Any]]:
    """Accepts a list of rows, or a block output that has rows ({"rows": [...]}, {"data": [...]}, Sheets values)."""
    if isinstance(value, dict):
        for key in ("rows", "data", "records", "results", "items", "values"):
            if isinstance(value.get(key), list):
                return rows_from(value[key])
        return [value]
    if not isinstance(value, list):
        raise ValueError("Expected a list of rows (e.g. the output of a Company database block).")
    if value and all(isinstance(r, list) for r in value):  # spreadsheet: first row = headings
        header = [str(h) for h in value[0]]
        return [dict(zip(header, r)) for r in value[1:]]
    if len(value) > MAX_ROWS:
        raise ValueError(f"Too many rows ({len(value)}); the limit is {MAX_ROWS}. Filter in the database first.")
    return [r if isinstance(r, dict) else {"value": r} for r in value]


def clean_table(rows: Any, steps: list[dict[str, Any]], today: dt.date | None = None) -> dict[str, Any]:
    """Runs the steps in order. Never touches any database - it returns a cleaned copy of the rows."""
    today = today or dt.date.today()
    table = [dict(r) for r in rows_from(rows)]
    start, removed, problems, log = len(table), 0, [], []
    for number, step in enumerate(steps or [], 1):
        op = step.get("op")
        before = len(table)
        if op == "filter":  # keep rows that match ALL conditions
            conditions = step.get("conditions")
            if not conditions:
                raise ValueError(f"Step {number} (filter) needs conditions, e.g. "
                                 '[{"field": "city", "op": "equals", "value": "Pune"}].')
            table = [r for r in table if _all(r, conditions, today)]
        elif op == "remove_rows":  # "delete listed rows" - from this list only
            field = step.get("field")
            if not field:
                raise ValueError(f"Step {number} (remove_rows) needs a field.")
            if "values" in step:
                drop = {loose_key(v) for v in step.get("values") or []}
                table = [r for r in table if loose_key(r.get(field)) not in drop]
            else:
                conditions = step.get("conditions") or []
                if not conditions:
                    raise ValueError(f"Step {number} (remove_rows) needs values or conditions.")
                table = [r for r in table if not _all(r, conditions, today)]
        elif op == "sort":
            fields = step.get("by") if isinstance(step.get("by"), list) else [step.get("by")]
            descending = str(step.get("order", "asc")).lower().startswith("desc")
            for field in reversed(fields):
                def sort_key(row, f=field):
                    value = row.get(f)
                    number, date = _number(value), parse_date(value)
                    if value in (None, ""):
                        return (1, 0, "")       # empty values always last
                    if number is not None:
                        return (0, number, "")
                    if date is not None:
                        return (0, date.toordinal(), "")
                    return (0, 0, _text(value).lower())
                empties = [r for r in table if r.get(field) in (None, "")]
                filled = sorted([r for r in table if r.get(field) not in (None, "")], key=sort_key, reverse=descending)
                table = filled + empties
        elif op == "dedupe":
            keys = step.get("by") if isinstance(step.get("by"), list) else [step.get("by")]
            seen, kept = set(), []
            for row in table:
                key = tuple(loose_key(row.get(k)) for k in keys)
                if key in seen:
                    continue
                seen.add(key)
                kept.append(row)
            table = kept
        elif op == "select":
            fields = step.get("fields") or []
            table = [{f: r.get(f) for f in fields} for r in table]
        elif op == "rename":
            mapping = step.get("map") or {}
            table = [{mapping.get(k, k): v for k, v in r.items()} for r in table]
        elif op == "format":
            field, kind = step.get("field"), step.get("as")
            for index, row in enumerate(table):
                new, problem = _fix(row.get(field), kind)
                row[field] = new
                if problem:
                    problems.append({"row": index + 1, "field": field, "value": row.get(field), "problem": problem})
        elif op == "limit":
            table = table[: int(step.get("n", 50))]
        else:
            raise ValueError(f"Step {number}: unknown op '{op}'. Use filter, remove_rows, sort, dedupe, select, "
                             "rename, format or limit.")
        if len(table) < before:
            removed += before - len(table)
            log.append(f"step {number} {op}: {before - len(table)} rows removed")
    text = f"{len(table)} rows (from {start})" + (f", {removed} removed" if removed else "") + \
           (f", {len(problems)} values need attention" if problems else "")
    return {"rows": table, "row_count": len(table), "removed": removed, "problems": problems, "log": log, "text": text}


# --------------------------------------------------------------------------- #3 match & reconcile


def reconcile(left: Any, right: Any, left_key: str, right_key: str | None = None, left_amount: str | None = None,
              right_amount: str | None = None, tolerance: float = 0.0, loose: bool = True,
              left_name: str = "A", right_name: str = "B") -> dict[str, Any]:
    """Compares two lists by key (and amount). Typical: payments vs invoices, bank vs books, stock count vs system."""
    right_key = right_key or left_key
    left_rows, right_rows = rows_from(left), rows_from(right)
    normalise = loose_key if loose else (lambda v: _text(v))

    def index(rows, key):
        groups: dict[str, list[dict]] = {}
        for row in rows:
            groups.setdefault(normalise(row.get(key)), []).append(row)
        return groups

    left_index, right_index = index(left_rows, left_key), index(right_rows, right_key)
    matched, mismatched, only_left, only_right, duplicates = [], [], [], [], []
    for key, rows in left_index.items():
        if key == "":
            only_left.extend(rows)
            continue
        if len(rows) > 1:
            duplicates.append({"side": left_name, "key": rows[0].get(left_key), "count": len(rows)})
        others = right_index.get(key)
        if not others:
            only_left.extend(rows)
            continue
        if len(others) > 1:
            duplicates.append({"side": right_name, "key": others[0].get(right_key), "count": len(others)})
        if left_amount and right_amount:
            a = sum(_number(r.get(left_amount)) or 0 for r in rows)
            b = sum(_number(r.get(right_amount)) or 0 for r in others)
            pair = {"key": rows[0].get(left_key), f"{left_name}_amount": round(a, 2), f"{right_name}_amount": round(b, 2),
                    "difference": round(a - b, 2)}
            (matched if abs(a - b) <= tolerance else mismatched).append(pair)
        else:
            matched.append({"key": rows[0].get(left_key), f"{left_name}_rows": len(rows), f"{right_name}_rows": len(others)})
    for key, rows in right_index.items():
        if key == "" or key not in left_index:   # no partner on the left (or no key at all)
            only_right.extend(rows)
    text = (f"{len(matched)} matched, {len(mismatched)} amount differences, {len(only_left)} only in {left_name}, "
            f"{len(only_right)} only in {right_name}" + (f", {len(duplicates)} duplicate keys" if duplicates else ""))
    return {"matched": matched, "amount_mismatch": mismatched, f"only_in_{left_name}": only_left,
            f"only_in_{right_name}": only_right, "duplicates": duplicates, "text": text,
            "summary": {"matched": len(matched), "amount_mismatch": len(mismatched), f"only_in_{left_name}": len(only_left),
                        f"only_in_{right_name}": len(only_right), "duplicates": len(duplicates)}}


# --------------------------------------------------------------------------- #4 check against rules


SEVERITIES = ("low", "medium", "high", "critical")


def check_rules(rows: Any, rules: list[dict[str, Any]], today: dt.date | None = None, id_field: str | None = None,
                ) -> dict[str, Any]:
    """Each rule: {"name": "Refund above limit", "conditions": [{"field": "amount", "op": "gt", "value": 5000}],
    "severity": "high", "message": "Needs CFO approval"}. A row VIOLATES a rule when ALL its conditions are true."""
    today = today or dt.date.today()
    table = rows_from(rows)
    if not rules:
        raise ValueError("Add at least one rule.")
    violations, per_rule = [], {}
    for rule in rules:
        name = rule.get("name") or "rule"
        conditions = rule.get("conditions") or ([rule] if rule.get("field") else [])
        if not conditions:
            raise ValueError(f"Rule '{name}' has no conditions.")
        severity = rule.get("severity", "medium")
        if severity not in SEVERITIES:
            raise ValueError(f"Rule '{name}': severity must be one of {', '.join(SEVERITIES)}.")
        hits = 0
        for index, row in enumerate(table):
            if _all(row, conditions, today):
                hits += 1
                violations.append({"rule": name, "severity": severity, "message": rule.get("message", name),
                                   "record": row.get(id_field) if id_field else index + 1, "row": row})
        per_rule[name] = hits
    order = {s: i for i, s in enumerate(reversed(SEVERITIES))}
    violations.sort(key=lambda v: order[v["severity"]])
    worst = violations[0]["severity"] if violations else None
    text = (f"{len(violations)} rule violations in {len(table)} rows" + (f" (worst: {worst})" if worst else "") +
            "".join(f"; {name}: {count}" for name, count in per_rule.items() if count))
    return {"violations": violations, "violation_count": len(violations), "by_rule": per_rule, "rows_checked": len(table),
            "worst_severity": worst, "passed": not violations, "text": text}
