"use client";
/**
 * Company data page - /data
 * Owners connect the company's own database (READ-ONLY), or create a store Hephaestus provides (a PostgreSQL
 * schema or a DuckDB file) and load CSV, Excel or Parquet files into it. Agents and apps read both the same way.
 * Editors can browse tables and try a query; nothing here changes the company's own data.
 *
 * Sections: what this is (help) -> databases and stores -> selected one: tables, import (stores), "Try a query"
 * -> add data (owners): connect a database, or create a store.
 */
import { useCallback, useEffect, useState } from "react";
import {
  createDataSource, createDataStore, newSshKey, type SshSettings, deleteDataSource, getDataSourceSchema, importIntoStore, listDataSources,
  storeCapabilities, testDataSource, tryDataSourceQuery, updateDataSource,
  type DataSource, type DataTable, type ImportMode, type ImportResult, type QueryResult, type StoreKind,
} from "@/lib/api";
import StatusChip from "@/components/status-chip";
import { usePermissions } from "@/lib/permissions";
import { useSession } from "@/lib/session";
import { ResultView } from "../run-view";
import DictionaryEditor from "./dictionary-editor";
import { ListSkeleton, SignInPrompt } from "@/components/feedback";

const READ_ONLY_USER_SQL = `-- PostgreSQL: a login that can only READ (run once as an admin)
CREATE USER agentforge_reader WITH PASSWORD 'choose-a-strong-password';
GRANT CONNECT ON DATABASE your_database TO agentforge_reader;
GRANT USAGE ON SCHEMA public TO agentforge_reader;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO agentforge_reader;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT ON TABLES TO agentforge_reader;`;

export default function CompanyDataPage() {
  const { status, workspace } = useSession();
  const { can } = usePermissions();
  const ws = workspace?.id ?? null;
  const isOwner = can("build.data.manage");
  const canQuery = can("build.data.write");
  const [sources, setSources] = useState<DataSource[] | null>(null);
  const [selected, setSelected] = useState<number | null>(null);
  const [error, setError] = useState("");

  const load = useCallback(() => {
    if (ws === null) return;
    listDataSources(ws).then((list) => {
      setSources(list);
      setSelected((current) => current ?? list[0]?.id ?? null);
    }).catch((e) => setError(e instanceof Error ? e.message : "Could not load."));
  }, [ws]);
  useEffect(() => { if (status === "signed-in") load(); }, [status, load]);

  if (status === "signed-out") return <SignInPrompt what="Company databases are connected per workspace, so sign in to see them." />;
  const current = sources?.find((s) => s.id === selected) ?? null;

  return (
    <main className="container">
      <h1>Company data</h1>
      <div className="help-box">
        <p><strong>Connect your company&apos;s database once</strong>, or <strong>create a store</strong> here and load
          spreadsheets into it. Your workflows, agents and apps can then look things up with
          the <strong>Company database</strong> block. Hephaestus only <strong>reads</strong> your own database: it can never
          change or delete your data there.</p>
      </div>
      {error && <p className="form-error" role="alert">{error}</p>}

      <h2 className="cd-h2">Databases and stores</h2>
      {sources === null && <ListSkeleton />}
      {sources?.length === 0 && <p className="muted">Nothing here yet{isOwner ? " - add data below." : ". Ask a workspace owner to connect a database or create a store."}</p>}
      <div className="cd-list">
        {sources?.map((s) => (
          <button key={s.id} type="button" className={`cd-source${s.id === selected ? " active" : ""}`} onClick={() => setSelected(s.id)}>
            <strong>{s.name}</strong>
            {s.mode === "provisioned" && <StatusChip tone="info">Hephaestus store</StatusChip>}
            {s.rotation_due && <StatusChip tone="warn">Change the password</StatusChip>}
            <span className="muted help-small">{s.address} · {s.table_count} tables</span>
            {s.last_error && <span className="form-error help-small">⚠ {s.last_error}</span>}
          </button>
        ))}
      </div>

      {current && <SourceDetails key={current.id} source={current} isOwner={isOwner} canQuery={canQuery}
                                 onChanged={load} onDeleted={() => { setSelected(null); load(); }} />}
      {isOwner && ws !== null && <AddData workspaceId={ws} onDone={(id) => { setSelected(id); load(); }} />}
    </main>
  );
}

type AddChoice = "connect" | StoreKind;
const ADD_CHOICES: { value: AddChoice; title: string; text: string }[] = [
  { value: "connect", title: "Connect your database", text: "PostgreSQL or MySQL you already run. Read-only." },
  { value: "postgres", title: "Create a PostgreSQL store", text: "For app data and records. Hephaestus hosts and backs it up." },
  { value: "duckdb", title: "Create a DuckDB store", text: "For spreadsheets, exports and reports you want to analyse." },
];

