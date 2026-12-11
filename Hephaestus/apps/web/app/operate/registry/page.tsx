"use client";
/**
 * Operate > Agent registry - /operate/registry (PRD R-05)
 * One card per agent: what it is for, its skills, the models it uses and the data it reads or writes.
 * Published agents by default; "Include drafts" shows the rest. Private agents appear only to people who can see them.
 */
import { BookUser, Database, Hand, PenLine, Search, Workflow } from "lucide-react";
import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { EmptyState, ListSkeleton } from "@/components/feedback";
import StatusChip from "@/components/status-chip";
import { getRegistry, type AgentCard } from "@/lib/api";
import { cardStatus as statusOf, timeAgo } from "@/lib/format";
import { useSession } from "@/lib/session";

export default function RegistryPage() {
  const { workspace } = useSession();
  const ws = workspace!.id;
  const [cards, setCards] = useState<AgentCard[] | null>(null);
  const [drafts, setDrafts] = useState(false);
  const [query, setQuery] = useState("");
  const [tag, setTag] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    setCards(null); setError("");
    getRegistry(ws, drafts).then(setCards).catch((e) => { setError(e.message); setCards([]); });
  }, [ws, drafts]);

  const tags = useMemo(() => [...new Set((cards ?? []).flatMap((c) => c.tags))].sort(), [cards]);
  const shown = useMemo(() => {
    const q = query.trim().toLowerCase();
    return (cards ?? []).filter((c) => (!tag || c.tags.includes(tag)) && (!q || [c.name, c.purpose, c.description, ...c.tags,
      ...c.skills.map((s) => s.name), ...c.data_scope.map((d) => d.name), c.owner?.name ?? ""].join(" ").toLowerCase().includes(q)));
  }, [cards, query, tag]);

  return (
    <>
      <div className="reg-toolbar">
        <label className="reg-search">
          <Search size={18} aria-hidden />
          <input className="input-field" type="search" placeholder="Search agents, skills, data or owners" value={query}
                 onChange={(e) => setQuery(e.target.value)} aria-label="Search the registry" />
        </label>
        <label className="reg-toggle">
          <input type="checkbox" checked={drafts} onChange={(e) => setDrafts(e.target.checked)} /> Include drafts
        </label>
      </div>
      {tags.length > 0 && (
        <div className="chip-row" role="group" aria-label="Filter by tag">
          <button type="button" className={`chip${tag === "" ? " active" : ""}`} aria-pressed={tag === ""} onClick={() => setTag("")}>All</button>
          {tags.map((t) => (
            <button key={t} type="button" className={`chip${tag === t ? " active" : ""}`} aria-pressed={tag === t}
                    onClick={() => setTag(tag === t ? "" : t)}>{t}</button>
          ))}
        </div>
      )}
      {error && <p className="form-error" role="alert">{error}</p>}
      {cards === null && <ListSkeleton />}
      {cards !== null && shown.length === 0 && !error && (
        cards.length === 0
          ? <EmptyState icon={BookUser} title={drafts ? "No agents yet" : "No published agents yet"}
                        action={<Link className="btn primary" href="/build">Go to Build</Link>}>
              {drafts ? "Agents you build appear here with their card." : "An agent is listed here once it is published. Turn on “Include drafts” to see the rest."}
            </EmptyState>
          : <p className="muted">No agent matches that search.</p>
      )}
      {shown.length > 0 && (
        <ul className="reg-grid">
          {shown.map((c) => {
            const st = statusOf(c);
            const writes = c.data_scope.filter((d) => d.access === "write").length;
            return (
              <li key={c.id}>
                <Link href={`/operate/registry/${c.id}`} className="reg-card md-interactive">
                  <div className="reg-card-head">
                    <span className="reg-icon" aria-hidden><Workflow size={20} /></span>
                    <strong>{c.name}</strong>
                    <StatusChip tone={st.tone}>{st.label}</StatusChip>
                  </div>
                  <p className={c.purpose ? "reg-purpose" : "reg-purpose muted"}>
                    {c.purpose || c.description || "No purpose written yet."}
                  </p>
                  {c.skills.length > 0 && (
                    <div className="reg-chips">{c.skills.slice(0, 4).map((s) => <span key={s.name} className="reg-chip">{s.name}</span>)}
                      {c.skills.length > 4 && <span className="reg-chip more">+{c.skills.length - 4}</span>}</div>
                  )}
                  <dl className="reg-facts">
                    <div><dt><Database size={14} aria-hidden /> Data</dt>
                      <dd>{c.data_scope.length === 0 ? "None" : `${c.data_scope.length} source${c.data_scope.length === 1 ? "" : "s"}`}
                        {writes > 0 && <span className="reg-write"> · writes to {writes}</span>}</dd></div>
                    <div><dt><PenLine size={14} aria-hidden /> Inputs</dt><dd>{c.inputs.length ? c.inputs.join(", ") : "None"}</dd></div>
                    {c.human_approval && <div><dt><Hand size={14} aria-hidden /> Approval</dt><dd>A person approves before it acts</dd></div>}
                  </dl>
                  <div className="reg-foot">
                    <span>{c.owner ? c.owner.name : "No owner"}</span>
                    <span className="muted">{c.models.length ? [...new Set(c.models.map((m) => m.model))].join(", ") : "No AI model"}</span>
                    <span className="muted">Updated {timeAgo(c.updated_at)}</span>
                  </div>
                </Link>
              </li>
            );
          })}
        </ul>
      )}
    </>
  );
}
