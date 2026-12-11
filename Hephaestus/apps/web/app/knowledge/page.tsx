"use client";
/**
 * Build > Knowledge - /knowledge (PRD B-11)
 * Knowledge bases of this workspace: reviewed pages (policies, procedures) and documents agents can look up.
 */
import { BookOpenText, Lock, Plus } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { EmptyState, ListSkeleton } from "@/components/feedback";
import StatusChip from "@/components/status-chip";
import { createKnowledgeBase, listKnowledgeBases, type KnowledgeBase } from "@/lib/api";
import { timeAgo } from "@/lib/format";
import { usePermissions } from "@/lib/permissions";
import { useSession } from "@/lib/session";

export default function KnowledgePage() {
  const router = useRouter();
  const { status, workspace } = useSession();
  const { can } = usePermissions();
  const [bases, setBases] = useState<KnowledgeBase[] | null>(null);
  const [error, setError] = useState("");
  const [creating, setCreating] = useState(false);
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [sensitive, setSensitive] = useState(false);

  useEffect(() => {
    if (status === "signed-out") router.replace("/login?next=/knowledge");
    if (!workspace) return;
    listKnowledgeBases(workspace.id).then(setBases).catch((e) => { setError(e.message); setBases([]); });
  }, [status, workspace, router]);

  async function create(e: React.FormEvent) {
    e.preventDefault();
    if (!workspace) return;
    try {
      const kb = await createKnowledgeBase(workspace.id, { name: name.trim(), description, sensitive });
      router.push(`/knowledge/${kb.id}`);
    } catch (err) { setError(err instanceof Error ? err.message : "Could not create it."); }
  }

  const canEdit = can("build.knowledge.edit");
  return (
    <main className="container">
      <div className="page-head-row">
        <header className="page-title">
          <h1>Knowledge</h1>
          <p>Policies, procedures and documents your agents look up and quote.</p>
        </header>
        {canEdit && !creating && <button className="btn primary" onClick={() => setCreating(true)}><Plus size={16} aria-hidden /> New knowledge base</button>}
      </div>
      {error && <p className="form-error" role="alert">{error}</p>}
      {creating && (
        <form className="panel-box ab-new" onSubmit={(e) => void create(e)}>
          <div className="ab-field"><label htmlFor="kb-name">Name</label>
            <input id="kb-name" className="input-field" autoFocus maxLength={200} value={name} placeholder="Clinic policies"
                   onChange={(e) => setName(e.target.value)} /></div>
          <div className="ab-field"><label htmlFor="kb-desc">What it covers</label>
            <input id="kb-desc" className="input-field" maxLength={2000} value={description}
                   placeholder="Front-desk policies, payer rules and forms" onChange={(e) => setDescription(e.target.value)} /></div>
          <label className="ab-check"><input type="checkbox" checked={sensitive} onChange={(e) => setSensitive(e.target.checked)} />
            Holds sensitive data (patient or personal information): its agents must use an AI provider with a data agreement</label>
          <div className="row-actions">
            <button type="button" className="btn" onClick={() => setCreating(false)}>Cancel</button>
            <button type="submit" className="btn primary" disabled={!name.trim()}>Create</button>
          </div>
        </form>
      )}
      {bases === null && <ListSkeleton />}
      {bases?.length === 0 && !creating && (
        <EmptyState icon={BookOpenText} title="No knowledge yet"
          action={canEdit ? <button className="btn primary" onClick={() => setCreating(true)}>New knowledge base</button> : undefined}>
          Write the policies your team follows, upload the forms and documents they use, and agents answer from them with sources.
        </EmptyState>
      )}
      {bases && bases.length > 0 && (
        <div className="rows">
          {bases.map((kb) => (
            <Link key={kb.id} href={`/knowledge/${kb.id}`} className="row md-interactive">
              <span className="row-icon" aria-hidden="true"><BookOpenText size={20} /></span>
              <span className="row-main">
                <strong>{kb.name}</strong>
                <span className="row-sub">
                  {kb.sensitive && <StatusChip tone="warn"><Lock size={12} aria-hidden /> Sensitive</StatusChip>}
                  {kb.approved_pages} of {kb.pages} pages approved · {kb.documents} documents · Updated {timeAgo(kb.updated_at)}
                </span>
              </span>
            </Link>
          ))}
        </div>
      )}
    </main>
  );
}