/** Owners: connect a database the company runs, or create a store Hephaestus provides. */
function AddData({ workspaceId, onDone }: { workspaceId: number; onDone: (id: number) => void }) {
  const [choice, setChoice] = useState<AddChoice>("connect");
  const [caps, setCaps] = useState<Record<StoreKind, boolean> | null>(null);
  useEffect(() => { storeCapabilities().then(setCaps).catch(() => setCaps({ postgres: false, duckdb: true })); }, []);
  return (
    <section className="stack cd-add">
      <h2>Add data</h2>
      <div className="cd-choices" role="radiogroup" aria-label="What to add">
        {ADD_CHOICES.map((c) => {
          const off = c.value === "postgres" && caps !== null && !caps.postgres;
          return (
            <label key={c.value} className={`cd-choice${choice === c.value ? " active" : ""}${off ? " off" : ""}`}>
              <input type="radio" name="add-data" value={c.value} checked={choice === c.value} disabled={off}
                     onChange={() => setChoice(c.value)} />
              <strong>{c.title}</strong>
              <span className="muted help-small">{off ? "Not set up on this server: the Hephaestus admin sets DATA_STORES_ADMIN_URL." : c.text}</span>
            </label>
          );
        })}
      </div>
      {choice === "connect"
        ? <ConnectForm workspaceId={workspaceId} onDone={onDone} />
        : <StoreForm key={choice} workspaceId={workspaceId} kind={choice} onDone={onDone} />}
    </section>
  );
}

function StoreForm({ workspaceId, kind, onDone }: { workspaceId: number; kind: StoreKind; onDone: (id: number) => void }) {
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function save(event: React.FormEvent) {
    event.preventDefault();
    setBusy(true); setError("");
    try { const created = await createDataStore(workspaceId, { kind, name, description }); onDone(created.id); }
    catch (e) { setError(e instanceof Error ? e.message : "Could not create the store."); }
    finally { setBusy(false); }
  }
  return (
    <form className="panel-box stack cd-form" onSubmit={(e) => void save(e)}>
      <label className="field"><span>Name</span>
        <input className="input-field" value={name} onChange={(e) => setName(e.target.value)} required maxLength={200}
               placeholder={kind === "postgres" ? "Front desk data" : "Monthly reports"} /></label>
      <label className="field"><span>What will it hold? (the AI reads this)</span>
        <textarea className="input-field" rows={2} value={description} onChange={(e) => setDescription(e.target.value)}
                  placeholder={kind === "postgres" ? "Intake records and follow-ups for the front desk." : "Claims exports by month, one table per export."} /></label>
      {error && <p className="form-error" role="alert">{error}</p>}
      <button className="btn primary" type="submit" disabled={busy || !name.trim()}>
        {busy ? "Creating…" : kind === "postgres" ? "Create PostgreSQL store" : "Create DuckDB store"}</button>
    </form>
  );
}

