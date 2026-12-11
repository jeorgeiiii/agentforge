"use client";
/**
 * Build > Knowledge > one knowledge base - /knowledge/[id] (PRD B-11)
 *   Pages      reviewed pages: agents use the approved version only; every save is a new draft version
 *   Documents  uploaded files, read and indexed inside this deployment; scanned pages are reported, not read
 *   Ask        try a question: pages first, then passages, each with its source
 *   Settings   name, description, the sensitive mark, and delete
 */
import { ArrowLeft, Check, Download, FileText, History, Lock, Network, Plus, Search, Trash2, Upload } from "lucide-react";
import Link from "next/link";
import { use, useCallback, useEffect, useRef, useState } from "react";
import { EmptyState, ListSkeleton } from "@/components/feedback";
import StatusChip from "@/components/status-chip";
import {
  addKnowledgeDocument, approveKnowledgeDocument, approveKnowledgePage, askKnowledge, createKnowledgePage, deleteKnowledgeDocument, deleteKnowledgePage,
  downloadKnowledgeBundle, getKnowledgeBase, getKnowledgePage, importKnowledgeBundle, importOntologyIntoKnowledge, knowledgePageVersions,
  listKnowledgeDocuments, listKnowledgePages, saveKnowledgePage, type KnowledgeAnswer, type KnowledgeBase,
  type KnowledgeDocument, type KnowledgePage, type KnowledgePageSummary, type KnowledgePageVersion,
} from "@/lib/api";
import { timeAgo } from "@/lib/format";
import { usePermissions } from "@/lib/permissions";
import SettingsTab from "./settings";

type Tab = "pages" | "documents" | "ask" | "settings";

export default function KnowledgeBasePage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const { can } = usePermissions();
  const [kb, setKb] = useState<KnowledgeBase | null>(null);
  const [tab, setTab] = useState<Tab>("pages");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const importInput = useRef<HTMLInputElement>(null);

  const reload = useCallback(() => getKnowledgeBase(id).then(setKb).catch((e) => setError(e.message)), [id]);
  useEffect(() => { void reload(); }, [reload]);

  async function importOntology() {
    setError(""); setNotice("");
    try {
      const r = await importOntologyIntoKnowledge(id);
      setNotice(`Added ${r.created} and updated ${r.updated} object pages from the ontology, as drafts to approve.`);
      void reload(); setTab("pages");
    } catch (e) { setError(e instanceof Error ? e.message : "Could not import the ontology."); }
  }

  async function exportBundle() {
    setError(""); setNotice("");
    try {
      const blob = await downloadKnowledgeBundle(id);
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url; a.download = `${kb?.name || "knowledge"}.okf.zip`;
      document.body.appendChild(a); a.click(); a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (e) { setError(e instanceof Error ? e.message : "Could not export."); }
  }

  async function importBundle(file: File | undefined) {
    if (!file) return;
    setError(""); setNotice("");
    try {
      const r = await importKnowledgeBundle(id, file);
      setNotice(`Imported ${r.created} new and ${r.updated} changed pages as drafts` +
        (r.unchanged ? `; ${r.unchanged} already matched and were left as they are.` : ".") +
        (r.problems.length ? ` Skipped ${r.problems.length}: ${r.problems.map((p) => `${p.file} (${p.reason})`).join("; ")}` : ""));
      void reload(); setTab("pages");
    } catch (e) { setError(e instanceof Error ? e.message : "Import failed."); }
  }

  if (!kb) return <main className="container">{error ? <p className="form-error" role="alert">{error}</p> : <ListSkeleton />}</main>;
  return (
    <main className="container">
      <Link href="/knowledge" className="reg-back"><ArrowLeft size={16} aria-hidden /> Knowledge</Link>
      <div className="page-head-row">
        <header className="page-title">
          <h1>{kb.name}</h1>
          <p>{kb.sensitive && <><Lock size={14} aria-hidden /> Sensitive · </>}{kb.approved_pages} of {kb.pages} pages approved · {kb.documents} documents
            {kb.description ? ` · ${kb.description}` : ""}</p>
        </header>
        <div className="row-actions">
          <button type="button" className="btn" onClick={() => void exportBundle()}><Download size={16} aria-hidden /> Export OKF</button>
          {can("build.knowledge.edit") && <>
            <button type="button" className="btn" onClick={() => importInput.current?.click()}><Upload size={16} aria-hidden /> Import OKF</button>
            <button type="button" className="btn" onClick={() => void importOntology()}><Network size={16} aria-hidden /> Import the ontology</button>
            <input ref={importInput} type="file" accept=".zip,application/zip" hidden onChange={(e) => { void importBundle(e.target.files?.[0]); e.target.value = ""; }} />
          </>}
        </div>
      </div>
      {error && <p className="form-error" role="alert">{error}</p>}
      {notice && <p className="banner info" role="status">{notice}</p>}
      <div className="chip-row" role="tablist" aria-label="Knowledge base">
        {([["pages", "Pages"], ["documents", "Documents"], ["ask", "Ask"],
          ...(can("build.knowledge.edit") ? [["settings", "Settings"]] : [])] as [Tab, string][]).map(([t, label]) => (
          <button key={t} type="button" role="tab" aria-selected={tab === t} className={`chip${tab === t ? " active" : ""}`} onClick={() => setTab(t)}>{label}</button>
        ))}
      </div>
      {tab === "pages" && <PagesTab kbId={id} canEdit={can("build.knowledge.edit")} canReview={can("build.knowledge.review")} onChange={() => void reload()} />}
      {tab === "documents" && <DocumentsTab kbId={id} canEdit={can("build.knowledge.edit")} canReview={can("build.knowledge.review")}
        onChange={() => void reload()} />}
      {tab === "ask" && <AskTab kbId={id} />}
      {tab === "settings" && can("build.knowledge.edit") && <SettingsTab kb={kb} canEdit={can("build.knowledge.edit")} canReview={can("build.knowledge.review")}
        onSaved={setKb} />}
    </main>
  );
}

