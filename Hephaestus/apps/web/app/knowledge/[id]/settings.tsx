"use client";
/** Settings tab of a knowledge base: rename, describe, mark sensitive, and delete after typing the exact name. */
import { Trash2 } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { deleteKnowledgeBase, updateKnowledgeBase, type KnowledgeBase } from "@/lib/api";

export default function SettingsTab({ kb, canEdit, canReview, onSaved }: {
  kb: KnowledgeBase; canEdit: boolean; canReview: boolean; onSaved: (kb: KnowledgeBase) => void;
}) {
  const router = useRouter();
  const [name, setName] = useState(kb.name);
  const [description, setDescription] = useState(kb.description);
  const [sensitive, setSensitive] = useState(kb.sensitive);
  const [confirm, setConfirm] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const lockedOn = kb.sensitive && !canReview; // only a reviewer may lower the protection
  const changed = name.trim() !== kb.name || description !== kb.description || sensitive !== kb.sensitive;

  async function save(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true); setError(""); setNotice("");
    try {
      const saved = await updateKnowledgeBase(kb.id, { name: name.trim(), description, sensitive });
      onSaved(saved); setNotice("Saved.");
    } catch (err) { setError(err instanceof Error ? err.message : "Could not save."); }
    finally { setBusy(false); }
  }

  async function remove() {
    if (confirm !== kb.name) return;
    setBusy(true); setError("");
    try {
      await deleteKnowledgeBase(kb.id);
      router.push("/knowledge");
    } catch (err) { setError(err instanceof Error ? err.message : "Could not delete."); setBusy(false); }
  }

  return (
    <div className="kb-settings">
      {error && <p className="form-error" role="alert">{error}</p>}
      {notice && <p className="banner info" role="status">{notice}</p>}
      <form className="panel-box ab-new" onSubmit={(e) => void save(e)}>
        <div className="ab-field"><label htmlFor="kbs-name">Name</label>
          <input id="kbs-name" className="input-field" maxLength={200} value={name} disabled={!canEdit}
                 onChange={(e) => setName(e.target.value)} /></div>
        <div className="ab-field"><label htmlFor="kbs-desc">What it covers</label>
          <input id="kbs-desc" className="input-field" maxLength={2000} value={description} disabled={!canEdit}
                 onChange={(e) => setDescription(e.target.value)} /></div>
        <label className="ab-check"><input type="checkbox" checked={sensitive} disabled={!canEdit || lockedOn}
                                           onChange={(e) => setSensitive(e.target.checked)} />
          Holds sensitive data (patient or personal information): its agents must use an AI provider with a data agreement</label>
        {lockedOn && <p className="muted">Only a reviewer can turn this off.</p>}
        {canEdit && <div className="row-actions">
          <button type="submit" className="btn primary" disabled={busy || !changed || !name.trim()}>Save changes</button>
        </div>}
      </form>
      {canReview && (
        <section className="panel-box ab-new" aria-labelledby="kbs-delete">
          <h2 id="kbs-delete">Delete this knowledge base</h2>
          <p>Its pages, versions, documents and their stored files are removed for good. Agents that use it stop finding answers in it.</p>
          <div className="ab-field"><label htmlFor="kbs-confirm">Type <strong>{kb.name}</strong> to confirm</label>
            <input id="kbs-confirm" className="input-field" value={confirm} autoComplete="off"
                   onChange={(e) => setConfirm(e.target.value)} /></div>
          <div className="row-actions">
            <button type="button" className="btn danger" disabled={busy || confirm !== kb.name} onClick={() => void remove()}>
              <Trash2 size={16} aria-hidden /> Delete knowledge base</button>
          </div>
        </section>
      )}
    </div>
  );
}
