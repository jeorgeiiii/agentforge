"use client";
/**
 * Share dialog (PRD V-01 to V-08): who owns the agent, who can open it, and at what access.
 * Only the owner (or a super admin) can change anything; everyone else sees who has access.
 */
import { X } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import {
  getAppSharing, getSharing, listMembers, saveAppSharing, saveSharing, transferAgent, transferApp,
  type Member, type Sharing, type Visibility,
} from "@/lib/api";

const API = {
  agent: { load: getSharing, save: saveSharing, transfer: transferAgent, noun: "agent" },
  app: { load: getAppSharing, save: saveAppSharing, transfer: transferApp, noun: "app" },
};

type Share = { user_id: number; access: "view" | "edit" };

export default function ShareDialog({ graphId, onClose, kind = "agent" }: { graphId: string | number; onClose: () => void; kind?: "agent" | "app" }) {
  const api = API[kind];
  const [sharing, setSharing] = useState<Sharing | null>(null);
  const [members, setMembers] = useState<Member[]>([]);
  const [visibility, setVisibility] = useState<Visibility>("workspace");
  const [shares, setShares] = useState<Share[]>([]);
  const [adding, setAdding] = useState("");
  const [newOwner, setNewOwner] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const dialog = useRef<HTMLDivElement>(null);

  function load() {
    api.load(graphId).then((s) => {
      setSharing(s); setVisibility(s.visibility);
      setShares(s.shares.map((p) => ({ user_id: p.id, access: p.access })));
      if (s.workspace_id) listMembers(s.workspace_id).then(setMembers).catch(() => setMembers([]));
    }).catch((e) => setError(e.message));
  }
  useEffect(load, [graphId]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") onClose(); };
    document.addEventListener("keydown", onKey);
    dialog.current?.focus();
    return () => document.removeEventListener("keydown", onKey);
  }, [onClose]);

  const canManage = sharing?.my_access === "manage";
  const byId = useMemo(() => new Map(members.map((m) => [m.user_id, m])), [members]);
  const ownerId = sharing?.owner?.id;
  const addable = members.filter((m) => m.user_id !== ownerId && !shares.some((s) => s.user_id === m.user_id)
                                        && m.role !== "executive");
  const dirty = sharing !== null && (visibility !== sharing.visibility ||
    JSON.stringify([...shares].sort((a, b) => a.user_id - b.user_id)) !==
    JSON.stringify(sharing.shares.map((p) => ({ user_id: p.id, access: p.access })).sort((a, b) => a.user_id - b.user_id)));

  async function save() {
    setBusy(true); setError("");
    try { await api.save(graphId, visibility, shares); onClose(); }
    catch (e) { setError(e instanceof Error ? e.message : "Could not save."); }
    finally { setBusy(false); }
  }

  async function transfer() {
    const person = byId.get(Number(newOwner));
    if (!person || !window.confirm(`Make ${person.name || person.email} the owner? You keep edit access.`)) return;
    setBusy(true); setError("");
    try { await api.transfer(graphId, person.user_id); setNewOwner(""); load(); }
    catch (e) { setError(e instanceof Error ? e.message : "Could not hand over."); }
    finally { setBusy(false); }
  }

  const name = (id: number) => byId.get(id)?.name || byId.get(id)?.email || sharing?.shares.find((p) => p.id === id)?.email || `User ${id}`;
  const email = (id: number) => byId.get(id)?.email || sharing?.shares.find((p) => p.id === id)?.email || "";

  return (
    <div className="share-scrim" onMouseDown={(e) => { if (e.target === e.currentTarget) onClose(); }}>
      <div className="share-dialog" role="dialog" aria-modal="true" aria-labelledby="share-title" tabIndex={-1} ref={dialog}>
        <div className="page-head-row" style={{ margin: 0 }}>
          <h2 id="share-title">Share this {api.noun}</h2>
          <button type="button" className="btn small" onClick={onClose} aria-label="Close"><X size={16} aria-hidden /></button>
        </div>
        {sharing && <p className="share-sub">Owner: <strong>{sharing.owner ? (sharing.owner.name || sharing.owner.email) : "Nobody yet"}</strong></p>}
        {error && <p className="form-error" role="alert">{error}</p>}
        {!sharing && !error && <p className="muted">Loading…</p>}

        {sharing && (
          <>
            <fieldset className="share-options" disabled={!canManage}>
              <legend className="sr-only">Who can open it</legend>
              <label className="share-option">
                <input type="radio" name="visibility" checked={visibility === "private"} onChange={() => setVisibility("private")} />
                <div><strong>Only people I add</strong><span>Private to you, plus anyone listed below. Workspace owners can still see it in Fleet.</span></div>
              </label>
              <label className="share-option">
                <input type="radio" name="visibility" checked={visibility === "workspace"} onChange={() => setVisibility("workspace")} />
                <div><strong>Everyone in the workspace</strong><span>Editors can change it and viewers can look, as their role allows.</span></div>
              </label>
            </fieldset>

            <div className="share-people">
              <h3 className="nav-section-title" style={{ margin: 0 }}>People with access</h3>
              {sharing.owner && (
                <div className="share-person">
                  <span className="share-avatar" aria-hidden>{(sharing.owner.name || sharing.owner.email).charAt(0).toUpperCase()}</span>
                  <div className="who"><strong>{sharing.owner.name || sharing.owner.email}</strong><span>{sharing.owner.email}</span></div>
                  <span className="muted">Owner</span>
                </div>
              )}
              {shares.map((s) => (
                <div key={s.user_id} className="share-person">
                  <span className="share-avatar" aria-hidden>{name(s.user_id).charAt(0).toUpperCase()}</span>
                  <div className="who"><strong>{name(s.user_id)}</strong><span>{email(s.user_id)}</span></div>
                  <select className="input-field compact" value={s.access} disabled={!canManage} aria-label={`Access for ${name(s.user_id)}`}
                          onChange={(e) => setShares((all) => all.map((x) => x.user_id === s.user_id ? { ...x, access: e.target.value as Share["access"] } : x))}>
                    <option value="view">Can view</option>
                    <option value="edit">Can edit</option>
                  </select>
                  {canManage && <button type="button" className="btn small" aria-label={`Remove ${name(s.user_id)}`}
                                        onClick={() => setShares((all) => all.filter((x) => x.user_id !== s.user_id))}><X size={14} aria-hidden /></button>}
                </div>
              ))}
              {shares.length === 0 && <p className="muted" style={{ margin: 0 }}>Nobody else has been added.</p>}
            </div>

            {canManage && addable.length > 0 && (
              <div className="share-add">
                <select className="input-field compact" value={adding} onChange={(e) => setAdding(e.target.value)} aria-label="Add a person">
                  <option value="">Add a person…</option>
                  {addable.map((m) => <option key={m.user_id} value={m.user_id}>{m.name || m.email} ({m.role})</option>)}
                </select>
                <button type="button" className="btn" disabled={!adding}
                        onClick={() => { setShares((all) => [...all, { user_id: Number(adding), access: "view" }]); setAdding(""); }}>Add</button>
              </div>
            )}

            {canManage && members.some((m) => m.user_id !== ownerId && m.role !== "viewer" && m.role !== "executive") && (
              <details>
                <summary className="muted">Hand over ownership</summary>
                <div className="share-add" style={{ marginTop: 8 }}>
                  <select className="input-field compact" value={newOwner} onChange={(e) => setNewOwner(e.target.value)} aria-label="New owner">
                    <option value="">Choose the new owner…</option>
                    {members.filter((m) => m.user_id !== ownerId && m.role !== "viewer" && m.role !== "executive")
                      .map((m) => <option key={m.user_id} value={m.user_id}>{m.name || m.email}</option>)}
                  </select>
                  <button type="button" className="btn" disabled={!newOwner || busy} onClick={() => void transfer()}>Hand over</button>
                </div>
              </details>
            )}

            {!canManage && <p className="muted" style={{ margin: 0 }}>Only the owner can change who has access.</p>}
            <div className="share-footer">
              <button type="button" className="btn" onClick={onClose}>{canManage ? "Cancel" : "Close"}</button>
              {canManage && <button type="button" className="btn primary" disabled={!dirty || busy} onClick={() => void save()}>
                {busy ? "Saving…" : "Save"}</button>}
            </div>
          </>
        )}
      </div>
    </div>
  );
}
