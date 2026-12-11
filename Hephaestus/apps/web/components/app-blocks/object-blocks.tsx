"use client";
/**
 * Object blocks (ontology slice 3b): an Object table, a Record page and an Object form, on business objects from the
 * published ontology. Values arrive masked per property. Actions run as the person: at once, or sent for approval.
 */
import { CircleAlert, Lock, RotateCw } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import {
  ApiError, getObjectBlockData, runBlockAction, type ActionResult, type AppBlock, type ObjectAction, type ObjectBlockData,
} from "@/lib/api";

type Props = { appId: number | string; block: AppBlock; version: "live" | "draft"; refreshKey?: number };
const label = (name: string) => name.replace(/_/g, " ");
const show = (v: unknown) => (v === null || v === undefined ? "" : String(v));

function useKeyFromAddress(): string | null {
  const [key, setKey] = useState<string | null>(null);
  useEffect(() => { setKey(new URLSearchParams(window.location.search).get("key")); }, []);
  return key;
}

function openRecord(page: string, key: unknown) {
  const parts = window.location.pathname.split("/");
  parts[parts.length - 1] = page;
  window.location.assign(`${parts.join("/")}?key=${encodeURIComponent(show(key))}`);
}

/** Results of a Search or Related block; Related rows also say which records they were reached through. */
function ResultTable({ data, cols, rows, canOpen }: { data: ObjectBlockData; cols: string[];
  rows: Record<string, unknown>[]; canOpen: boolean }) {
  const opens = Boolean(data.open_page && data.key && canOpen);
  const via = (i: number) => (data.paths?.[i] ?? []).slice(1, -1);
  const showVia = (data.paths ?? []).some((p) => p.length > 2);  // a one-step path has nothing in between
  return (
    <div className="table-card"><table className="data-table">
      <thead><tr>{cols.map((c) => <th key={c} scope="col">{label(c)}</th>)}{showVia && <th scope="col">Via</th>}</tr></thead>
      <tbody>{rows.map((r, i) => (
        <tr key={i}>
          {cols.map((c, j) => <td key={c}>{j === 0 && opens
            ? <button type="button" className="link-button" onClick={() => openRecord(String(data.open_page), r[String(data.key)])}>{show(r[c])}</button>
            : show(r[c])}</td>)}
          {showVia && <td>{via(i).map(([t, k], n) => <span key={`${n}-${t}-${k}`} className="chip small">{label(t)} {k}</span>)}</td>}
        </tr>))}</tbody>
    </table></div>
  );
}