function pageStatus(p: KnowledgePageSummary) {
  if (p.approved_version === null) return { tone: "neutral" as const, label: `Draft · v${p.version}` };
  if (p.approved_version < p.version) return { tone: "warn" as const, label: `Approved v${p.approved_version} · changes waiting` };
  return { tone: "good" as const, label: `Approved · v${p.version}` };
}

function PagesTab({ kbId, canEdit, canReview, onChange }: { kbId: string; canEdit: boolean; canReview: boolean; onChange: () => void }) {
  const [pages, setPages] = useState<KnowledgePageSummary[] | null>(null);
  const [selected, setSelected] = useState<number | "new" | null>(null);
  const load = useCallback(() => listKnowledgePages(kbId).then(setPages).catch(() => setPages([])), [kbId]);
  useEffect(() => { void load(); }, [load]);
  return (
    <div className="kn-pages">
      <aside className="kn-list" aria-label="Pages">
        {canEdit && <button type="button" className="btn primary" onClick={() => setSelected("new")}><Plus size={16} aria-hidden /> New page</button>}
        {pages === null && <ListSkeleton />}
        {pages?.length === 0 && <p className="muted">No pages yet. Write the policies people follow, one page each.</p>}
        {pages?.map((p) => {
          const st = pageStatus(p);
          return (
            <button key={p.id} type="button" className={`kn-item${selected === p.id ? " active" : ""}`} onClick={() => setSelected(p.id)}>
              <strong>{p.title}</strong><span className="muted">{p.type}</span><StatusChip tone={st.tone}>{st.label}</StatusChip>
            </button>
          );
        })}
      </aside>
      <section className="kn-editor">
        {selected === null ? <p className="muted">Choose a page, or write a new one.</p>
          : <PageEditor key={String(selected)} kbId={kbId} pageId={selected === "new" ? null : selected} canEdit={canEdit} canReview={canReview}
                        onSaved={(id) => { void load(); onChange(); setSelected(id); }}
                        onDeleted={() => { void load(); onChange(); setSelected(null); }} />}
      </section>
    </div>
  );
}

