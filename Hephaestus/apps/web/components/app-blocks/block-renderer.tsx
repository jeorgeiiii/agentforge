"use client";
/**
 * Draws one app block, in the builder's preview and in the published app alike, so the preview is the real thing.
 * Data is fetched by the person looking at it; a block they cannot use says so instead of showing an empty table.
 */
import { CircleAlert, Lock, RotateCw } from "lucide-react";
import { useCallback, useEffect, useMemo, useState } from "react";
import { ApiError, approveActionRequest, decideApproval, getBlockData, rejectActionRequest, type AppBlock,
  type BlockData } from "@/lib/api";
import { money } from "@/lib/format";
import { AgentChat, AgentForm, RowActionPanel } from "./agent-blocks";
import ChartBlock from "./chart";
import ObjectBlock from "./object-blocks";

type Props = { appId: number | string; block: AppBlock; version: "live" | "draft"; refreshKey?: number };

function Markdown({ text }: { text: string }) {
  // Small, safe subset: headings, bold, paragraphs. No HTML is ever injected.
  return (
    <div className="ab-text">
      {text.split(/\n{2,}/).map((para, i) => {
        const heading = /^(#{1,3})\s+(.*)$/.exec(para.trim());
        const inline = (line: string) => line.split(/(\*\*[^*]+\*\*)/g).map((part, j) =>
          part.startsWith("**") && part.endsWith("**") ? <strong key={j}>{part.slice(2, -2)}</strong> : <span key={j}>{part}</span>);
        if (heading) {
          const level = heading[1].length;
          return level === 1 ? <h2 key={i}>{inline(heading[2])}</h2> : level === 2 ? <h3 key={i}>{inline(heading[2])}</h3> : <h4 key={i}>{inline(heading[2])}</h4>;
        }
        return <p key={i}>{para.split("\n").map((line, j) => <span key={j}>{j > 0 && <br />}{inline(line)}</span>)}</p>;
      })}
    </div>
  );
}

export default function BlockRenderer(props: Props) {
  if (props.block.type.startsWith("object_")) return <ObjectBlock {...props} />;
  if (props.block.type === "chart") return <ChartBlock {...props} />;
  return <QueryBlock {...props} />;
}

function QueryBlock({ appId, block, version, refreshKey = 0 }: Props) {
  const config = block.config as Record<string, unknown>;
  const needsData = block.type !== "text" && block.type !== "agent_form" && block.type !== "agent_chat";
  const [data, setData] = useState<BlockData | null>(null);
  const [error, setError] = useState<{ message: string; denied: boolean; missing: boolean } | null>(null);
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(0);
  const [actionRow, setActionRow] = useState<{ key: string; row: Record<string, unknown> } | null>(null);

  const load = useCallback(() => {
    if (!needsData) return;
    setData(null); setError(null);
    getBlockData(appId, block.id, version).then(setData).catch((e) =>
      setError({ message: e instanceof Error ? e.message : "Could not load this block.",
                 denied: e instanceof ApiError && e.status === 403, missing: e instanceof ApiError && e.status === 404 }));
  }, [appId, block.id, version, needsData]);
  // Reload only when asked (the builder bumps refreshKey after each save), never on every keystroke:
  // each load runs a query on the customer's database and writes an audit entry.
  useEffect(load, [load, refreshKey]);

  const title = typeof config.title === "string" && config.title ? config.title
    : block.type === "metric" && error && typeof config.label === "string" ? config.label : null;
  const pageSize = Number(config.page_size) || 20;
  const rows = useMemo(() => {
    const all = data?.rows ?? [];
    const q = search.trim().toLowerCase();
    return q ? all.filter((r) => Object.values(r).some((v) => String(v ?? "").toLowerCase().includes(q))) : all;
  }, [data, search]);

  if (block.type === "text") return <Markdown text={String(config.markdown ?? "")} />;
  if (block.type === "agent_form" || block.type === "agent_chat") {
    if (!config.agent_id) return <div className="ab-state"><span>Choose the agent for this block in its settings.</span></div>;
    const Agent = block.type === "agent_form" ? AgentForm : AgentChat;
    const heading = typeof config.title === "string" && config.title ? config.title : null;
    return (
      <section className="ab-block-body" aria-label={heading ?? undefined}>
        {heading && <h3 className="ab-block-title">{heading}</h3>}
        <Agent appId={appId} blockId={block.id} version={version} config={config} refreshKey={refreshKey} />
      </section>
    );
  }
  if ((block.type === "table" && !config.query_id) || (block.type === "metric" && !config.query_id && !config.count)) {
    return <div className="ab-state"><span>Choose the data for this {block.type === "table" ? "table" : "metric"} in its settings.</span></div>;
  }

  let body: React.ReactNode;
  if (error && error.missing && version === "draft") {
    body = <div className="ab-state"><span>This block shows its data once the draft is saved.</span></div>;
  } else if (error) {
    body = error.denied
      ? <div className="ab-state"><Lock size={18} aria-hidden /><span>You don&apos;t have access to this.</span></div>
      : <div className="ab-state error" role="alert"><CircleAlert size={18} aria-hidden /><span>{error.message}</span>
          <button type="button" className="btn small" onClick={load}><RotateCw size={14} aria-hidden /> Try again</button></div>;
  } else if (!data) {
    body = <div className="ab-skeleton" aria-busy="true" aria-label="Loading" />;
  } else if (block.type === "metric") {
    const v = data.value;
    const n = typeof v === "number" ? v : Number(v);
    const shown = v === null || v === undefined ? "-" : config.format === "money" && !Number.isNaN(n) ? money(n)
      : config.format === "percent" && !Number.isNaN(n) ? `${Math.round(n * 100)}%`
      : !Number.isNaN(n) ? n.toLocaleString() : String(v);
    body = <div className="ab-metric"><span className="ab-metric-value">{shown}</span><span className="ab-metric-label">{String(config.label ?? "")}</span></div>;
  } else if (block.type === "approvals") {
    body = <ApprovalList items={data.items ?? []} onDone={load} />;
  } else if (block.type === "latest_result") {
    body = !data.finished_at ? <p className="muted">&apos;{data.workflow}&apos; has not finished a run yet.</p> : (
      <div className="ab-latest">
        <p className="muted help-small">From &apos;{data.workflow}&apos; · {new Date(data.finished_at).toLocaleString()}</p>
        {data.text ? <Markdown text={data.text} /> : <pre className="rv-json">{JSON.stringify(data.data, null, 2)}</pre>}
        {data.citations && <p className={`help-small ${data.citations.status === "verified" ? "muted" : "form-error"}`}>
          Sources: {data.citations.message}</p>}
      </div>
    );
  } else if (block.type === "task_list") {
    const tasks = data.tasks ?? [];
    body = tasks.length === 0 ? <p className="muted">Nothing open. Nice.</p> : (
      <ul className="ab-tasks">
        {tasks.map((t) => (
          <li key={t.id}><strong>{t.title}</strong>
            <span className="muted">{[t.assignee, t.priority !== "normal" ? t.priority : null, t.due_at ? `due ${new Date(t.due_at).toLocaleDateString()}` : null].filter(Boolean).join(" · ")}</span></li>
        ))}
      </ul>
    );
  } else {
    const cols = data.columns ?? [];
    const rowAction = config.row_action_agent_id ? String(config.row_action_label || "Run agent") : null;
    const pages = Math.max(1, Math.ceil(rows.length / pageSize));
    const shown = rows.slice(page * pageSize, page * pageSize + pageSize);
    body = (
      <>
        {Boolean(config.searchable) && <input className="input-field ab-search" type="search" placeholder="Search" value={search}
                                              onChange={(e) => { setSearch(e.target.value); setPage(0); }} aria-label={`Search ${title ?? "table"}`} />}
        {rows.length === 0 ? <p className="muted">No rows.</p> : (
          <div className="table-card"><table className="data-table">
            <thead><tr>{cols.map((c) => <th key={c} scope="col">{c.replace(/_/g, " ")}</th>)}
              {rowAction && <th scope="col"><span className="sr-only">Actions</span></th>}</tr></thead>
            <tbody>{shown.map((r, i) => <tr key={i}>{cols.map((c) => <td key={c}>{String(r[c] ?? "")}</td>)}
              {rowAction && <td className="actions"><button type="button" className="btn small" onClick={() => setActionRow({ key: `${page}-${i}-${Date.now()}`, row: r })}>{rowAction}</button></td>}</tr>)}</tbody>
          </table></div>
        )}
        {pages > 1 && (
          <div className="ab-pager">
            <button type="button" className="btn small" disabled={page === 0} onClick={() => setPage(page - 1)}>Previous</button>
            <span className="muted">Page {page + 1} of {pages}</span>
            <button type="button" className="btn small" disabled={page >= pages - 1} onClick={() => setPage(page + 1)}>Next</button>
          </div>
        )}
        {actionRow && rowAction && <RowActionPanel key={actionRow.key} appId={appId} blockId={block.id} version={version} row={actionRow.row}
                                                   actionLabel={rowAction} onClose={() => setActionRow(null)} />}
      </>
    );
  }
  return (
    <section className="ab-block-body" aria-label={title ?? undefined}>
      {title && <h3 className="ab-block-title">{title}</h3>}
      {body}
    </section>
  );
}


/** Approvals block: decide here; the same checks and audit as the Approvals page (existing endpoints). */
function ApprovalList({ items, onDone }: { items: NonNullable<BlockData["items"]>; onDone: () => void }) {
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState("");
  async function decide(item: NonNullable<BlockData["items"]>[number], approved: boolean) {
    const key = `${item.kind}-${item.id}`;
    setBusy(key); setError("");
    try {
      if (item.kind === "run" && item.graph_id && item.node_id) await decideApproval(item.graph_id, item.id, item.node_id, approved);
      else if (item.kind === "action") await (approved ? approveActionRequest(item.id) : rejectActionRequest(item.id, "Rejected in the command center"));
      onDone();
    } catch (e) { setError(e instanceof Error ? e.message : "Could not record the decision."); }
    finally { setBusy(null); }
  }
  if (items.length === 0) return <p className="muted">Nothing waiting for your decision.</p>;
  return (
    <>
      <ul className="ab-tasks">
        {items.map((item) => {
          const key = `${item.kind}-${item.id}`;
          return (
            <li key={key}><strong>{item.title}</strong>
              <span className="muted">{item.message}{item.created_at ? ` · ${new Date(item.created_at).toLocaleString()}` : ""}</span>
              <span className="row-actions">
                <button type="button" className="btn small primary" disabled={busy === key} onClick={() => void decide(item, true)}>Approve</button>
                <button type="button" className="btn small" disabled={busy === key} onClick={() => void decide(item, false)}>Reject</button>
              </span></li>
          );
        })}
      </ul>
      {error && <p className="form-error" role="alert">{error}</p>}
    </>
  );
}
