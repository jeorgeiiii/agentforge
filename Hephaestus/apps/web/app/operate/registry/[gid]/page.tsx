"use client";
/**
 * Operate > Agent registry > one agent card - /operate/registry/[gid] (PRD R-05)
 * Left: what the owner wrote (purpose, skills, tags) - editable by people who can edit the agent.
 * Right: what the definition says (inputs, models, data and systems, saved keys, how it starts).
 */
import { ArrowLeft, Braces, Check, Database, Globe, Pencil, Plus, Trash2 } from "lucide-react";
import Link from "next/link";
import { use, useEffect, useState } from "react";
import { ListSkeleton } from "@/components/feedback";
import StatusChip from "@/components/status-chip";
import { getA2ACard, getAgentCard, saveAgentCard, type AgentCard, type CardSkill } from "@/lib/api";
import { cardStatus, timeAgo } from "@/lib/format";

export default function AgentCardPage({ params }: { params: Promise<{ gid: string }> }) {
  const { gid } = use(params);
  const [card, setCard] = useState<AgentCard | null>(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [editing, setEditing] = useState(false);

  useEffect(() => { getAgentCard(gid).then(setCard).catch((e) => setError(e.message)); }, [gid]);

  async function copyA2A() {
    try {
      const json = await getA2ACard(gid);
      await navigator.clipboard.writeText(JSON.stringify(json, null, 2));
      setNotice("A2A agent card copied.");
    } catch (e) { setError(e instanceof Error ? e.message : "Could not copy."); }
  }

  if (!card) return error ? <p className="form-error" role="alert">{error}</p> : <ListSkeleton />;
  const st = cardStatus(card);
  const canEdit = card.my_access === "edit" || card.my_access === "manage";

  return (
    <>
      <Link href="/operate/registry" className="reg-back"><ArrowLeft size={16} aria-hidden /> Agent registry</Link>
      <div className="page-head-row reg-detail-head">
        <div>
          <h2>{card.name}</h2>
          <p className="muted">
            <StatusChip tone={st.tone}>{st.label}</StatusChip>
            {card.owner ? <> Owner: <strong>{card.owner.name}</strong></> : " No owner"} · {card.visibility === "private" ? "Private" : "Whole workspace"} · Updated {timeAgo(card.updated_at)}
          </p>
        </div>
        <div className="row-actions">
          <button type="button" className="btn" onClick={() => void copyA2A()} title="The card in the agent-to-agent (A2A) format">
            <Braces size={16} aria-hidden /> Copy A2A card</button>
          {canEdit && <Link className="btn" href={`/editor/${card.id}`}>Open in editor</Link>}
          {canEdit && !editing && <button type="button" className="btn primary" onClick={() => setEditing(true)}>
            <Pencil size={16} aria-hidden /> Edit card</button>}
        </div>
      </div>
      {error && <p className="form-error" role="alert">{error}</p>}
      {notice && <p className="ge-ok" role="status">{notice}</p>}
      {card.status === "draft" && <p className="banner info">This agent is not published, so the card describes the latest draft.</p>}

      <div className="reg-detail">
        <section className="panel-box stack">
          {editing
            ? <CardForm card={card} onCancel={() => setEditing(false)}
                        onSaved={(saved) => { setCard(saved); setEditing(false); setNotice("Card saved."); }} />
            : <>
                <h3>Purpose</h3>
                <p className={card.purpose ? "" : "muted"}>{card.purpose || card.description ||
                  (canEdit ? "No purpose yet. Say in a sentence or two what this agent does and for whom." : "No purpose written yet.")}</p>
                <h3>Skills</h3>
                {card.skills.length
                  ? <ul className="reg-skill-list">{card.skills.map((s) => <li key={s.name}><strong>{s.name}</strong>{s.description && <span>{s.description}</span>}</li>)}</ul>
                  : <p className="muted">No skills listed.</p>}
                {card.tags.length > 0 && <div className="reg-chips">{card.tags.map((t) => <span key={t} className="reg-chip">{t}</span>)}</div>}
              </>}
        </section>

        <section className="panel-box stack">
          <h3>Data and systems</h3>
          {card.data_scope.length === 0 ? <p className="muted">It does not read or write any database or outside system.</p> : (
            <ul className="reg-scope">
              {card.data_scope.map((d) => (
                <li key={`${d.kind}-${d.name}`}>
                  {d.kind === "database" ? <Database size={16} aria-hidden /> : <Globe size={16} aria-hidden />}
                  <span className="reg-scope-name">{d.name}{d.tables && d.tables.length > 0 && <span className="muted"> · {d.tables.join(", ")}</span>}</span>
                  <StatusChip tone={d.access === "write" ? "warn" : "neutral"}>{d.access === "write" ? "Reads and writes" : "Reads"}</StatusChip>
                </li>
              ))}
            </ul>
          )}
          {card.saved_keys.length > 0 && <p className="muted">Saved keys: {card.saved_keys.map((k) => k.name).join(", ")}</p>}

          <h3>Inputs</h3>
          {card.inputs.length ? <div className="reg-chips">{card.inputs.map((i) => <code key={i} className="reg-chip mono">{i}</code>)}</div>
                              : <p className="muted">It needs no input.</p>}
          <h3>AI models</h3>
          {card.models.length ? <ul className="reg-plain">{card.models.map((m, i) => <li key={i}>{m.block}: <strong>{m.model}</strong></li>)}</ul>
                              : <p className="muted">It uses no AI model.</p>}
          <h3>How it starts</h3>
          <p>{card.triggers.join(", ")}{card.listening ? " · listening now" : ""}
            {card.human_approval && <><br /><Check size={14} aria-hidden /> A person approves before it acts.</>}</p>
          <p className="muted">{card.blocks} blocks</p>
        </section>
      </div>
    </>
  );
}

function CardForm({ card, onCancel, onSaved }: { card: AgentCard; onCancel: () => void; onSaved: (c: AgentCard) => void }) {
  const [purpose, setPurpose] = useState(card.purpose || card.description || "");
  const [skills, setSkills] = useState<CardSkill[]>(card.skills.length ? card.skills : [{ name: "", description: "" }]);
  const [tags, setTags] = useState(card.tags.join(", "));
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function save(e: React.FormEvent) {
    e.preventDefault(); setBusy(true); setError("");
    try {
      onSaved(await saveAgentCard(card.id, {
        purpose, skills: skills.filter((s) => s.name.trim()), tags: tags.split(",").map((t) => t.trim()).filter(Boolean),
      }));
    } catch (err) { setError(err instanceof Error ? err.message : "Could not save."); }
    finally { setBusy(false); }
  }
  const setSkill = (i: number, patch: Partial<CardSkill>) => setSkills((all) => all.map((s, j) => j === i ? { ...s, ...patch } : s));

  return (
    <form className="stack" onSubmit={(e) => void save(e)}>
      {error && <p className="form-error" role="alert">{error}</p>}
      <label className="stack-tight"><strong>Purpose</strong>
        <textarea className="input-field" rows={3} maxLength={600} value={purpose} onChange={(e) => setPurpose(e.target.value)}
                  placeholder="Books new patients, checks their insurance and tells the front desk what is missing." />
      </label>
      <fieldset className="reg-skill-edit">
        <legend><strong>Skills</strong> <span className="muted">what someone can ask it to do</span></legend>
        {skills.map((s, i) => (
          <div key={i} className="reg-skill-row">
            <input className="input-field" placeholder="Skill name" value={s.name} maxLength={80} aria-label={`Skill ${i + 1} name`}
                   onChange={(e) => setSkill(i, { name: e.target.value })} />
            <input className="input-field" placeholder="One line on what it does" value={s.description} maxLength={300}
                   aria-label={`Skill ${i + 1} description`} onChange={(e) => setSkill(i, { description: e.target.value })} />
            <button type="button" className="btn small" aria-label={`Remove skill ${i + 1}`}
                    onClick={() => setSkills((all) => all.filter((_, j) => j !== i))}><Trash2 size={14} aria-hidden /></button>
          </div>
        ))}
        {skills.length < 12 && <button type="button" className="btn small" onClick={() => setSkills((all) => [...all, { name: "", description: "" }])}>
          <Plus size={14} aria-hidden /> Add a skill</button>}
      </fieldset>
      <label className="stack-tight"><strong>Tags</strong>
        <input className="input-field" value={tags} onChange={(e) => setTags(e.target.value)} placeholder="front desk, billing" />
      </label>
      <div className="row-actions">
        <button type="button" className="btn" onClick={onCancel}>Cancel</button>
        <button type="submit" className="btn primary" disabled={busy}>{busy ? "Saving…" : "Save card"}</button>
      </div>
    </form>
  );
}