function PageEditor({ kbId, pageId, canEdit, canReview, onSaved, onDeleted }: {
  kbId: string; pageId: number | null; canEdit: boolean; canReview: boolean; onSaved: (id: number) => void;
  onDeleted: () => void;
}) {
  const [page, setPage] = useState<KnowledgePage | null>(null);
  const [title, setTitle] = useState("");
  const [type, setType] = useState("policy");
  const [body, setBody] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [versions, setVersions] = useState<KnowledgePageVersion[] | null>(null);
  useEffect(() => {
    if (pageId === null) return;
    getKnowledgePage(kbId, pageId).then((p) => { setPage(p); setTitle(p.title); setType(p.type); setBody(p.body); })
      .catch((e) => setError(e.message));
  }, [kbId, pageId]);
  const dirty = !page || title !== page.title || type !== page.type || body !== page.body;

  async function save() {
    setBusy(true); setError("");
    try {
      const saved = page ? await saveKnowledgePage(kbId, page.id, { title, type, body }) : await createKnowledgePage(kbId, { title, type, body });
      setPage(saved); onSaved(saved.id);
    } catch (e) { setError(e instanceof Error ? e.message : "Could not save."); }
    finally { setBusy(false); }
  }
  async function approve() {
    if (!page) return;
    setBusy(true); setError("");
    try { const p = await approveKnowledgePage(kbId, page.id, page.version); setPage(p); onSaved(p.id); }
    catch (e) { setError(e instanceof Error ? e.message : "Could not approve."); }
    finally { setBusy(false); }
  }
  async function retire() {
    if (!page || !window.confirm(`Delete "${page.title}" and all its versions? Agents stop using it at once.`)) return;
    setBusy(true); setError("");
    try { await deleteKnowledgePage(kbId, page.id); onDeleted(); }
    catch (e) { setError(e instanceof Error ? e.message : "Could not delete the page."); setBusy(false); }
  }
  if (pageId !== null && !page) return error ? <p className="form-error" role="alert">{error}</p> : <ListSkeleton />;
  const waiting = page && page.approved_version !== page.version;
  return (
    <div className="ab-form">
      {page && <p className="muted">{page.approved_version ? `Agents use version ${page.approved_version}` : "Agents do not use this page until it is approved"}
        {waiting && page.approved_version ? `; version ${page.version} is waiting for review` : ""}.</p>}
      <div className="kn-row">
        <div className="ab-field"><label htmlFor="kn-title">Title</label>
          <input id="kn-title" className="input-field" maxLength={200} value={title} disabled={!canEdit} onChange={(e) => setTitle(e.target.value)} /></div>
        <div className="ab-field"><label htmlFor="kn-type">Type</label>
          <input id="kn-type" className="input-field" list="kn-types" maxLength={60} value={type} disabled={!canEdit} onChange={(e) => setType(e.target.value)} />
          <datalist id="kn-types"><option value="policy" /><option value="procedure" /><option value="form" /><option value="faq" /><option value="contact" /></datalist></div>
      </div>
      <div className="ab-field"><label htmlFor="kn-body">Text (Markdown)</label>
        <textarea id="kn-body" className="input-field kn-body" rows={16} value={body} disabled={!canEdit} onChange={(e) => setBody(e.target.value)} /></div>
      {error && <p className="form-error" role="alert">{error}</p>}
      <div className="row-actions">
        {page && <button type="button" className="btn" onClick={() => void knowledgePageVersions(kbId, page.id).then(setVersions)
          .catch((e) => setError(e instanceof Error ? e.message : "Could not load the versions."))}><History size={16} aria-hidden /> Versions</button>}
        {canReview && page && <button type="button" className="btn" disabled={busy} onClick={() => void retire()}><Trash2 size={16} aria-hidden /> Delete page</button>}
        {canEdit && <button type="button" className="btn" disabled={busy || !dirty || !title.trim()} onClick={() => void save()}>{page ? "Save draft" : "Create page"}</button>}
        {canReview && page && waiting && !dirty && <button type="button" className="btn primary" disabled={busy} onClick={() => void approve()}>
          <Check size={16} aria-hidden /> Approve version {page.version}</button>}
      </div>
      {versions && (
        <ul className="kn-versions">
          {versions.map((v) => <li key={v.version}><strong>Version {v.version}</strong>{v.approved && <StatusChip tone="good">Approved</StatusChip>}
            <span className="muted">{v.by ?? "Someone"} · {timeAgo(v.created_at)}</span></li>)}
        </ul>
      )}
    </div>
  );
}

function docStatus(d: KnowledgeDocument) {
  if (d.status === "failed") return { tone: "bad" as const, label: "Failed" };
  if (d.status === "queued") return { tone: "neutral" as const, label: "Reading…" };
  if (!d.approved_at) return { tone: "warn" as const, label: "Waiting for review" };
  return { tone: "good" as const, label: "Approved" };
}

