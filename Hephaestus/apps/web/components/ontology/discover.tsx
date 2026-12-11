"use client";
/**
 * Ontology > Discover (steps 3a + 3c): read a connected database's real structure (code only, no AI) and review the
 * proposed object types before anything changes. "Add selected to draft" only edits the draft on this page - the
 * person still saves and publishes it with the page's own buttons, so nothing reaches agents unreviewed.
 * Every table and column shown comes from the database itself; nothing here can be typed in or invented.
 */
import { Database, ScanSearch } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import {
  listCredentials, proposeOntology,
  type CredentialSummary, type DataSource, type OntologyDefinition, type OntologyLink, type OntologyProposal, type OntologyType,
} from "@/lib/api";

const MASKS = ["hide", "initials", "last4", "year", "age", "redact"];
const NAME = /^[a-z][a-z0-9_]{0,62}$/;   // same rule as the Ontology

export default function Discover({ ws, sources, draft, onAdd }: {
  ws: number; sources: DataSource[]; draft: OntologyDefinition;
  onAdd: (types: Record<string, OntologyType>, links: OntologyLink[]) => void;
}) {
  const usable = sources.filter((s) => ["postgres", "mysql", "sqlite"].includes(s.kind));
  const [sourceId, setSourceId] = useState<number | "">(usable[0]?.id ?? "");
  const [result, setResult] = useState<OntologyProposal | null>(null);
  const [picked, setPicked] = useState<Record<string, boolean>>({});
  const [masks, setMasks] = useState<Record<string, Record<string, string>>>({});   // type -> property -> mask ("" = none)
  const [names, setNames] = useState<Record<string, string>>({});   // proposed name -> the name the person chose
  const [priorities, setPriorities] = useState<Record<string, string>>({});   // proposed name -> critical/high/normal/low
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [useAi, setUseAi] = useState(false);
  const [keys, setKeys] = useState<CredentialSummary[]>([]);
  const [keyId, setKeyId] = useState<number | "">("");
  const [model, setModel] = useState("openai/gpt-oss-120b");
  useEffect(() => {
    if (!useAi || keys.length) return;
    listCredentials(ws).then((list) => {
      const aiKeys = list.filter((k) => k.type === "api_key");
      setKeys(aiKeys); setKeyId((current) => current || aiKeys[0]?.id || "");
    }).catch(() => setKeys([]));
  }, [useAi, ws, keys.length]);

  async function discover() {
    if (sourceId === "") return;
    setBusy(true); setError(""); setResult(null);
    try {
      const found = await proposeOntology(ws, Number(sourceId),
        useAi && keyId !== "" ? { credential_id: Number(keyId), model: model.trim() } : undefined);
      setResult(found);
      setNames({});
      setPicked(Object.fromEntries(Object.keys(found.proposal.types).map((n) => [n, true])));
      setMasks(Object.fromEntries(Object.entries(found.proposal.types).map(([n, t]) => [n,
        Object.fromEntries(Object.entries(t.properties).filter(([, p]) => p.mask).map(([p, v]) => [p, v.mask!]))])));
    } catch (e) { setError(e instanceof Error ? e.message : "Could not read the database."); }
    finally { setBusy(false); }
  }

  const tableOf = useMemo(() => Object.fromEntries((result?.report.tables ?? []).map((t) => [t.name, t])), [result]);
  const chosen = Object.keys(picked).filter((n) => picked[n]);
  const finalName = (n: string) => (names[n] ?? n).trim();
  const nameProblem = (n: string): string => {   // a custom name for a niche business, checked before adding
    const name = finalName(n);
    if (!NAME.test(name)) return "lowercase letters, digits and _ (start with a letter)";
    if (name !== n && draft.types[name]) return "already in your Ontology";
    if (chosen.some((o) => o !== n && finalName(o) === name)) return "used twice";
    return "";
  };
  const blocked = chosen.some((n) => nameProblem(n));

  function add() {
    if (!result) return;
    const types: Record<string, OntologyType> = {};
    for (const name of chosen) {
      const type = result.proposal.types[name];
      const properties = Object.fromEntries(Object.entries(type.properties).map(([prop, p]) => {
        const mask = masks[name]?.[prop] ?? "";
        const { mask: _old, sensitive: _s, ...rest } = p;
        return [prop, mask ? { ...rest, sensitive: true, mask } : rest];
      }));
      const priority = priorities[name];
      types[finalName(name)] = { ...type, properties, ...(priority && priority !== "normal" ? { priority: priority as OntologyType["priority"] } : {}) };
    }
    const renamed = (n: string) => (picked[n] ? finalName(n) : n);
    // a link is added only when both ends will exist in the draft
    const links = result.proposal.links
      .map((l) => ({ ...l, from: renamed(l.from), to: renamed(l.to), name: `${renamed(l.from)}_${l.via}`.slice(0, 63) }))
      .filter((l) => types[l.from] && (types[l.to] || draft.types[l.to]) && !draft.links.some((d) => d.name === l.name));
    onAdd(types, links);
    setResult(null);
  }

  return (
    <section className="panel-box" aria-label="Discover from a database">
      <h2><ScanSearch size={18} aria-hidden /> Discover from a database</h2>
      <p className="muted">Reads the tables, keys and links of a connected database (read-only, no AI) and proposes
        object types. Review them here, add what you approve to the draft, then <strong>Save draft</strong> and
        <strong> Publish</strong>. Nothing changes for agents until you publish.</p>
      {usable.length === 0
        ? <p className="muted">Connect a PostgreSQL, MySQL or SQLite database on the Company data page first.</p>
        : <div className="row-actions">
            <label className="field"><span>Database</span>
              <select className="input-field" value={sourceId} onChange={(e) => setSourceId(e.target.value ? Number(e.target.value) : "")}>
                {usable.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
              </select></label>
            <label className="help-small" style={{ alignSelf: "end" }}>
              <input type="checkbox" checked={useAi} onChange={(e) => setUseAi(e.target.checked)} /> Improve names with AI</label>
            {useAi && <>
              <label className="field"><span>AI key</span>
                <select className="input-field" value={keyId} onChange={(e) => setKeyId(e.target.value ? Number(e.target.value) : "")}>
                  {keys.length === 0 && <option value="">No saved AI key</option>}
                  {keys.map((k) => <option key={k.id} value={k.id}>{k.name}</option>)}
                </select></label>
              <label className="field"><span>Model</span>
                <input className="input-field" value={model} onChange={(e) => setModel(e.target.value)} /></label>
            </>}
            <button type="button" className="btn primary" disabled={busy || sourceId === "" || (useAi && (keyId === "" || !model.trim()))}
                    onClick={() => void discover()}>
              <Database size={16} aria-hidden /> {busy ? "Reading the database…" : "Discover"}</button>
          </div>}
      {error && <p className="form-error" role="alert">{error}</p>}
      {result && (
        <>
          {result.ai && (
            <div className="banner info" role="status">
              <strong>AI suggestions ({result.ai.model}):</strong> {result.ai.applied.length} applied, {result.ai.ignored.length} refused by the
              checks ({result.ai.tokens.input + result.ai.tokens.output} tokens). The AI saw table and column names only, never your data.
              {result.ai.limits.length > 0 && <ul className="dd-warnings">{result.ai.limits.map((l) => <li key={l}>⚠ {l}</li>)}</ul>}
              {result.ai.ignored.length > 0 && <details><summary>Why some were refused</summary>
                <ul className="dd-warnings">{result.ai.ignored.slice(0, 30).map((i) => <li key={i}>{i}</li>)}</ul></details>}
            </div>)}
          {result.report.warnings.length > 0 && <ul className="dd-warnings">{result.report.warnings.slice(0, 6).map((w) => <li key={w}>⚠ {w}</li>)}</ul>}
          {result.skipped.length > 0 && <p className="muted help-small">Not proposed: {result.skipped.map((s) => `${s.table} (${s.reason})`).join(", ")}.</p>}
          {Object.keys(result.proposal.types).length === 0
            ? <p className="muted">Nothing new to add: every table is already in your Ontology.</p>
            : <table className="data-table" aria-label="Proposed object types">
                <thead><tr><th>Add</th><th>Object type</th><th>Table</th><th>Rows</th><th>Key</th><th>Links to</th><th>Private columns (mask)</th></tr></thead>
                <tbody>{Object.entries(result.proposal.types).sort(([a], [b]) => a.localeCompare(b)).map(([name, type]) => {
                  const table = tableOf[type.mappings[0]?.table];
                  const links = result.proposal.links.filter((l) => l.from === name);
                  const privateProps = Object.keys(type.properties).filter((p) => type.properties[p].mask || masks[name]?.[p]);
                  return (
                    <tr key={name}>
                      <td><input type="checkbox" checked={!!picked[name]} aria-label={`Add ${name}`}
                                 onChange={(e) => setPicked({ ...picked, [name]: e.target.checked })} /></td>
                      <td><strong>{type.label}</strong>
                        <input className="input-field" value={names[name] ?? name} aria-label={`Name for ${name}`}
                               onChange={(e) => setNames({ ...names, [name]: e.target.value })} />
                        {picked[name] && nameProblem(name) && <div className="form-error help-small">{nameProblem(name)}</div>}
                        <select className="input-field" value={priorities[name] ?? "normal"} aria-label={`Priority for ${name}`}
                                onChange={(e) => setPriorities({ ...priorities, [name]: e.target.value })}>
                          {["critical", "high", "normal", "low"].map((x) => <option key={x} value={x}>priority: {x}</option>)}</select>
                        {type.description && <div className="muted help-small">{type.description}</div>}</td>
                      <td>{table?.name}{table?.kind === "view" && <span className="muted"> (view)</span>}</td>
                      <td>{table?.rows ?? "?"}{table?.rows_capped ? "+" : ""}</td>
                      <td>{type.key ?? <span className="muted">none found</span>}
                        {table?.key_evidence && <div className="muted help-small">{table.key_evidence}</div>}</td>
                      <td>{links.length ? links.map((l) => <div key={l.name}>{l.via} → {l.to} <span className="muted help-small">{l.label?.match(/\((.*)\)/)?.[1]}</span></div>)
                        : <span className="muted">—</span>}</td>
                      <td>{privateProps.length ? privateProps.map((p) => (
                        <label key={p} className="help-small" style={{ display: "block" }}>{p}{" "}
                          <select className="input-field" value={masks[name]?.[p] ?? ""} aria-label={`Mask for ${name}.${p}`}
                                  onChange={(e) => setMasks({ ...masks, [name]: { ...masks[name], [p]: e.target.value } })}>
                            <option value="">not masked</option>
                            {MASKS.map((m) => <option key={m} value={m}>{m}</option>)}
                          </select></label>)) : <span className="muted">—</span>}</td>
                    </tr>
                  );
                })}</tbody>
              </table>}
          <div className="row-actions">
            <button type="button" className="btn primary" disabled={chosen.length === 0 || blocked} onClick={add}>
              Add {chosen.length} selected to draft</button>
            <button type="button" className="btn" onClick={() => setResult(null)}>Discard</button>
          </div>
        </>
      )}
    </section>
  );
}
