"use client";
/**
 * A saved query for an app: pick a database, then either pick a table and columns (the default) or write one read-only
 * SELECT. "Test" runs it now with your own permissions and shows the first rows. The server checks everything again.
 */
import { Play, Trash2 } from "lucide-react";
import { useEffect, useState } from "react";
import { getDataSourceSchema, tryDataSourceQuery, type AppQuery, type DataSource, type DataTable, type QueryResult } from "@/lib/api";

type Props = { query: AppQuery; sources: DataSource[]; onChange: (q: AppQuery) => void; onDelete: () => void };

export function tableSql(q: AppQuery) {
  return `SELECT ${q.columns?.length ? q.columns.join(", ") : "*"} FROM ${q.table ?? ""}`;
}

export default function QueryEditor({ query, sources, onChange, onDelete }: Props) {
  const [tables, setTables] = useState<DataTable[]>([]);
  const [result, setResult] = useState<QueryResult | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    setTables([]);
    if (query.data_source_id) getDataSourceSchema(query.data_source_id).then((s) => setTables(s.tables)).catch(() => setTables([]));
  }, [query.data_source_id]);

  const set = (patch: Partial<AppQuery>) => { setResult(null); setError(""); onChange({ ...query, ...patch }); };
  const table = tables.find((t) => t.name === query.table);

  async function test() {
    setBusy(true); setError(""); setResult(null);
    try {
      const sql = query.mode === "sql" ? query.sql ?? "" : `${tableSql(query)} LIMIT 20`;
      setResult(await tryDataSourceQuery(query.data_source_id, sql));
    } catch (e) { setError(e instanceof Error ? e.message : "The query did not run."); }
    finally { setBusy(false); }
  }

  return (
    <div className="ab-form">
      <div className="ab-field"><label htmlFor={`q-${query.id}-name`}>Name</label>
        <input id={`q-${query.id}-name`} className="input-field" maxLength={80} value={query.name} onChange={(e) => set({ name: e.target.value })} /></div>
      <div className="ab-field"><label htmlFor={`q-${query.id}-db`}>Database</label>
        <select id={`q-${query.id}-db`} className="input-field" value={query.data_source_id || ""}
                onChange={(e) => set({ data_source_id: Number(e.target.value), table: undefined, columns: [] })}>
          <option value="">{sources.length ? "Choose a database" : "Connect a database in Company data first"}</option>
          {sources.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
        </select></div>
      <div className="chip-row" role="radiogroup" aria-label="How to choose the data">
        <button type="button" role="radio" aria-checked={query.mode === "table"} className={`chip${query.mode === "table" ? " active" : ""}`}
                onClick={() => set({ mode: "table" })}>Pick a table</button>
        <button type="button" role="radio" aria-checked={query.mode === "sql"} className={`chip${query.mode === "sql" ? " active" : ""}`}
                onClick={() => set({ mode: "sql", sql: query.sql || (query.table ? tableSql(query) : "SELECT ") })}>Write SQL</button>
      </div>
      {query.mode === "table" ? (
        <>
          <div className="ab-field"><label htmlFor={`q-${query.id}-table`}>Table</label>
            <select id={`q-${query.id}-table`} className="input-field" value={query.table ?? ""} onChange={(e) => set({ table: e.target.value, columns: [] })}>
              <option value="">Choose a table</option>
              {tables.map((t) => <option key={t.name} value={t.name}>{t.name}</option>)}
            </select></div>
          {table && (
            <fieldset className="ab-columns"><legend>Columns <span className="muted">(none ticked shows all)</span></legend>
              {table.columns.map((c) => (
                <label key={c.name} className="ab-check">
                  <input type="checkbox" checked={query.columns?.includes(c.name) ?? false}
                         onChange={(e) => set({ columns: e.target.checked ? [...(query.columns ?? []), c.name] : (query.columns ?? []).filter((x) => x !== c.name) })} />
                  {c.name}
                </label>
              ))}
            </fieldset>
          )}
        </>
      ) : (
        <div className="ab-field"><label htmlFor={`q-${query.id}-sql`}>SQL (one read-only SELECT)</label>
          <textarea id={`q-${query.id}-sql`} className="input-field mono" rows={6} maxLength={8000} value={query.sql ?? ""}
                    onChange={(e) => set({ sql: e.target.value })} />
          <span className="ab-help">Use :today and :me_email for today&apos;s date and the viewer&apos;s email.</span></div>
      )}
      <div className="ab-field"><label htmlFor={`q-${query.id}-limit`}>Most rows</label>
        <input id={`q-${query.id}-limit`} className="input-field" type="number" min={1} max={500} value={query.limit ?? 100}
               onChange={(e) => set({ limit: Number(e.target.value) || 100 })} /></div>
      <div className="row-actions">
        <button type="button" className="btn" disabled={busy || !query.data_source_id || (query.mode === "table" ? !query.table : !query.sql)}
                onClick={() => void test()}><Play size={14} aria-hidden /> {busy ? "Testing…" : "Test"}</button>
        <button type="button" className="btn danger" onClick={onDelete}><Trash2 size={14} aria-hidden /> Delete query</button>
      </div>
      {error && <p className="form-error" role="alert">{error}</p>}
      {result && (
        <div className="table-card ab-test-result">
          <table className="data-table"><thead><tr>{result.columns.map((c) => <th key={c}>{c}</th>)}</tr></thead>
            <tbody>{result.rows.slice(0, 20).map((r, i) => <tr key={i}>{result.columns.map((c) => <td key={c}>{String(r[c] ?? "")}</td>)}</tr>)}</tbody>
          </table>
          <p className="muted">{result.row_count} row{result.row_count === 1 ? "" : "s"}</p>
        </div>
      )}
    </div>
  );
}