function DocumentsTab({ kbId, canEdit, canReview, onChange }: {
  kbId: string; canEdit: boolean; canReview: boolean; onChange: () => void;
}) {
  const [docs, setDocs] = useState<KnowledgeDocument[] | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const input = useRef<HTMLInputElement>(null);
  const load = useCallback(() => listKnowledgeDocuments(kbId).then(setDocs).catch((e) => setError(e.message)), [kbId]);
  useEffect(() => { void load(); }, [load]);
  const polls = useRef(0);
  useEffect(() => {
    if (!docs?.some((d) => d.status === "queued")) { polls.current = 0; return; }
    if (polls.current >= 60) return; // about two minutes; reopening the tab checks again
    const t = setTimeout(() => { polls.current += 1; void load(); }, 2000);
    return () => clearTimeout(t);
  }, [docs, load]);

  async function upload(files: FileList | null) {
    if (!files?.length) return;
    setBusy(true); setError("");
    try { for (const f of Array.from(files)) await addKnowledgeDocument(kbId, f); await load(); onChange(); }
    catch (e) { setError(e instanceof Error ? e.message : "Upload failed."); }
    finally { setBusy(false); }
  }
  return (
    <div className="stack">
      {canEdit && (
        <div className="row-actions">
          <button type="button" className="btn primary" disabled={busy} onClick={() => input.current?.click()}><Upload size={16} aria-hidden /> {busy ? "Uploading…" : "Add documents"}</button>
          <span className="muted">PDF, Word or text, up to 20 MB. Read inside this deployment; scanned pages are not read yet.
            Agents use a document once a reviewer approves it.</span>
          <input ref={input} type="file" multiple hidden accept=".pdf,.docx,.txt,.md,.csv,.html" onChange={(e) => { void upload(e.target.files); e.target.value = ""; }} />
        </div>
      )}
      {error && <p className="form-error" role="alert">{error}</p>}
      {docs === null && <ListSkeleton />}
      {docs?.length === 0 && <EmptyState icon={FileText} title="No documents yet">Forms, handbooks and letters agents can quote from.</EmptyState>}
      {docs && docs.length > 0 && (
        <div className="table-card"><table className="data-table">
          <thead><tr><th scope="col">Document</th><th scope="col">Status</th><th scope="col" className="num">Pages</th><th scope="col" className="num">Passages</th><th scope="col"><span className="sr-only">Actions</span></th></tr></thead>
          <tbody>{docs.map((d) => (
            <tr key={d.id}>
              <th scope="row">{d.name}{d.warnings.length > 0 && <div className="muted kn-warn">{d.warnings.join("; ")}</div>}
                {d.error && <div className="bad-text kn-warn">{d.error}</div>}</th>
              <td><StatusChip tone={docStatus(d).tone}>{docStatus(d).label}</StatusChip></td>
              <td className="num">{d.pages}</td><td className="num">{d.chunks}</td>
              <td className="actions">
                {canReview && d.status === "ready" && !d.approved_at && <button type="button" className="btn small primary"
                  onClick={() => void approveKnowledgeDocument(kbId, d.id).then(() => { void load(); onChange(); })
                    .catch((e) => setError(e instanceof Error ? e.message : "Could not approve."))}>
                  <Check size={14} aria-hidden /> Approve</button>}
                {canEdit && <button type="button" className="btn small" aria-label={`Delete ${d.name}`}
                onClick={() => window.confirm(`Delete ${d.name}? Agents will stop quoting it.`) && void deleteKnowledgeDocument(kbId, d.id).then(() => { void load(); onChange(); })}>
                <Trash2 size={14} aria-hidden /></button>}</td>
            </tr>
          ))}</tbody>
        </table></div>
      )}
    </div>
  );
}

function AskTab({ kbId }: { kbId: string }) {
  const [query, setQuery] = useState("");
  const [answer, setAnswer] = useState<KnowledgeAnswer | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function ask(e: React.FormEvent) {
    e.preventDefault(); setBusy(true); setError("");
    try { setAnswer(await askKnowledge(kbId, query)); }
    catch (err) { setError(err instanceof Error ? err.message : "Could not search."); }
    finally { setBusy(false); }
  }
  let n = 0;
  return (
    <div className="stack">
      <form className="reg-toolbar" onSubmit={(e) => void ask(e)}>
        <label className="reg-search"><Search size={18} aria-hidden />
          <input className="input-field" value={query} maxLength={2000} placeholder="What does a new Medicare patient need to bring?"
                 onChange={(e) => setQuery(e.target.value)} aria-label="Question" /></label>
        <button type="submit" className="btn primary" disabled={busy || !query.trim()}>{busy ? "Looking…" : "Ask"}</button>
      </form>
      <p className="muted">This shows what an agent would be given to answer from. Agents quote the numbered sources.</p>
      {error && <p className="form-error" role="alert">{error}</p>}
      {answer && answer.pages.length === 0 && answer.passages.length === 0 && <p className="muted">Nothing in this knowledge base matches.</p>}
      {answer && (
        <ol className="kn-results">
          {answer.pages.map((p) => (
            <li key={`p${p.page_id}`}><div className="kn-cite">[{++n}] {p.title} <span className="muted">({p.type}, version {p.version})</span></div>
              <p>{p.text.length > 600 ? `${p.text.slice(0, 600)}…` : p.text}</p></li>
          ))}
          {answer.passages.map((p, i) => (
            <li key={`d${i}`}><div className="kn-cite">[{++n}] {p.document} <span className="muted">page {p.page}</span></div><p>{p.text}</p></li>
          ))}
        </ol>
      )}
    </div>
  );
}
