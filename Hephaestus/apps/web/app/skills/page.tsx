"use client";
/**
 * Skills (/skills): the workspace's SKILL.md files - written instructions an AI Agent follows for a repetitive task.
 * Write one here, or upload a SKILL.md; download any skill as the standard file. AI Agent blocks choose their skills
 * (in the block's settings) and use each "always" (in every run) or "when needed" (read on demand).
 */
import { Download, FileUp, Plus, Sparkles as ScrollText, Trash2 } from "lucide-react";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";

import { EmptyState, ListSkeleton } from "@/components/feedback";
import { createSkill, deleteSkill, exportSkillMd, getSkill, importSkillMd, listSkills, updateSkill, type Skill } from "@/lib/api";
import { timeAgo } from "@/lib/format";
import { usePermissions } from "@/lib/permissions";
import { useSession } from "@/lib/session";

type Draft = { id: number | null; name: string; description: string; body: string };
const EMPTY: Draft = { id: null, name: "", description: "",
  body: "## Steps\n1. \n2. \n\n## Rules\n- \n\n## Output\nWhat the answer should look like." };

export default function SkillsPage() {
  const router = useRouter();
  const { status, workspace } = useSession();
  const { can } = usePermissions();
  const [skills, setSkills] = useState<Skill[] | null>(null);
  const [draft, setDraft] = useState<Draft | null>(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState<number | null>(null);
  const fileInput = useRef<HTMLInputElement>(null);
  const canEdit = can("build.agents.create");

  async function reload() {
    if (!workspace) return;
    try { setSkills(await listSkills(workspace.id)); } catch (e) { setError((e as Error).message); setSkills([]); }
  }
  useEffect(() => {
    if (status === "signed-out") router.replace("/login?next=/skills");
    void reload();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [status, workspace, router]);

  async function open(id: number) {
    setError(""); setNotice("");
    try {
      const s = await getSkill(id);
      setDraft({ id: s.id, name: s.name, description: s.description, body: s.body ?? "" });
    } catch (e) { setError((e as Error).message); }
  }

  async function save(e: React.FormEvent) {
    e.preventDefault();
    if (!workspace || !draft) return;
    setBusy(true); setError("");
    try {
      const saved = draft.id === null
        ? await createSkill(workspace.id, { name: draft.name, description: draft.description, body: draft.body })
        : await updateSkill(draft.id, { name: draft.name, description: draft.description, body: draft.body });
      setDraft({ id: saved.id, name: saved.name, description: saved.description, body: saved.body ?? draft.body });
      setNotice(`Saved “${saved.name}”. New runs use this text; runs that already started keep theirs.`);
      await reload();
    } catch (err) { setError((err as Error).message); } finally { setBusy(false); }
  }

  async function upload(file: File | undefined, replace = false) {
    if (!workspace || !file) return;
    setError(""); setNotice("");
    try {
      const text = await file.text();
      const skill = await importSkillMd(workspace.id, text, replace);
      setNotice(`Imported “${skill.name}”.`);
      await reload();
      await open(skill.id);
    } catch (err) {
      const message = (err as Error).message;
      if (!replace && message.includes("already exists")) {
        setError(`${message}`);
        pendingReplace.current = file;
      } else {
        setError(message);
      }
    } finally {
      if (fileInput.current) fileInput.current.value = "";
    }
  }
  const pendingReplace = useRef<File | null>(null);

  async function download(skill: Skill) {
    try {
      const text = await exportSkillMd(skill.id);
      const url = URL.createObjectURL(new Blob([text], { type: "text/markdown" }));
      const link = document.createElement("a");
      link.href = url;
      link.download = `${skill.name}.SKILL.md`;
      link.click();
      window.setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (e) { setError((e as Error).message); }
  }

  async function remove(id: number) {
    setError("");
    try {
      await deleteSkill(id);
      setConfirmDelete(null);
      if (draft?.id === id) setDraft(null);
      setNotice("Deleted. Agent blocks that used it must choose their skills again before their next run.");
      await reload();
    } catch (e) { setError((e as Error).message); }
  }

  return (
    <main className="container">
      <div className="page-head-row">
        <header className="page-title">
          <h1>Skills</h1>
          <p>Written instructions (SKILL.md) your AI agents follow for repetitive tasks - write them once, use them in any agent.</p>
        </header>
        {canEdit && (
          <div className="row-actions">
            <button className="btn" onClick={() => fileInput.current?.click()}><FileUp size={16} aria-hidden /> Upload SKILL.md</button>
            <button className="btn primary" onClick={() => { setDraft({ ...EMPTY }); setNotice(""); setError(""); }}>
              <Plus size={16} aria-hidden /> New skill</button>
          </div>
        )}
        <input ref={fileInput} type="file" accept=".md,text/markdown,text/plain" hidden
               onChange={(e) => void upload(e.target.files?.[0])} />
      </div>
      {error && (
        <p className="form-error" role="alert">{error}
          {pendingReplace.current && error.includes("already exists") && (
            <> <button className="btn small" onClick={() => { const f = pendingReplace.current; pendingReplace.current = null; void upload(f ?? undefined, true); }}>
              Replace it</button></>
          )}
        </p>
      )}
      {notice && <p className="form-ok" role="status">{notice}</p>}

      {draft && (
        <form className="panel-box ab-new skill-form" onSubmit={(e) => void save(e)}>
          <div className="ab-field"><label htmlFor="sk-name">Name</label>
            <input id="sk-name" className="input-field" autoFocus maxLength={64} value={draft.name} disabled={!canEdit}
                   placeholder="invoice-disputes" onChange={(e) => setDraft({ ...draft, name: e.target.value })} />
            <small className="muted">Lower-case words joined with hyphens - other text is turned into this form.</small></div>
          <div className="ab-field"><label htmlFor="sk-desc">When to use it</label>
            <textarea id="sk-desc" className="input-field" rows={2} maxLength={1024} value={draft.description} disabled={!canEdit}
                      placeholder="Use when a customer says an invoice is wrong (wrong amount, double charge, missing discount)."
                      onChange={(e) => setDraft({ ...draft, description: e.target.value })} />
            <small className="muted">Agents that use this skill “when needed” decide from this line - say what it does and when.</small></div>
          <div className="ab-field"><label htmlFor="sk-body">Instructions (Markdown)</label>
            <textarea id="sk-body" className="input-field skill-body" rows={16} maxLength={30000} value={draft.body} disabled={!canEdit}
                      onChange={(e) => setDraft({ ...draft, body: e.target.value })} />
            <small className="muted">{draft.body.length.toLocaleString()} / 30,000 characters. Keep steps short; long reference material belongs in Knowledge.</small></div>
          <div className="row-actions">
            <button type="button" className="btn" onClick={() => setDraft(null)}>Close</button>
            {canEdit && <button type="submit" className="btn primary" disabled={busy || !draft.name.trim()}>{busy ? "Saving…" : "Save skill"}</button>}
          </div>
        </form>
      )}

      {skills === null && <ListSkeleton />}
      {skills?.length === 0 && !draft && (
        <EmptyState icon={ScrollText} title="No skills yet"
          action={canEdit ? <button className="btn primary" onClick={() => setDraft({ ...EMPTY })}>New skill</button> : undefined}>
          A skill is a SKILL.md file: a name, when to use it, and the steps to follow. Give it to an AI Agent block and the
          agent follows it every run, or reads it when a task matches.
        </EmptyState>
      )}
      {skills && skills.length > 0 && (
        <div className="rows">
          {skills.map((s) => (
            <div key={s.id} className="row">
              <span className="row-icon" aria-hidden="true"><ScrollText size={20} /></span>
              <button type="button" className="row-main skill-open" onClick={() => void open(s.id)}>
                <strong>{s.name}</strong>
                <span className="row-sub">{s.description} · {s.size.toLocaleString()} characters · Updated {timeAgo(s.updated_at)}</span>
              </button>
              <button type="button" className="btn small" onClick={() => void download(s)} title="Download as SKILL.md">
                <Download size={14} aria-hidden /> SKILL.md</button>
              {canEdit && (confirmDelete === s.id ? (
                <>
                  <button type="button" className="btn small danger" onClick={() => void remove(s.id)}>Delete it</button>
                  <button type="button" className="btn small" onClick={() => setConfirmDelete(null)}>Keep</button>
                </>
              ) : (
                <button type="button" className="btn small" onClick={() => setConfirmDelete(s.id)} aria-label={`Delete ${s.name}`}>
                  <Trash2 size={14} aria-hidden /></button>
              ))}
            </div>
          ))}
        </div>
      )}
    </main>
  );
}
