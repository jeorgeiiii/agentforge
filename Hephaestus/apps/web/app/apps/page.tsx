"use client";
/**
 * Apps (App builder) - /apps
 * The apps in this workspace: open the live app, or edit the draft. Builders can create a new one.
 */
import { AppWindow, ExternalLink, Pencil, Plus } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { EmptyState, ListSkeleton } from "@/components/feedback";
import StatusChip from "@/components/status-chip";
import { createApp, listApps, type HApp } from "@/lib/api";
import { timeAgo } from "@/lib/format";
import { usePermissions } from "@/lib/permissions";
import { useSession } from "@/lib/session";

const slugify = (name: string) => name.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 60);

export default function AppsPage() {
  const router = useRouter();
  const { status, workspace } = useSession();
  const { can } = usePermissions();
  const [apps, setApps] = useState<HApp[] | null>(null);
  const [error, setError] = useState("");
  const [creating, setCreating] = useState(false);
  const [name, setName] = useState("");
  const [slug, setSlug] = useState("");
  const [slugTouched, setSlugTouched] = useState(false);
  const [template, setTemplate] = useState<"blank" | "command_center">("blank");

  useEffect(() => {
    if (status === "signed-out") router.replace("/login?next=/apps");
    if (!workspace) return;
    listApps(workspace.id).then(setApps).catch((e) => { setError(e.message); setApps([]); });
  }, [status, workspace, router]);

  async function create(e: React.FormEvent) {
    e.preventDefault();
    if (!workspace) return;
    setError("");
    try {
      const app = await createApp(workspace.id, name.trim(), slug, template);
      router.push(`/apps/${app.id}/edit`);
    } catch (err) { setError(err instanceof Error ? err.message : "Could not create the app."); }
  }

  const canBuild = can("apps.apps.build");
  return (
    <main className="container">
      <div className="page-head-row">
        <header className="page-title">
          <h1>Apps</h1>
          <p>The screens people work in, built from blocks, with your data and agents inside.</p>
        </header>
        {canBuild && !creating && <button className="btn primary" onClick={() => setCreating(true)}><Plus size={16} aria-hidden /> New app</button>}
      </div>
      {error && <p className="form-error" role="alert">{error}</p>}

      {creating && (
        <form className="panel-box ab-new" onSubmit={(e) => void create(e)}>
          <div className="ab-field"><label htmlFor="app-name">Name</label>
            <input id="app-name" className="input-field" autoFocus value={name} maxLength={200} placeholder="Front desk"
                   onChange={(e) => { setName(e.target.value); if (!slugTouched) setSlug(slugify(e.target.value)); }} /></div>
          <div className="ab-field"><label htmlFor="app-slug">Web address</label>
            <div className="ab-slug"><span className="muted">/a/</span>
              <input id="app-slug" className="input-field" value={slug} maxLength={60}
                     onChange={(e) => { setSlugTouched(true); setSlug(e.target.value.toLowerCase()); }} /></div></div>
          <div className="ab-field"><label htmlFor="app-template">Start from</label>
            <select id="app-template" className="input-field" value={template}
                    onChange={(e) => setTemplate(e.target.value as "blank" | "command_center")}>
              <option value="blank">An empty page</option>
              <option value="command_center">Command center - briefing, my approvals and tasks, key business objects, chat</option>
            </select>
            {template === "command_center" && <small className="muted">For any role: a physician, a finance head, a sales
              lead … The objects shown are the ones marked critical / high on the Ontology page. Pick the briefing
              workflow and the chat agent in the blocks&apos; settings, then publish.</small>}</div>
          <div className="row-actions">
            <button type="button" className="btn" onClick={() => setCreating(false)}>Cancel</button>
            <button type="submit" className="btn primary" disabled={!name.trim() || slug.length < 2}>Create app</button>
          </div>
        </form>
      )}

      {apps === null && <ListSkeleton />}
      {apps?.length === 0 && !creating && (
        <EmptyState icon={AppWindow} title="No apps yet"
          action={canBuild ? <button className="btn primary" onClick={() => setCreating(true)}>New app</button> : undefined}>
          An app is a set of pages people work in: today&apos;s appointments, open tasks, the numbers that matter.
        </EmptyState>
      )}
      {apps && apps.length > 0 && (
        <div className="rows">
          {apps.map((a) => {
            const canEdit = a.my_access === "edit" || a.my_access === "manage";
            return (
              <div key={a.id} className="row">
                <span className="row-icon" aria-hidden="true"><AppWindow size={20} /></span>
                <div className="row-main">
                  <strong>{a.name}</strong>
                  <span className="row-sub">
                    <StatusChip tone={a.published_version ? "good" : "neutral"}>{a.published_version ? `Live · v${a.published_version}` : "Draft"}</StatusChip>
                    /a/{a.slug} · {a.owner ? `Owner: ${a.owner.name} · ` : ""}Updated {timeAgo(a.updated_at)}
                  </span>
                </div>
                <div className="row-actions">
                  {a.published_version && <Link className="btn" href={`/a/${a.slug}`}><ExternalLink size={16} aria-hidden /> Open</Link>}
                  {canEdit && <Link className="btn primary" href={`/apps/${a.id}/edit`}><Pencil size={16} aria-hidden /> Edit</Link>}
                </div>
              </div>
            );
          })}
        </div>
      )}
    </main>
  );
}