/** Owners: name + address + "what is in it" (the AI reads this) -> tested and saved. */
function ConnectForm({ workspaceId, onDone }: { workspaceId: number; onDone: (id: number) => void }) {
  const [name, setName] = useState("");
  const [url, setUrl] = useState("");
  const [description, setDescription] = useState("");
  const [maxRows, setMaxRows] = useState(200);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [showHelp, setShowHelp] = useState(false);
  const [useSsh, setUseSsh] = useState(false);
  const [ssh, setSsh] = useState<SshSettings>({ host: "", port: 22, user: "hephaestus", host_key_fingerprint: "" });
  const [publicKey, setPublicKey] = useState("");

  async function makeKey() {
    setError("");
    try { const key = await newSshKey(workspaceId); setPublicKey(key.public_key); setSsh((s) => ({ ...s, key_token: key.key_token })); }
    catch (e) { setError(e instanceof Error ? e.message : "Could not make a key."); }
  }

  async function save(event: React.FormEvent) {
    event.preventDefault();
    setBusy(true); setError("");
    try {
      const created = await createDataSource(workspaceId, { name, url, description, max_rows: maxRows,
        ...(useSsh ? { ssh } : {}) });
      setName(""); setUrl(""); setDescription(""); setUseSsh(false); setPublicKey("");
      onDone(created.id);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not connect.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <form className="panel-box stack cd-form" onSubmit={(e) => void save(e)}>
      <label className="field"><span>Name</span>
        <input className="input-field" value={name} onChange={(e) => setName(e.target.value)} required maxLength={200}
               autoComplete="off" name="data-source-name" placeholder="Customer database" /></label>
      <label className="field"><span>Database address (kept encrypted, never shown again)</span>
        <input className="input-field" type="password" value={url} onChange={(e) => setUrl(e.target.value)} required
               autoComplete="new-password" name="data-source-address" data-1p-ignore data-lpignore="true" placeholder="postgresql://agentforge_reader:password@db.company.com:5432/sales" />
        <small className="muted">PostgreSQL (postgresql://…) or MySQL (mysql://…). Add <code>?sslmode=require</code> for databases on the internet.</small>
      </label>
      <label className="help-small"><input type="checkbox" checked={useSsh} onChange={(e) => setUseSsh(e.target.checked)} />{" "}
        The database is inside the company network - connect through an SSH bastion</label>
      {useSsh && (
        <fieldset className="panel-box stack" aria-label="SSH bastion">
          <p className="muted help-small">Use the database address <em>inside</em> the company network above (e.g.
            db.internal:5432). Hephaestus connects to the bastion with its own key; the bastion forwards to the database.</p>
          <div className="row-actions">
            <button type="button" className="btn" onClick={() => void makeKey()}>{publicKey ? "Make a new key" : "1. Make Hephaestus's key"}</button>
          </div>
          {publicKey && <label className="field"><span>2. Give this PUBLIC key to IT - add it to the bastion user's ~/.ssh/authorized_keys</span>
            <textarea className="input-field nf-mono" rows={2} readOnly value={publicKey} onFocus={(e) => e.currentTarget.select()} />
            <small className="muted">The private key never leaves Hephaestus (stored encrypted). Save within an hour, or make a new key.</small></label>}
          <label className="field"><span>3. Bastion host</span>
            <input className="input-field" value={ssh.host} onChange={(e) => setSsh({ ...ssh, host: e.target.value })} placeholder="bastion.company.com" /></label>
          <label className="field cd-rows"><span>SSH port</span>
            <input className="input-field" type="number" min={1} max={65535} value={ssh.port} onChange={(e) => setSsh({ ...ssh, port: Number(e.target.value) })} /></label>
          <label className="field"><span>SSH user</span>
            <input className="input-field" value={ssh.user} onChange={(e) => setSsh({ ...ssh, user: e.target.value })} /></label>
          <label className="field"><span>4. Bastion host key fingerprint (pinned: a different server is refused)</span>
            <input className="input-field nf-mono" value={ssh.host_key_fingerprint} onChange={(e) => setSsh({ ...ssh, host_key_fingerprint: e.target.value.trim() })}
                   placeholder="SHA256:…" />
            <small className="muted">Ask IT, or run: <code>ssh-keyscan -t ed25519 bastion.company.com | ssh-keygen -lf -</code></small></label>
        </fieldset>
      )}
      <label className="field"><span>What is in it? (the AI reads this)</span>
        <textarea className="input-field" rows={3} value={description} onChange={(e) => setDescription(e.target.value)}
                  placeholder="Retail bank. customers = one row per customer; loans = loan applications with status approved/rejected; amounts in INR." /></label>
      <label className="field cd-rows"><span>Most rows per question</span>
        <input className="input-field" type="number" min={1} max={1000} value={maxRows} onChange={(e) => setMaxRows(Number(e.target.value))} /></label>
      <button type="button" className="link-button cd-help-toggle" onClick={() => setShowHelp(!showHelp)}>
        {showHelp ? "Hide" : "Recommended:"} create a read-only login for Hephaestus
      </button>
      {showHelp && <pre className="rv-json">{READ_ONLY_USER_SQL}</pre>}
      {error && <p className="form-error" role="alert">{error}</p>}
      <button className="btn primary" type="submit" disabled={busy || (useSsh && (!ssh.key_token || !ssh.host || !ssh.host_key_fingerprint))}>
        {busy ? "Testing the connection…" : "Test & connect"}</button>
    </form>
  );
}

/** Tables + columns, "Try a query" (editors), test / delete (owners). */
function SourceDetails({ source, isOwner, canQuery, onChanged, onDeleted }: {
  source: DataSource; isOwner: boolean; canQuery: boolean; onChanged: () => void; onDeleted: () => void;
}) {
  const [tables, setTables] = useState<DataTable[] | null>(null);
  const [open, setOpen] = useState<string | null>(null);
  const [sql, setSql] = useState("");
  const [result, setResult] = useState<QueryResult | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    getDataSourceSchema(source.id).then((s) => {
      setTables(s.tables);
      if (s.tables[0]) setSql(`SELECT * FROM ${s.tables[0].name} LIMIT 10`);
    }).catch(() => setTables([]));
  }, [source.id, source.last_tested_at]);

  async function run() {
    setBusy(true); setError(""); setResult(null);
    try { setResult(await tryDataSourceQuery(source.id, sql)); }
    catch (e) { setError(e instanceof Error ? e.message : "The query failed."); }
    finally { setBusy(false); }
  }

  async function retest() {
    try { await testDataSource(source.id); onChanged(); } catch (e) { setError(e instanceof Error ? e.message : "Test failed."); }
  }

  const isStore = source.mode === "provisioned";
  async function remove() {
    if (isStore) {
      const typed = window.prompt(`Delete the store "${source.name}"? Workflows and apps using it stop at once. This can't be `
        + "undone: its data is erased by the next clean-up after the workspace's retention period. Type the store's name to confirm.");
      if (typed === null) return;
      try { await deleteDataSource(source.id, typed); onDeleted(); }
      catch (e) { setError(e instanceof Error ? e.message : "Could not delete the store."); }
      return;
    }
    if (!window.confirm(`Disconnect "${source.name}"? Workflows using it will stop working. Your database itself is not touched.`)) return;
    try { await deleteDataSource(source.id); onDeleted(); } catch (e) { setError(e instanceof Error ? e.message : "Could not disconnect."); }
  }

  return (
    <section className="panel-box stack">
      <div className="cd-head">
        <h2>{source.name}</h2>
        <div className="row-actions">
          <button type="button" className="btn" onClick={() => void retest()}>{isStore ? "Refresh tables" : "Test connection"}</button>
          {isOwner && <button type="button" className="btn danger" onClick={() => void remove()}>{isStore ? "Delete store" : "Disconnect"}</button>}
        </div>
      </div>
      <p className="muted help-small">{source.address} · up to {source.max_rows} rows per question
        {source.last_tested_at && ` · checked ${new Date(source.last_tested_at).toLocaleString()}`}</p>
      {source.ssh && ("error" in source.ssh
        ? <p className="form-error help-small">{source.ssh.error}</p>
        : <details className="help-small"><summary>Through SSH bastion {source.ssh.user}@{source.ssh.host}:{source.ssh.port}</summary>
            <p className="muted">Host key pinned: <code>{source.ssh.host_key_fingerprint}</code></p>
            <p className="muted">Hephaestus&apos;s public key (in the bastion&apos;s authorized_keys):</p>
            <textarea className="input-field nf-mono" rows={2} readOnly value={source.ssh.public_key} onFocus={(e) => e.currentTarget.select()} />
          </details>)}
      {source.description && <p>{source.description}</p>}

      <DictionaryEditor key={source.last_tested_at ?? source.id} source={source} isOwner={isOwner} onSaved={onChanged} />
      {isOwner && isStore && <ImportBox source={source} onImported={onChanged} />}
      {isOwner && !isStore && <WriteLoginBox source={source} onChanged={onChanged} />}

      <h3 className="cd-h3">Tables ({tables?.length ?? "…"})</h3>
      <ul className="cd-tables">
        {tables?.map((t) => (
          <li key={t.name}>
            <button type="button" className="link-button" onClick={() => setOpen(open === t.name ? null : t.name)}>
              {open === t.name ? "▾" : "▸"} {t.name} <span className="muted">({t.columns.length} columns)</span>
            </button>
            {open === t.name && (
              <div className="cd-columns">
                {t.columns.map((c) => <span key={c.name} className="code-inline">{c.name} <span className="muted">{c.type.toLowerCase()}</span></span>)}
              </div>
            )}
          </li>
        ))}
      </ul>

      {canQuery && (
        <>
          <h3 className="cd-h3">Try a question (SQL)</h3>
          <textarea className="input-field nf-mono" rows={3} value={sql} onChange={(e) => setSql(e.target.value)} aria-label="SQL query" />
          <div className="row-actions">
            <button type="button" className="btn primary" disabled={busy || !sql.trim()} onClick={() => void run()}>{busy ? "Running…" : "▶ Run query"}</button>
            <span className="muted help-small">Read-only: SELECT / WITH only.</span>
          </div>
        </>
      )}
      {error && <p className="form-error" role="alert">{error}</p>}
      {result && (
        <>
          <p className="muted help-small">{result.row_count} rows{result.truncated ? ` (only the first ${result.row_count} - add WHERE or LIMIT)` : ""}</p>
          <ResultView output={result.rows} />
        </>
      )}
    </section>
  );
}