export default function ObjectBlock({ appId, block, version, refreshKey = 0 }: Props) {
  const config = block.config as Record<string, unknown>;
  const keyFromAddress = useKeyFromAddress();
  const [previewKey, setPreviewKey] = useState("");
  const [previewDraft, setPreviewDraft] = useState("");  // typed key, applied on Enter or when the box loses focus
  const keyed = block.type === "object_detail" || block.type === "object_related";
  const recordKey = keyed ? (version === "draft" ? previewKey : keyFromAddress ?? "") : "";
  const [search, setSearch] = useState("");
  const [query, setQuery] = useState("");
  const [data, setData] = useState<ObjectBlockData | null>(null);
  const [error, setError] = useState<{ message: string; denied: boolean } | null>(null);
  const [running, setRunning] = useState<{ action: ObjectAction; key?: unknown } | null>(null);
  const [message, setMessage] = useState("");

  const load = useCallback(() => {
    if (!config.object_type) return;
    setData(null); setError(null);
    getObjectBlockData(appId, block.id, version, { search: query || undefined, key: recordKey || undefined })
      .then(setData)
      .catch((e) => setError({ message: e instanceof Error ? e.message : "Could not load this block.",
                               denied: e instanceof ApiError && e.status === 403 }));
  }, [appId, block.id, version, query, recordKey, config.object_type]);
  useEffect(load, [load, refreshKey]);

  const title = typeof config.title === "string" && config.title ? config.title : null;
  if (!config.object_type) return <div className="ab-state"><span>Choose the object type for this block in its settings.</span></div>;

  const graphBlock = block.type === "object_search" || block.type === "object_related";
  const applyPreview = () => setPreviewKey(previewDraft.trim());
  // kept outside the loading/data states, so typing never loses focus while results reload
  const controls = !graphBlock ? null : block.type === "object_search" ? (
    <form className="ab-search-row" role="search" onSubmit={(e) => { e.preventDefault(); setQuery(search.trim()); }}>
      <input className="input-field ab-search" type="search" value={search} maxLength={500}
             placeholder={String(config.placeholder || "Search by meaning or words")}
             onChange={(e) => setSearch(e.target.value)} aria-label={`Search ${title ?? "records"}`} />
      <button type="submit" className="btn small">Search</button>
    </form>
  ) : version === "draft" ? (
    <form className="row-actions" onSubmit={(e) => { e.preventDefault(); applyPreview(); }}>
      <input className="input-field" value={previewDraft} aria-label="Record key to preview" onBlur={applyPreview}
             placeholder="Which record? (key of the page's object, then Enter)" onChange={(e) => setPreviewDraft(e.target.value)} />
    </form>
  ) : null;

  let body: React.ReactNode;
  if (error) {
    body = error.denied
      ? <div className="ab-state"><Lock size={18} aria-hidden /><span>You don&apos;t have access to this.</span></div>
      : <div className="ab-state error" role="alert"><CircleAlert size={18} aria-hidden /><span>{error.message}</span>
          <button type="button" className="btn small" onClick={load}><RotateCw size={14} aria-hidden /> Try again</button></div>;
  } else if (!data) {
    body = <div className="ab-skeleton" aria-busy="true" aria-label="Loading" />;
  } else if (block.type === "object_search" || block.type === "object_related") {
    const rows = data.rows ?? [];
    const cols = data.properties ?? [];
    const searching = block.type === "object_search";
    body = (
      <>
        {data.state || data.message ? <p className="muted" role="status">{data.message}</p>
          : rows.length === 0 ? <p className="muted">{searching ? (query ? "Nothing found." : "Type what you are looking for.")
                                                     : `No linked ${label(data.type)}s.`}</p>
          : <ResultTable data={data} cols={cols} rows={rows} canOpen={version !== "draft"} />}
        {data.truncated && <p className="muted help-small">More exist: {searching ? "search more precisely" : "showing the first ones"}.</p>}
      </>
    );
  } else if (block.type === "object_table") {
    const cols = data.properties ?? [];
    const rows = data.rows ?? [];
    const open = (row: Record<string, unknown>) => {
      if (!data.open_page || version === "draft" || !data.key) return;
      const parts = window.location.pathname.split("/");
      parts[parts.length - 1] = data.open_page;
      window.location.assign(`${parts.join("/")}?key=${encodeURIComponent(show(row[data.key]))}`);
    };
    body = (
      <>
        {Boolean(config.searchable) && (
          <form className="ab-search-row" onSubmit={(e) => { e.preventDefault(); setQuery(search.trim()); }}>
            <input className="input-field ab-search" type="search" placeholder="Search" value={search}
                   onChange={(e) => setSearch(e.target.value)} aria-label={`Search ${title ?? label(data.type)}`} />
            <button type="submit" className="btn small">Search</button>
          </form>
        )}
        {rows.length === 0 ? <p className="muted">Nothing found.</p> : (
          <div className="table-card"><table className="data-table">
            <thead><tr>{cols.map((c) => <th key={c} scope="col">{label(c)}</th>)}
              {(data.actions ?? []).length > 0 && <th scope="col"><span className="sr-only">Actions</span></th>}</tr></thead>
            <tbody>{rows.map((r, i) => (
              <tr key={i} className={data.open_page && version !== "draft" ? "ob-link-row" : undefined}>
                {cols.map((c, j) => <td key={c}>{j === 0 && data.open_page && version !== "draft"
                  ? <button type="button" className="link-button" onClick={() => open(r)}>{show(r[c])}</button> : show(r[c])}</td>)}
                {(data.actions ?? []).length > 0 && <td className="actions">{(data.actions ?? []).map((a) => (
                  <button key={a.name} type="button" className="btn small" onClick={() => setRunning({ action: a, key: data.key ? r[data.key] : undefined })}>{a.label}</button>
                ))}</td>}
              </tr>))}</tbody>
          </table></div>
        )}
        {data.truncated && <p className="muted help-small">More exist: search to narrow them down.</p>}
      </>
    );
  } else if (block.type === "object_detail") {
    body = (
      <>
        {version === "draft" && (
          <div className="row-actions"><input className="input-field" value={previewKey} placeholder={`Which ${label(data.type)}? (key)`}
                                              aria-label="Record key to preview" onChange={(e) => setPreviewKey(e.target.value)} /></div>
        )}
        {!data.record ? <p className="muted">{recordKey ? `No ${label(data.type)} ${recordKey}.` : `Open a ${label(data.type)} from a table to see it here.`}</p> : (
          <>
            <dl className="ob-fields">{(data.properties ?? []).map((p) => (
              <div key={p}><dt>{label(p)}</dt><dd>{show(data.record?.[p]) || <span className="muted">-</span>}</dd></div>))}</dl>
            {(data.actions ?? []).length > 0 && <div className="row-actions">{(data.actions ?? []).map((a) => (
              <button key={a.name} type="button" className="btn" onClick={() => setRunning({ action: a, key: data.key ? data.record?.[data.key] : recordKey })}>{a.label}</button>
            ))}</div>}
            {Object.entries(data.links ?? {}).map(([name, link]) => (
              <section key={name} className="ob-linked">
                <h4>{label(link.type)}</h4>
                {link.error ? <p className="muted">{link.error}</p> : link.rows.length === 0 ? <p className="muted">None.</p> : (
                  <div className="table-card"><table className="data-table">
                    <thead><tr>{Object.keys(link.rows[0]).map((c) => <th key={c} scope="col">{label(c)}</th>)}</tr></thead>
                    <tbody>{link.rows.map((r, i) => <tr key={i}>{Object.keys(link.rows[0]).map((c) => <td key={c}>{show(r[c])}</td>)}</tr>)}</tbody>
                  </table></div>
                )}
              </section>
            ))}
          </>
        )}
      </>
    );
  } else {
    const action = (data.actions ?? [])[0];
    body = !action ? <p className="muted">Choose a create action for this form in its settings.</p>
      : <ActionForm appId={appId} blockId={block.id} action={action} submitLabel={String(config.submit_label || action.label)}
                    disabled={version === "draft"} onDone={(text) => setMessage(text)} />;
  }
  return (
    <section className="ab-block-body" aria-label={title ?? undefined}>
      {title && <h3 className="ab-block-title">{title}</h3>}
      {message && <p className="banner info" role="status">{message}</p>}
      {controls}
      {body}
      {running && (
        <div className="ob-dialog" role="dialog" aria-label={running.action.label}>
          <ActionForm appId={appId} blockId={block.id} action={running.action} recordKey={running.key}
                      submitLabel={running.action.label} disabled={version === "draft"}
                      onCancel={() => setRunning(null)}
                      onDone={(text, result) => { setRunning(null); setMessage(text); if (result.status === "applied") load(); }} />
        </div>
      )}
    </section>
  );
}

