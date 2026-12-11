"""Readable emails from AI answers - pure functions, no I/O.

An AI Agent's answer often mixes Markdown (## headings, **bold**, - lists) and a ```json block. Sent as-is, the
person gets symbols, \\n and braces (24 Nov: the TaskFlow report). Here it becomes:
  - plain text without Markdown symbols (the text/plain part), and
  - simple HTML (the text/html part): headings, bold, lists, clickable links, line breaks.
A JSON block is first written out as headings and lists ("Leads" -> 1. Company: ... / Website: ...).
"""

from __future__ import annotations

import html
import json
import re
from typing import Any

_FENCE = re.compile(r"```(?:json)?\s*(.*?)```", re.S | re.I)
_URL = re.compile(r"(https?://[^\s<>\"')\]]+)")


def _title(key: str) -> str:
    return re.sub(r"[_\-]+", " ", key).strip().capitalize()


def json_to_markdown(value: Any, level: int = 2) -> str:
    """Any JSON value -> Markdown a person can read (headings for keys, numbered entries for lists of objects)."""
    if isinstance(value, dict):
        parts = []
        for key, item in value.items():
            if isinstance(item, (dict, list)):
                parts.append(f"{'#' * min(level, 4)} {_title(key)}\n\n{json_to_markdown(item, level + 1)}")
            elif isinstance(item, str) and ("\n" in item or len(item) > 200):   # a written section (a report ...)
                parts.append(f"{'#' * min(level, 4)} {_title(key)}\n\n{item.strip()}")
            else:
                parts.append(f"**{_title(key)}:** {item if item not in (None, '') else 'not given'}")
        return "\n\n".join(parts)
    if isinstance(value, list):
        if all(isinstance(i, dict) for i in value) and value:
            entries = []
            for n, item in enumerate(value, 1):
                lines = [f"- {_title(k)}: {v if v not in (None, '') else 'not given'}"
                         for k, v in item.items() if not isinstance(v, (dict, list))]
                head = next((str(item[k]) for k in ("name", "company_name", "company", "title", "subject", "to")
                             if item.get(k)), f"Item {n}")
                body = "\n".join(lines)
                nested = [json_to_markdown({k: v}, level + 1) for k, v in item.items() if isinstance(v, (dict, list))]
                entries.append(f"**{n}. {head}**\n{body}" + ("\n\n" + "\n\n".join(nested) if nested else ""))
            return "\n\n".join(entries)
        return "\n".join(f"- {i}" for i in value) if value else "- none"
    return str(value)


def expand_json_blocks(text: str) -> str:
    """```json {...}``` blocks (and a body that is only JSON) -> readable Markdown; other code is left alone."""
    def replace(match: re.Match[str]) -> str:
        try:
            return json_to_markdown(json.loads(match.group(1)))
        except ValueError:
            return match.group(0)
    text = _FENCE.sub(replace, text)
    stripped = text.strip()
    if stripped[:1] in "{[":
        try:
            return json_to_markdown(json.loads(stripped))
        except ValueError:
            pass
    return text


def _inline_html(text: str) -> str:
    out = html.escape(text, quote=False)
    out = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", out)
    out = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<em>\1</em>", out)
    out = re.sub(r"\[([^\]]+)\]\((https?://[^)\s]+)\)", r'<a href="\2">\1</a>', out)
    return re.sub(r'(?<!href=")(https?://[^\s<>"\]]+)', r'<a href="\1">\1</a>', out)


def markdown_to_html(text: str) -> str:
    """The Markdown AI answers use -> simple, email-safe HTML."""
    lines, out, in_list = text.replace("\r\n", "\n").split("\n"), [], ""
    in_code = False

    def close_list() -> None:
        nonlocal in_list
        if in_list:
            out.append(f"</{in_list}>")
            in_list = ""

    for line in lines:
        if line.strip().startswith("```"):
            close_list()
            out.append("</pre>" if in_code else "<pre>")
            in_code = not in_code
            continue
        if in_code:
            out.append(html.escape(line))
            continue
        stripped = line.strip()
        heading = re.match(r"^(#{1,6})\s+(.*)$", stripped)
        bullet = re.match(r"^[-*•]\s+(.*)$", stripped)
        numbered = re.match(r"^\d+[.)]\s+(.*)$", stripped)
        if heading:
            close_list()
            size = min(len(heading.group(1)) + 1, 4)
            out.append(f"<h{size}>{_inline_html(heading.group(2))}</h{size}>")
        elif bullet or numbered:
            kind = "ul" if bullet else "ol"
            if in_list != kind:
                close_list()
                out.append(f"<{kind}>")
                in_list = kind
            out.append(f"<li>{_inline_html((bullet or numbered).group(1))}</li>")
        elif not stripped:
            close_list()
        elif stripped in ("---", "***"):
            close_list()
            out.append("<hr>")
        else:
            close_list()
            out.append(f"<p>{_inline_html(stripped)}</p>")
    close_list()
    if in_code:
        out.append("</pre>")
    return ('<div style="font-family:Arial,Helvetica,sans-serif;font-size:14px;line-height:1.5;color:#222">'
            + "\n".join(out) + "</div>")


def markdown_to_text(text: str) -> str:
    """Plain text without Markdown symbols (for the text/plain part)."""
    out = re.sub(r"^#{1,6}\s+", "", text, flags=re.M)
    out = re.sub(r"\*\*(.+?)\*\*", r"\1", out)
    out = re.sub(r"\[([^\]]+)\]\((https?://[^)\s]+)\)", r"\1 (\2)", out)
    out = re.sub(r"^```\w*\s*$", "", out, flags=re.M)
    return re.sub(r"\n{3,}", "\n\n", out).strip() + "\n"


def looks_like_markdown(text: str) -> bool:
    return bool(re.search(r"(^#{1,6}\s|\*\*[^*]+\*\*|^[-*]\s|```|^\d+\.\s)", text, re.M))


def readable_email(body: str) -> tuple[str, str | None]:
    """An email body (possibly an AI answer) -> (plain text, HTML or None when it is already plain prose)."""
    expanded = expand_json_blocks(body)
    # an AI answer sometimes carries literal "\n" inside JSON strings that were not decoded
    expanded = expanded.replace("\\n", "\n")
    if not looks_like_markdown(expanded):
        return expanded, None
    return markdown_to_text(expanded), markdown_to_html(expanded)
