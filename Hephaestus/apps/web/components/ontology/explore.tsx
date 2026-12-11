"use client";
/**
 * Build > Ontology > Explore (HelixDB slice): find records by meaning or key, then open one to see what it is
 * connected to. Values are masked exactly as an agent sees them; nothing here can change data.
 * Wide screens draw the records as a graph (React Flow); narrow screens list the neighbours grouped by link.
 */
import { Background, Controls, ReactFlow, type Edge, type Node } from "@xyflow/react";
import { RefreshCw, Search } from "lucide-react";
import { useCallback, useEffect, useMemo, useState } from "react";
import StatusChip from "@/components/status-chip";
import {
  exploreRecord, exploreSearch, graphStatus, graphSyncNow,
  type ExploreRecord, type GraphCopyStatus, type OntologyDefinition, type SearchResult,
} from "@/lib/api";

const MAX_NODES = 200;
type Picked = { type: string; key: string };
const id = (type: string, key: string) => `${type}:${key}`;

function ago(iso: string | null): string {
  if (!iso) return "never";
  const minutes = Math.round((Date.now() - new Date(iso).getTime()) / 60000);
  if (minutes < 1) return "just now";
  if (minutes < 60) return `${minutes} minute${minutes === 1 ? "" : "s"} ago`;
  const hours = Math.round(minutes / 60);
  return hours < 24 ? `${hours} hour${hours === 1 ? "" : "s"} ago` : new Date(iso).toLocaleString();
}

function useNarrow(): boolean {
  const [narrow, setNarrow] = useState(false);
  useEffect(() => {
    const query = window.matchMedia("(max-width: 599px)");
    const update = () => setNarrow(query.matches);
    update();
    query.addEventListener("change", update);
    return () => query.removeEventListener("change", update);
  }, []);
  return narrow;
}

