"""Skills (SKILL.md): written instructions an AI Agent follows for a repetitive task.

A skill is the standard SKILL.md file - YAML front matter with `name` and `description`, then Markdown instructions:

    ---
    name: invoice-disputes
    description: Use when a customer says an invoice is wrong.
    ---
    1. Find the order first ...

A workspace keeps its skills; an AI Agent block lists the ones it uses, each in one of two modes:
  * "always"       - the instructions are part of every run (a repetitive task the agent must always do the same way);
  * "when_needed"  - the agent sees only the name + description, and reads the full instructions with the
                     `use_skill` tool when the situation matches (many skills, few tokens).
The API copies the chosen skills into the run when it starts (config["_skills"]), so a run always uses the exact
text it started with, and the worker never calls back for them.
"""

from __future__ import annotations

import re
from typing import Any

SKILL_TOOL = "use_skill"
MODES = ("always", "when_needed")
MAX_SKILLS_PER_AGENT = 20
MAX_NAME = 64
MAX_DESCRIPTION = 1024
MAX_BODY = 30_000          # characters of instructions per skill
NAME = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
_FRONT = re.compile(r"\A---\s*\n(.*?)\n---\s*(?:\n|\Z)", re.S)


def slug(text: Any) -> str:
    """A SKILL.md name: lower-case letters, digits and single hyphens ("Invoice Disputes!" -> "invoice-disputes")."""
    return re.sub(r"-{2,}", "-", re.sub(r"[^a-z0-9]+", "-", str(text or "").lower())).strip("-")[:MAX_NAME]


def check(name: Any, description: Any, body: Any) -> list[str]:
    """Problems with a skill ([] = fine)."""
    problems = []
    if not isinstance(name, str) or not NAME.match(name) or len(name) > MAX_NAME:
        problems.append(f"The name must be lower-case letters, digits and hyphens (at most {MAX_NAME}), e.g. "
                        "'invoice-disputes'.")
    if not isinstance(description, str) or not description.strip():
        problems.append("Add a description: what the skill is for and WHEN to use it.")
    elif len(description) > MAX_DESCRIPTION:
        problems.append(f"The description is too long (at most {MAX_DESCRIPTION} characters).")
    if not isinstance(body, str) or not body.strip():
        problems.append("Add the instructions.")
    elif len(body) > MAX_BODY:
        problems.append(f"The instructions are too long ({len(body):,} characters; at most {MAX_BODY:,}). Keep the "
                        "steps short and move long reference material into a knowledge base.")
    return problems


def _scalar(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        value = value[1:-1]
    return value


def parse_skill_md(text: str) -> dict[str, str]:
    """SKILL.md text -> {"name", "description", "body"}. Only the simple front matter SKILL.md uses (key: value,
    including folded '>' / literal '|' blocks); other keys are ignored. Raises ValueError when it is not a SKILL.md."""
    text = (text or "").replace("\r\n", "\n").lstrip("﻿")
    match = _FRONT.match(text)
    if not match:
        raise ValueError("A SKILL.md starts with front matter between '---' lines, with 'name:' and 'description:'.")
    fields: dict[str, str] = {}
    lines = match.group(1).split("\n")
    i = 0
    while i < len(lines):
        line = lines[i]
        found = re.match(r"^([A-Za-z_][\w-]*)\s*:\s*(.*)$", line)
        i += 1
        if not found:
            continue
        key, value = found.group(1).lower(), found.group(2)
        if value.strip() in (">", "|", ">-", "|-"):   # a block: the indented lines after it
            block = []
            while i < len(lines) and (lines[i].startswith((" ", "\t")) or not lines[i].strip()):
                block.append(lines[i].strip())
                i += 1
            if value.strip().startswith(">"):   # folded: one paragraph
                fields[key] = " ".join(b for b in block if b).strip()
            else:                               # literal: keep the lines
                fields[key] = "\n".join(block).strip()
        else:
            fields[key] = _scalar(value)
    body = text[match.end():].strip()
    return {"name": fields.get("name", ""), "description": fields.get("description", ""), "body": body}


def to_skill_md(name: str, description: str, body: str) -> str:
    """The standard file. The description is written as a folded block, so any characters stay valid YAML."""
    folded = "\n".join(f"  {line}" for line in description.strip().splitlines() or [""])
    return f"---\nname: {name}\ndescription: >-\n{folded}\n---\n\n{body.strip()}\n"


def instructions(skills: list[dict[str, Any]]) -> list[str]:
    """System messages for an agent's skills: each "always" skill in full; one list of the "when needed" ones."""
    messages = []
    for skill in skills:
        if skill.get("mode") == "always":
            messages.append(f"Skill '{skill['name']}' - follow these instructions:\n\n{skill['body']}")
    on_demand = [s for s in skills if s.get("mode") != "always"]
    if on_demand:
        listed = "\n".join(f"- {s['name']}: {s['description']}" for s in on_demand)
        messages.append(f"Skills you can use. When a task matches one, FIRST call {SKILL_TOOL} with its name and "
                        f"follow the instructions it returns:\n{listed}")
    return messages


def tool_definition(skills: list[dict[str, Any]]) -> dict[str, Any] | None:
    names = [s["name"] for s in skills if s.get("mode") != "always"]
    if not names:
        return None
    return {"type": "function", "function": {
        "name": SKILL_TOOL,
        "description": "Read a skill's full instructions. Use it before a task that matches the skill's description.",
        "parameters": {"type": "object", "properties": {"name": {"type": "string", "enum": names}},
                       "required": ["name"], "additionalProperties": False},
    }}


def read(skills: list[dict[str, Any]], arguments: dict[str, Any]) -> str:
    """The use_skill tool: the skill's instructions (only skills given to this agent)."""
    wanted = str(arguments.get("name") or "")
    for skill in skills:
        if skill["name"] == wanted:
            return f"Skill '{skill['name']}':\n\n{skill['body']}"
    known = ", ".join(s["name"] for s in skills) or "none"
    raise ValueError(f"No skill named '{wanted[:64]}'. Skills of this agent: {known}.")


def choices(config: dict[str, Any]) -> list[dict[str, Any]]:
    """The agent block's own choice: [{"id": <skill id>, "mode": "always" | "when_needed"}] (bad entries dropped)."""
    out = []
    for item in config.get("skills") or []:
        if isinstance(item, dict) and isinstance(item.get("id"), int) and not isinstance(item.get("id"), bool):
            out.append({"id": item["id"], "mode": item.get("mode") if item.get("mode") in MODES else "when_needed"})
    return out[:MAX_SKILLS_PER_AGENT]