/** Owners: the optional SEPARATE login that lets the 'Update records' block change data (after approval). */
function WriteLoginBox({ source, onChanged }: { source: DataSource; onChanged: () => void }) {
  const [url, setUrl] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function save(value: string | null) {
    setBusy(true); setError("");
    try { await updateDataSource(source.id, { write_url: value }); setUrl(""); onChanged(); }
    catch (e) { setError(e instanceof Error ? e.message : "Could not save."); }
    finally { setBusy(false); }
  }

  return (
    <div className="stack">
      <h3 className="cd-h3">Changes (Update records)</h3>
      <p className="muted help-small">
        {source.writes_enabled
          ? "A write login is saved. Workflows can change only the tables and columns listed under \"writable\" in the data dictionary, and only after a person approves. Every change is kept in the change history."
          : "Off. Hephaestus only reads this database. To let workflows change records (after a person approves), add a SEPARATE database login that may update only the tables you want, then list them under \"writable\" in the data dictionary."}
      </p>
      {error && <p className="form-error" role="alert">{error}</p>}
      <div className="row-actions" style={{ flexWrap: "wrap" }}>
        <input className="input-field nf-mono" type="password" value={url} autoComplete="off" style={{ minWidth: 280 }}
               onChange={(e) => setUrl(e.target.value)} aria-label="Write login address"
               placeholder={source.writes_enabled ? "Replace the write login…" : "postgresql://writer:password@host/db"} />
        <button className="btn" type="button" disabled={busy || !url.trim()} onClick={() => void save(url.trim())}>Save write login</button>
        {source.writes_enabled && <button className="btn danger" type="button" disabled={busy} onClick={() => void save(null)}>Turn changes off</button>}
      </div>
    </div>
  );
}

