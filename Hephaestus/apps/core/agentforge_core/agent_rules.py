"""Rule: AI agents only READ company data. They never change a database.

Reading goes through read-only tools (Company database on a read-only connection, Business objects, Knowledge,
FHIR read). Changing records is only possible in a FIXED workflow step a person placed and configured ("Update
records" block, after a Human Approval) or through an Ontology action a person runs - never as a tool an AI agent
can call. Checked when a run starts (API), when an agent calls a tool (worker) and at the write endpoint (API).
"""

from __future__ import annotations

import re
from typing import Any, Iterator

# tools that change company data - never allowed inside an AI agent (or its sub-agents)
AGENT_WRITE_TOOL_TYPES = frozenset({"update_records"})
AGENT_TOOL_ID_PREFIX = "tool:"  # node id the worker gives a tool call made by an agent

MAX_ROUTER_DEPTH = 2  # a routed agent may route once more - never a loop of front desks

READ_ONLY_MESSAGE = ("AI agents can only read company data; they never change a database. To change records, add an "
                     "'Update records' step to the workflow itself (after a Human Approval), or use an Ontology action.")


def _agent_tools(config: dict[str, Any], path: str) -> Iterator[tuple[str, str, dict[str, Any]]]:
    for tool in config.get("tools") or []:
        if not isinstance(tool, dict):
            continue
        node = tool.get("node") if isinstance(tool.get("node"), dict) else tool
        tool_type = str(node.get("type") or "")
        name = str(tool.get("name") or node.get("label") or tool_type)
        yield f"{path} > {name}", tool_type, node.get("config") if isinstance(node.get("config"), dict) else {}
        if tool_type == "agent" and isinstance(node.get("config"), dict):  # sub-agent: its tools count too
            yield from _agent_tools(node["config"], f"{path} > {name}")


def agent_write_tools(ir: dict[str, Any]) -> list[str]:
    """Labels of write tools given to an AI agent anywhere in the workflow, e.g. ['Lab coordinator > fix_record']."""
    nodes = ir.get("nodes") or {}
    found = []
    for node in nodes.values() if isinstance(nodes, dict) else nodes:
        if isinstance(node, dict) and node.get("type") == "agent" and isinstance(node.get("config"), dict):
            label = str(node.get("label") or node.get("id") or "AI agent")
            found += [where for where, kind, _ in _agent_tools(node["config"], label) if kind in AGENT_WRITE_TOOL_TYPES]
    return found


# ---------------------------------------------------------------- AI agents never write queries
# Not even read-only SELECTs. An agent reads company data through Business objects (the AI names an approved type and
# filters; code builds the query) or through a FIXED query a person saved in the workflow. Schema tools (list_tables,
# describe_table) stay: they return names, never data.

NO_AI_SQL_MESSAGE = ("AI agents can't write database queries. Give the agent a Business objects tool (it asks for "
                     "approved object types by name and the code builds the query), or give this tool a fixed query "
                     "written by a person.")


def is_ai_sql_tool(tool_type: str, config: dict[str, Any]) -> bool:
    """A database tool whose SQL the AI would write: action 'query' (the default) with no fixed sql."""
    return tool_type == "database" and (config.get("action") or "query") == "query" and not str(config.get("sql") or "").strip()


def _agent_nodes(ir: dict[str, Any]) -> Iterator[dict[str, Any]]:
    nodes = ir.get("nodes") or {}
    for node in nodes.values() if isinstance(nodes, dict) else nodes:
        if isinstance(node, dict) and node.get("type") == "agent" and isinstance(node.get("config"), dict):
            yield node


def agent_sql_tools(ir: dict[str, Any]) -> list[str]:
    """Agent tools (sub-agents included) that would let the AI write SQL, e.g. ['Clinic assistant > query']."""
    found = []
    for node in _agent_nodes(ir):
        label = str(node.get("label") or node.get("id") or "AI agent")
        found += [where for where, kind, config in _agent_tools(node["config"], label) if is_ai_sql_tool(kind, config)]
    return found


def normalise_sql(sql: Any) -> str:
    return " ".join(str(sql or "").split()).rstrip(";").strip().lower()


def saved_queries(definition: dict[str, Any]) -> set[str]:
    """Every query a person wrote in a saved workflow: top-level database blocks and fixed agent tools (any depth)."""
    found: set[str] = set()

    def walk(value: Any) -> None:
        if isinstance(value, dict):
            config = value.get("config")
            if value.get("type") == "database" and isinstance(config, dict) and str(config.get("sql") or "").strip():
                found.add(normalise_sql(config["sql"]))
            for child in value.values():
                walk(child)
        elif isinstance(value, list):
            for child in value:
                walk(child)

    walk(definition or {})
    return found


_PLACEHOLDER = re.compile(r"\{\{.*?\}\}")


def _template_pattern(template: str) -> re.Pattern[str]:
    """A saved query with {{ ... }} fill-ins -> a pattern where each fill-in may only be ONE plain value: inside quotes
    any text without a quote; outside quotes a number, a quoted text without quotes, or a single word. Spaces, ';',
    quotes and brackets can never be added - so a filled-in value can't change the query."""
    parts, last = [], 0
    for match in _PLACEHOLDER.finditer(template):
        before = template[last:match.start()]
        parts.append(re.escape(before))
        inside_quotes = template[:match.start()].count("'") % 2 == 1
        parts.append(r"[^']*" if inside_quotes else r"(?:-?\d+(?:\.\d+)?|'[^']*'|[\w.@:+-]+)")
        last = match.end()
    parts.append(re.escape(template[last:]))
    return re.compile("^" + "".join(parts) + "$")


def query_is_saved(sql: Any, saved: set[str]) -> bool:
    """True when `sql` is one of the queries a person saved in the workflow (fill-ins: one plain value each)."""
    wanted = normalise_sql(sql)
    if not wanted:
        return False
    if wanted in saved:
        return True
    return any("{{" in template and _template_pattern(template).match(wanted) for template in saved)