export default function Explore({ ws, published, canSync }: { ws: number; published: OntologyDefinition | null; canSync: boolean }) {
  const types = useMemo(() => Object.keys(published?.types ?? {}).filter((t) => (published?.types[t].mappings.length ?? 0) > 0).sort(), [published]);
  const [status, setStatus] = useState<GraphCopyStatus | null>(null);
  const [type, setType] = useState(types[0] ?? "");
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<SearchResult | null>(null);
  const [opened, setOpened] = useState<Record<string, ExploreRecord>>({});  // node id -> what it is connected to
  const [focus, setFocus] = useState<Picked | null>(null);
  const [lockedTypes, setLockedTypes] = useState<string[]>([]);  // key is masked: can't be opened
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const narrow = useNarrow();

  const loadStatus = useCallback(() => { graphStatus(ws).then(setStatus).catch(() => setStatus(null)); }, [ws]);
  useEffect(() => { loadStatus(); }, [loadStatus]);
  useEffect(() => { if (!type && types[0]) setType(types[0]); }, [type, types]);

  const label = (t: string) => published?.types[t]?.label || t.replace(/_/g, " ");
  const keyOf = (t: string, row: Record<string, unknown>) => String(row[published?.types[t]?.key ?? "id"] ?? "");
  const firstShown = (t: string, row: Record<string, unknown>) => {
    const key = published?.types[t]?.key ?? "id";
    const props = published?.types[t]?.properties ?? {};
    const shown = Object.entries(row).filter(([name, value]) => name !== key && !name.startsWith("_") && value !== null && value !== "");
    const text = shown.find(([name]) => props[name]?.type === "text") ?? shown[0];  // a name or a reason reads better than an id
    return text ? String(text[1]) : "";
  };

  const run = async (event?: React.FormEvent) => {
    event?.preventDefault();
    if (!type || !query.trim()) return;
    setBusy(true); setError("");
    try {
      const found = await exploreSearch(ws, type, query.trim());
      setLockedTypes(found.keys_masked ?? []);
      setResults(found);
    } catch (e) { setError(e instanceof Error ? e.message : "Could not search."); setResults(null); }
    finally { setBusy(false); }
  };

  const open = async (t: string, key: string, reset: boolean) => {
    setBusy(true); setError("");
    try {
      const found = await exploreRecord(ws, t, key);
      setLockedTypes(found.keys_masked ?? []);
      if (!found.record) { setError(`There is no ${label(t)} ${key} (or it is outside what you can see).`); return; }
      setOpened((now) => {
        const next = reset ? {} : { ...now };
        next[id(t, key)] = found;
        return next;
      });
      setFocus({ type: t, key });
    } catch (e) { setError(e instanceof Error ? e.message : "Could not open the record."); }
    finally { setBusy(false); }
  };

  const syncNow = async () => {
    setBusy(true);
    try { await graphSyncNow(ws); setStatus((s) => (s ? { ...s, status: "running" } : s)); setTimeout(loadStatus, 3000); }
    catch (e) { setError(e instanceof Error ? e.message : "Could not start the update."); }
    finally { setBusy(false); }
  };

  // the graph: every opened record, its neighbours, and the links between them
  const { nodes, edges, tooMany } = useMemo(() => {
    const placed = new Map<string, Node>();
    const lines: Edge[] = [];
    const rows = new Map<string, Record<string, unknown>>();
    let column = 0;
    const put = (t: string, key: string, row: Record<string, unknown>, x: number, y: number) => {
      const nid = id(t, key);
      rows.set(nid, row);
      if (!placed.has(nid) && placed.size < MAX_NODES) {
        placed.set(nid, { id: nid, position: { x, y }, data: { label: `${label(t)} ${keyOf(t, row)}${firstShown(t, row) ? ` · ${firstShown(t, row)}` : ""}` },
                          className: `gx-node${opened[nid] ? " gx-opened" : ""}${focus && id(focus.type, focus.key) === nid ? " gx-focus" : ""}` });
      }
    };
    let overflow = false;
    for (const [nid, found] of Object.entries(opened)) {
      const [t, ...rest] = nid.split(":");
      const key = rest.join(":");
      if (found.record) put(t, key, found.record, column * 520, 0);
      let row = 0;
      for (const [link, info] of Object.entries(found.links)) {
        for (const [index, r] of info.rows.entries()) {
          // a masked key isn't an identity: such records each get their own node and can't be expanded
          const other = lockedTypes.includes(info.type) ? `#${nid}/${link}/${index}` : keyOf(info.type, r);
          if (placed.size >= MAX_NODES) { overflow = true; break; }
          put(info.type, other, r, column * 520 + (info.direction === "out" ? 260 : -260), 90 + row * 70);
          row += 1;
          const [from, to] = info.direction === "out" ? [nid, id(info.type, other)] : [id(info.type, other), nid];
          lines.push({ id: `${link}:${from}>${to}`, source: from, target: to, label: link.replace(/_/g, " "), className: "gx-edge" });
        }
      }
      column += 1;
    }
    return { nodes: [...placed.values()], edges: lines.filter((e) => placed.has(e.source) && placed.has(e.target)), tooMany: overflow };
    // label/keyOf/firstShown depend only on `published`
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [opened, focus, published, lockedTypes]);

  const focused = focus ? opened[id(focus.type, focus.key)] : null;

  if (!status) return <p className="muted">Loading graph search…</p>;
  if (!status.enabled) return <p className="banner info" role="status">Graph search is off. Ask your administrator to turn on HelixDB.</p>;
  const total = Object.values(status.counts).reduce((a, b) => a + b, 0);

  return (
    <div className="gx">
      <div className="gx-status">
        <span className="muted">Last updated {ago(status.finished_at)} · {total.toLocaleString()} records</span>
        {status.status === "running" && <StatusChip tone="info">Updating</StatusChip>}
        {status.status === "unavailable" && <StatusChip tone="warn">Graph database unreachable</StatusChip>}
        {status.status === "failed" && <StatusChip tone="bad">Update failed</StatusChip>}
        {canSync && <button type="button" className="btn small" disabled={busy} onClick={() => void syncNow()}><RefreshCw size={14} aria-hidden /> Sync now</button>}
      </div>
      {status.capped.map((t) => <p key={t} className="muted help-small">{label(t)}: showing the first {(status.counts[t] ?? 0).toLocaleString()} records.</p>)}
      {Object.entries(status.failed).map(([t, message]) => <p key={t} className="muted help-small">⚠ {label(t)} could not be updated: {message}</p>)}

      <form className="gx-search" onSubmit={(e) => void run(e)}>
        <select className="input-field" value={type} aria-label="Object type" onChange={(e) => { setType(e.target.value); setResults(null); }}>
          {types.map((t) => <option key={t} value={t}>{label(t)}</option>)}
        </select>
        <label className="on-search gx-query"><Search size={16} aria-hidden />
          <input className="input-field" value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Describe what you're looking for, e.g. chest pain" aria-label="Search by meaning" /></label>
        <button type="submit" className="btn primary" disabled={busy || !query.trim()}>Search</button>
      </form>
      {error && <p className="form-error" role="alert">{error}</p>}

      {results && (
        <ul className="gx-results" aria-label="Search results">
          {results.rows.length === 0 && <li className="muted">Nothing found. Try other words.</li>}
          {results.rows.map((row) => {
            const key = keyOf(results.type, row);
            return (
              <li key={key}><button type="button" className="on-item" disabled={lockedTypes.includes(results.type)}
                                    title={lockedTypes.includes(results.type) ? "This type's key is masked, so its records can't be opened" : undefined}
                                    onClick={() => void open(results.type, key, true)}>
                <strong>{label(results.type)} {key}</strong>
                <span className="muted help-small">{firstShown(results.type, row)}</span>
              </button></li>
            );
          })}
        </ul>
      )}

      {Object.keys(opened).length > 0 && (
        <div className="gx-body">
          {narrow ? (
            <div className="gx-list" aria-label="Connected records">
              {focused && Object.entries(focused.links).map(([link, info]) => (
                <section key={link}>
                  <h3>{link.replace(/_/g, " ")} <span className="muted help-small">{info.rows.length} {label(info.type)}</span></h3>
                  <ul>{info.rows.map((r, index) => {
                    const key = keyOf(info.type, r);
                    const locked = lockedTypes.includes(info.type);
                    return <li key={locked ? index : key}><button type="button" className="on-item" disabled={locked} onClick={() => void open(info.type, key, false)}>
                      <strong>{label(info.type)} {key}</strong><span className="muted help-small">{firstShown(info.type, r)}</span></button></li>;
                  })}</ul>
                </section>
              ))}
            </div>
          ) : (
            <div className="gx-canvas" aria-label="Graph of connected records">
              <ReactFlow nodes={nodes} edges={edges} fitView nodesConnectable={false} edgesFocusable={false} proOptions={{ hideAttribution: true }}
                         onNodeClick={(_, node) => { const [t, ...rest] = node.id.split(":"); if (!lockedTypes.includes(t)) void open(t, rest.join(":"), false); }}>
                <Background /><Controls showInteractive={false} />
              </ReactFlow>
              {tooMany && <p className="muted help-small">Too many to show — open a record to focus on it.</p>}
            </div>
          )}
          {focused?.record && focus && (
            <aside className="gx-panel" aria-label="Record">
              <h3>{label(focus.type)} {focus.key}</h3>
              <dl>{Object.entries(focused.record).filter(([name]) => !name.startsWith("_")).map(([name, value]) => (
                <div key={name}><dt>{published?.types[focus.type]?.properties[name]?.label || name.replace(/_/g, " ")}</dt>
                  <dd>{value === null || value === "" ? "—" : String(value)}</dd></div>
              ))}</dl>
              <p className="muted help-small">Masked values stay masked here, as agents see them.</p>
            </aside>
          )}
        </div>
      )}
    </div>
  );
}