/** Owners, Hephaestus stores only: a CSV, Excel or Parquet file into a new table, a replaced one, or added rows. */
function ImportBox({ source, onImported }: { source: DataSource; onImported: () => void }) {
  const [file, setFile] = useState<File | null>(null);
  const [table, setTable] = useState("");
  const [mode, setMode] = useState<ImportMode>("create");
  const [sheet, setSheet] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [done, setDone] = useState<ImportResult | null>(null);
  const isExcel = !!file && /\.xlsx$/i.test(file.name);

  function pick(chosen: File | null) {
    setFile(chosen); setDone(null); setError("");
    if (chosen) setTable(chosen.name.replace(/\.[^.]+$/, "").toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_+|_+$/g, ""));
  }
  async function run(event: React.FormEvent) {
    event.preventDefault();
    if (!file) return;
    setBusy(true); setError(""); setDone(null);
    try { setDone(await importIntoStore(source.id, file, { table, mode, sheet: isExcel ? sheet : "" })); onImported(); }
    catch (e) { setError(e instanceof Error ? e.message : "The import failed."); }
    finally { setBusy(false); }
  }
  return (
    <form className="stack cd-import" onSubmit={(e) => void run(e)}>
      <h3 className="cd-h3">Import a file</h3>
      <p className="muted help-small">CSV, Excel (.xlsx) or Parquet, up to 50 MB. Column names are cleaned and types detected.
        If anything goes wrong, the store stays as it was.</p>
      <div className="cd-import-row">
        <label className="field"><span>File</span>
          <input className="input-field" type="file" accept=".csv,.tsv,.txt,.xlsx,.parquet"
                 onChange={(e) => pick(e.target.files?.[0] ?? null)} /></label>
        <label className="field"><span>Table</span>
          <input className="input-field nf-mono" value={table} maxLength={63} onChange={(e) => setTable(e.target.value)} placeholder="claims" /></label>
        <label className="field"><span>How</span>
          <select className="input-field" value={mode} onChange={(e) => setMode(e.target.value as ImportMode)}>
            <option value="create">Create a new table</option>
            <option value="replace">Replace the table</option>
            <option value="append">Add rows to the table</option>
          </select></label>
        {isExcel && <label className="field"><span>Sheet (blank = first)</span>
          <input className="input-field" value={sheet} onChange={(e) => setSheet(e.target.value)} /></label>}
      </div>
      {error && <p className="form-error" role="alert">{error}</p>}
      {done && <p className="banner info" role="status">{done.mode === "append" ? "Added" : "Loaded"} {done.rows.toLocaleString()} rows
        into <code>{done.table}</code> ({done.columns.length} columns).</p>}
      <div className="row-actions">
        <button className="btn primary" type="submit" disabled={busy || !file || !table.trim()}>{busy ? "Importing…" : "Import"}</button>
      </div>
    </form>
  );
}