function ActionForm({ appId, blockId, action, recordKey, submitLabel, disabled, onDone, onCancel }: {
  appId: number | string; blockId: string; action: ObjectAction; recordKey?: unknown; submitLabel: string; disabled: boolean;
  onDone: (text: string, result: ActionResult) => void; onCancel?: () => void;
}) {
  const [values, setValues] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (action.confirm && !window.confirm(action.confirm)) return;
    setBusy(true); setError("");
    try {
      const inputs = Object.fromEntries(Object.entries(values).filter(([, v]) => v !== ""));
      const result = await runBlockAction(appId, blockId, { action: action.name, key: recordKey, inputs });
      onDone(result.status === "pending" ? `${action.label}: sent for approval.` : result.text, result);
      setValues({});
    } catch (err) { setError(err instanceof Error ? err.message : "The action failed."); }
    finally { setBusy(false); }
  }
  return (
    <form className="ab-form ob-action" onSubmit={(e) => void submit(e)}>
      {onCancel && <h4>{action.label}{recordKey !== undefined && recordKey !== null ? ` · ${show(recordKey)}` : ""}</h4>}
      {action.inputs.map((input) => (
        <div key={input.property} className="ab-field">
          <label htmlFor={`${blockId}-${action.name}-${input.property}`}>{label(input.property)}{input.required && <span aria-hidden> *</span>}</label>
          <input id={`${blockId}-${action.name}-${input.property}`} className="input-field" required={input.required}
                 type={input.type === "number" ? "number" : input.type === "date" ? "date" : input.type === "datetime" ? "datetime-local" : "text"}
                 value={values[input.property] ?? ""} onChange={(e) => setValues({ ...values, [input.property]: e.target.value })} />
        </div>
      ))}
      {action.approval && <p className="muted help-small">An approver checks this before it changes anything.</p>}
      {error && <p className="form-error" role="alert">{error}</p>}
      <div className="row-actions">
        {onCancel && <button type="button" className="btn" onClick={onCancel}>Cancel</button>}
        <button type="submit" className="btn primary" disabled={busy || disabled} title={disabled ? "Actions run in the published app" : undefined}>
          {busy ? "Working…" : submitLabel}</button>
      </div>
    </form>
  );
}
