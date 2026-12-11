"use client";
/**
 * Markdown for chat answers (the Hephaestus assistant): headings, **bold**, *italic*, `code`, ``` code blocks ```,
 * bullet / numbered lists, | tables |, --- rules, and "<br>" inside table cells.
 * Safe by construction: it only builds React elements from text - no HTML string is ever injected, links stay text.
 * Works on half-written (streaming) text: an unfinished table or code block just shows as it is so far.
 */
import { Fragment, type ReactNode } from "react";

/** **bold**, *italic* / _italic_, `code` inside one line. */
function inline(text: string, keyBase: string): ReactNode[] {
  const out: ReactNode[] = [];
  const pattern = /(\*\*[^*]+\*\*|`[^`]+`|\*[^*\s][^*]*\*|_[^_\s][^_]*_)/g;
  let last = 0;
  let i = 0;
  for (const match of text.matchAll(pattern)) {
    const at = match.index ?? 0;
    if (at > last) out.push(<Fragment key={`${keyBase}-t${i++}`}>{text.slice(last, at)}</Fragment>);
    const token = match[0];
    const key = `${keyBase}-m${i++}`;
    if (token.startsWith("**")) out.push(<strong key={key}>{inline(token.slice(2, -2), key)}</strong>);
    else if (token.startsWith("`")) out.push(<code key={key} className="md-code">{token.slice(1, -1)}</code>);
    else out.push(<em key={key}>{inline(token.slice(1, -1), key)}</em>);
    last = at + token.length;
  }
  if (last < text.length) out.push(<Fragment key={`${keyBase}-t${i++}`}>{text.slice(last)}</Fragment>);
  return out;
}

/** A table cell may hold "<br>" (common in AI answers): shown as line breaks, never as HTML. */
function cell(text: string, key: string): ReactNode {
  const parts = text.split(/<br\s*\/?>/i);
  return parts.map((part, i) => <Fragment key={`${key}-${i}`}>{i > 0 && <br />}{inline(part.trim(), `${key}-${i}`)}</Fragment>);
}

const splitRow = (line: string) => line.trim().replace(/^\|/, "").replace(/\|$/, "").split("|").map((c) => c.trim());
const isSeparator = (line: string) => /^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$/.test(line);
const isTableLine = (line: string) => line.trim().startsWith("|");

export default function ChatMarkdown({ text }: { text: string }) {
  const lines = text.replace(/\r\n/g, "\n").split("\n");
  const blocks: ReactNode[] = [];
  let i = 0;
  let k = 0;
  while (i < lines.length) {
    const line = lines[i];
    const trimmed = line.trim();
    const key = `b${k++}`;

    if (!trimmed) { i++; continue; }

    if (trimmed.startsWith("```")) {                       // code block (may still be streaming)
      const body: string[] = [];
      i++;
      while (i < lines.length && !lines[i].trim().startsWith("```")) body.push(lines[i++]);
      i++;
      blocks.push(<pre key={key} className="md-pre"><code>{body.join("\n")}</code></pre>);
      continue;
    }

    if (/^(-{3,}|\*{3,}|_{3,})$/.test(trimmed)) { blocks.push(<hr key={key} className="md-hr" />); i++; continue; }

    const heading = /^(#{1,4})\s+(.*)$/.exec(trimmed);
    if (heading) {
      const level = heading[1].length;
      const content = inline(heading[2], key);
      blocks.push(level <= 2 ? <h3 key={key} className="md-h">{content}</h3> : <h4 key={key} className="md-h">{content}</h4>);
      i++;
      continue;
    }

    if (isTableLine(line) && i + 1 < lines.length && isSeparator(lines[i + 1])) {
      const head = splitRow(line);
      const rows: string[][] = [];
      i += 2;
      while (i < lines.length && isTableLine(lines[i])) rows.push(splitRow(lines[i++]));
      blocks.push(
        <div key={key} className="md-table-wrap">
          <table className="md-table">
            <thead><tr>{head.map((h, c) => <th key={c}>{cell(h, `${key}-h${c}`)}</th>)}</tr></thead>
            <tbody>{rows.map((row, r) => (
              <tr key={r}>{head.map((_, c) => <td key={c}>{cell(row[c] ?? "", `${key}-${r}-${c}`)}</td>)}</tr>
            ))}</tbody>
          </table>
        </div>,
      );
      continue;
    }

    if (/^([-*•])\s+/.test(trimmed)) {                    // bullet list
      const items: string[] = [];
      while (i < lines.length && /^\s*([-*•])\s+/.test(lines[i])) items.push(lines[i++].trim().replace(/^([-*•])\s+/, ""));
      blocks.push(<ul key={key} className="md-list">{items.map((it, j) => <li key={j}>{inline(it, `${key}-${j}`)}</li>)}</ul>);
      continue;
    }

    if (/^\d+[.)]\s+/.test(trimmed)) {                    // numbered list
      const items: string[] = [];
      while (i < lines.length && /^\s*\d+[.)]\s+/.test(lines[i])) items.push(lines[i++].trim().replace(/^\d+[.)]\s+/, ""));
      blocks.push(<ol key={key} className="md-list">{items.map((it, j) => <li key={j}>{inline(it, `${key}-${j}`)}</li>)}</ol>);
      continue;
    }

    const para: string[] = [];                             // paragraph: lines until a blank line or another block
    while (i < lines.length && lines[i].trim() && !/^(#{1,4}\s|```|[-*•]\s|\d+[.)]\s)/.test(lines[i].trim())
           && !(isTableLine(lines[i]) && i + 1 < lines.length && isSeparator(lines[i + 1]))) para.push(lines[i++]);
    if (!para.length) { para.push(lines[i++]); }
    blocks.push(<p key={key} className="md-p">{para.map((l, j) => <Fragment key={j}>{j > 0 && <br />}{inline(l, `${key}-${j}`)}</Fragment>)}</p>);
  }
  return <div className="md">{blocks}</div>;
}
