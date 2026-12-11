"use client";
/**
 * Build > Ontology - /ontology (spec part 3, slice 3a)
 * The workspace's business model: object types (patient, appointment, referral …), their properties, the links between
 * them and where each lives in the workspace's databases and stores. Edited as a draft; agents use what is published.
 */
import { Download, History, Plus, Search, Trash2 } from "lucide-react";
import { useCallback, useEffect, useMemo, useState } from "react";
import { ListSkeleton, SignInPrompt } from "@/components/feedback";
import StatusChip from "@/components/status-chip";
import {
  ApiError, getDataSourceSchema, getOntology, listDataSources, ontologyExportUrl, ontologyVersions, publishOntology,
  rollbackOntology, saveOntology, tryOntology,
  type DataSource, type DataTable, type ObjectResult, type OntologyDefinition, type OntologyLink, type OntologyMapping,
  type OntologyActionDef, type OntologyPropertyType, type OntologyType, type OntologyVersion, type OntologyView,
} from "@/lib/api";
import { usePermissions } from "@/lib/permissions";
import { useSession } from "@/lib/session";
import { ResultView } from "../run-view";
import Explore from "@/components/ontology/explore";
import Discover from "@/components/ontology/discover";
import Tests from "@/components/ontology/tests";

const PROPERTY_TYPES: OntologyPropertyType[] = ["text", "number", "date", "datetime", "boolean", "id"];
const MASKS = ["", "hide", "initials", "last4", "year", "age", "redact"];
const PRIORITIES = ["critical", "high", "normal", "low"] as const;   // auto tests weight by it
const NAME = /^[a-z][a-z0-9_]{0,62}$/;
const toName = (text: string) => text.toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_+|_+$/g, "").replace(/^(\d)/, "t_$1").slice(0, 63);

export default function OntologyPage() {
  const { status, workspace } = useSession();
  const { can } = usePermissions();
  const ws = workspace?.id ?? null;
  const canEdit = can("build.ontology.edit");
  const canTry = can("build.data.write");
  const canExplore = can("build.data.view");
  const [tab, setTab] = useState<"model" | "explore" | "discover" | "tests">("model");
  const [view, setView] = useState<OntologyView | null>(null);
  const [draft, setDraft] = useState<OntologyDefinition | null>(null);
  const [selected, setSelected] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const [sources, setSources] = useState<DataSource[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [versions, setVersions] = useState<OntologyVersion[] | null>(null);
  const [conflict, setConflict] = useState(false);

  const load = useCallback(() => {
    if (ws === null) return;
    getOntology(ws).then((v) => { setView(v); setDraft(v.draft); setSelected((s) => s ?? Object.keys(v.draft.types).sort()[0] ?? null); })
      .catch((e) => setError(e instanceof Error ? e.message : "Could not load the ontology."));
    listDataSources(ws).then(setSources).catch(() => setSources([]));
  }, [ws]);
  useEffect(() => { if (status === "signed-in") load(); }, [status, load]);

  const dirty = !!view && !!draft && JSON.stringify(view.draft) !== JSON.stringify(draft);
  useEffect(() => {
    if (!dirty) return;
    const warn = (e: BeforeUnloadEvent) => { e.preventDefault(); };
    // in-app links don't fire beforeunload: ask before following one
    const guard = (e: MouseEvent) => {
      const link = (e.target as HTMLElement | null)?.closest?.("a[href]") as HTMLAnchorElement | null;
      if (!link || link.target === "_blank" || link.hasAttribute("download")) return;
      const url = new URL(link.href, window.location.href);
      if (url.origin !== window.location.origin || url.pathname === window.location.pathname) return;
      if (!window.confirm("You have unsaved changes to the ontology. Leave without saving?")) { e.preventDefault(); e.stopPropagation(); }
    };
    window.addEventListener("beforeunload", warn);
    document.addEventListener("click", guard, true);
    return () => { window.removeEventListener("beforeunload", warn); document.removeEventListener("click", guard, true); };
  }, [dirty]);

  if (status === "signed-out") return <SignInPrompt what="The ontology belongs to a workspace, so sign in to see it." />;
  if (!view || !draft || ws === null) return <main className="container">{error ? <p className="form-error" role="alert">{error}</p> : <ListSkeleton />}</main>;

  const typeNames = Object.keys(draft.types).sort().filter((n) => !search || n.includes(search.toLowerCase())
    || draft.types[n].label.toLowerCase().includes(search.toLowerCase()));
  const current = selected ? draft.types[selected] : null;

  function change(next: OntologyDefinition) { setDraft(next); setNotice(""); }
  function updateType(name: string, patch: Partial<OntologyType>) {
    change({ ...draft!, types: { ...draft!.types, [name]: { ...draft!.types[name], ...patch } } });
  }
  async function save(base = view!.updated_at) {
    setBusy(true); setError(""); setNotice(""); setConflict(false);
    try { const v = await saveOntology(ws!, draft!, base); setView(v); setDraft(v.draft); setNotice("Draft saved. Agents still use the published version until you publish."); }
    catch (e) {
      if (e instanceof ApiError && e.status === 409) setConflict(true);  // keep the edits; let the person choose
      setError(e instanceof Error ? e.message : "Could not save.");
    }
    finally { setBusy(false); }
  }
  async function keepMine() {  // save these edits over the other person's draft (the published version is unaffected)
    try { const fresh = await getOntology(ws!); await save(fresh.updated_at); }
    catch (e) { setError(e instanceof Error ? e.message : "Could not save."); }
  }
  function loadTheirs() { setConflict(false); setError(""); setView(null); setDraft(null); load(); }
  async function publish() {
    setBusy(true); setError(""); setNotice("");
    try { const v = await publishOntology(ws!, view!.updated_at); setView(v); setDraft(v.draft); setVersions(null); setNotice(`Published version ${v.published_version}. Agents and the data dictionaries now use it.`); }
    catch (e) { setError(e instanceof Error ? e.message : "Could not publish."); }
    finally { setBusy(false); }
  }
  async function rollback(version: number) {
    if (!window.confirm(`Publish version ${version} again? Your current draft is replaced by it.`)) return;
    setBusy(true); setError("");
    try { const v = await rollbackOntology(ws!, version); setView(v); setDraft(v.draft); setVersions(await ontologyVersions(ws!)); setNotice(`Version ${version} is live again (as version ${v.published_version}).`); }
    catch (e) { setError(e instanceof Error ? e.message : "Could not roll back."); }
    finally { setBusy(false); }
  }
  function addType() {
    const label = window.prompt("Name of the new object type (e.g. Insurance plan)");
    if (!label) return;
    const name = toName(label);
    if (!NAME.test(name) || draft!.types[name]) { setError(`Can't use '${name}': it is taken or not a valid name.`); return; }
    change({ ...draft!, types: { ...draft!.types, [name]: { label, key: "id", properties: { id: { type: "id" } }, mappings: [] } } });
    setSelected(name);
  }
  function removeType(name: string) {
    if (!window.confirm(`Remove '${name}' and its links from the draft?`)) return;
    const types = { ...draft!.types };
    delete types[name];
    change({ types, links: draft!.links.filter((l) => l.from !== name && l.to !== name) });
    setSelected(Object.keys(types).sort()[0] ?? null);
  }

  return (
    <main className="container wide on-page">
      <div className="page-head-row">
        <header className="page-title">
          <h1>Ontology</h1>
          <p>Your business, defined once: what a patient, an appointment or a referral is, how they connect, and where each
            lives. Agents ask for them by name instead of writing SQL.</p>
        </header>
        <div className="row-actions">
          <a className="btn" href={ontologyExportUrl(ws)} download><Download size={16} aria-hidden /> Export OKF</a>
          <button type="button" className="btn" onClick={() => void ontologyVersions(ws).then(setVersions)
            .catch((e) => setError(e instanceof Error ? e.message : "Could not load the versions."))}><History size={16} aria-hidden /> Versions</button>
          {canEdit && <button type="button" className="btn" disabled={busy || !dirty} onClick={() => void save()}>Save draft</button>}
          {canEdit && <button type="button" className="btn primary" disabled={busy || dirty || !view.draft_changed}
                              title={dirty ? "Save the draft first" : undefined} onClick={() => void publish()}>Publish</button>}
        </div>
      </div>
      <p className="muted on-status">
        {view.published_version ? `Published version ${view.published_version}` : "Not published yet"}
        {dirty ? " · unsaved changes" : view.draft_changed ? " · the saved draft differs from what agents use" : ""}
      </p>
      {error && <p className="form-error" role="alert">{error}</p>}
      {conflict && <div className="row-actions">
        <button type="button" className="btn" onClick={loadTheirs}>Load their draft (drops your edits)</button>
        <button type="button" className="btn primary" onClick={() => void keepMine()}>Keep mine (replaces their draft)</button>
      </div>}
      {notice && <p className="banner info" role="status">{notice}</p>}
      {(canExplore || canEdit) && (
        <div className="chip-row" role="tablist" aria-label="Ontology">
          {([["model", "Model", true], ["explore", "Explore", canExplore], ["discover", "Discover from a database", canEdit], ["tests", "Tests", true]] as const)
            .filter(([, , shown]) => shown).map(([t, label]) => (
            <button key={t} type="button" role="tab" aria-selected={tab === t} className={`chip${tab === t ? " active" : ""}`}
                    onClick={() => setTab(t)}>{label}</button>
          ))}
        </div>
      )}
      {tab === "tests"
        ? <Tests ws={ws} canEdit={canEdit} />
        : tab === "discover" && canEdit
        ? <Discover ws={ws} sources={sources} draft={draft} onAdd={(types, links) => {
            change({ types: { ...draft.types, ...types }, links: [...draft.links, ...links] });
            setSelected(Object.keys(types).sort()[0] ?? selected);
            setTab("model");
            setNotice(`Added ${Object.keys(types).length} object type${Object.keys(types).length === 1 ? "" : "s"} and `
              + `${links.length} link${links.length === 1 ? "" : "s"} to the draft. Check them, then Save draft and Publish.`);
          }} />
        : tab === "explore" && canExplore
        ? <Explore ws={ws} published={view.published} canSync={canEdit} />
        : <>
      {view.warnings.length > 0 && <ul className="dd-warnings">{view.warnings.slice(0, 8).map((w) => <li key={w}>⚠ {w}</li>)}
        {view.warnings.length > 8 && <li>… and {view.warnings.length - 8} more</li>}</ul>}
      {versions && (
        <section className="panel-box on-versions" aria-label="Versions">
          <ul>{versions.map((v) => (
            <li key={v.version}><strong>Version {v.version}</strong> {v.live && <StatusChip tone="good">Live</StatusChip>}
              <span className="muted">{v.note} · {v.types} types · {new Date(v.created_at).toLocaleString()}</span>
              {canEdit && !v.live && <button type="button" className="btn small" disabled={busy} onClick={() => void rollback(v.version)}>Roll back</button>}</li>
          ))}</ul>
        </section>
      )}
      <div className="on-layout">
        <aside className="on-list" aria-label="Object types">
          <label className="on-search"><Search size={16} aria-hidden />
            <input className="input-field" value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Find a type" aria-label="Find a type" /></label>
          {canEdit && <button type="button" className="btn" onClick={addType}><Plus size={16} aria-hidden /> New object type</button>}
          <ul>
            {typeNames.map((name) => (
              <li key={name}><button type="button" className={`on-item${name === selected ? " active" : ""}`} onClick={() => setSelected(name)}>
                <strong>{draft.types[name].label}</strong>
                <span className="muted help-small">{name} · {draft.types[name].mappings.length ? `in ${draft.types[name].mappings.length} database${draft.types[name].mappings.length > 1 ? "s" : ""}` : "not mapped"}</span>
              </button></li>
            ))}
          </ul>
        </aside>
        <section className="on-editor">
          {current && selected
            ? <TypeEditor key={selected} name={selected} type={current} draft={draft} sources={sources} canEdit={canEdit}
                          onChange={(patch) => updateType(selected, patch)} onLinks={(links) => change({ ...draft, links })}
                          onRemoveProperty={(prop, patch) => change({ types: { ...draft.types, [selected]: { ...draft.types[selected], ...patch } },
                            links: draft.links.filter((l) => !(l.from === selected && l.via === prop)) })}
                          onRemove={() => removeType(selected)} />
            : <p className="muted">Choose an object type.</p>}
          {current && selected && canTry && <TryIt ws={ws} name={selected} type={view.published?.types[selected] ?? null} />}
        </section>
      </div>
      </>}
    </main>
  );
}

function TypeEditor({ name, type, draft, sources, canEdit, onChange, onLinks, onRemoveProperty, onRemove }: {
  name: string; type: OntologyType; draft: OntologyDefinition; sources: DataSource[]; canEdit: boolean;
  onChange: (patch: Partial<OntologyType>) => void; onLinks: (links: OntologyLink[]) => void;
  onRemoveProperty: (prop: string, patch: Partial<OntologyType>) => void; onRemove: () => void;
}) {
  const props = Object.entries(type.properties);
  const [newProp, setNewProp] = useState("");
  function setProp(prop: string, patch: Record<string, unknown>) {
    const next = { ...type.properties[prop], ...patch } as Record<string, unknown>;
    for (const k of Object.keys(next)) if (next[k] === "" || next[k] === false) delete next[k];
    onChange({ properties: { ...type.properties, [prop]: next as OntologyType["properties"][string] } });
  }
  function removeProp(prop: string) {
    const properties = { ...type.properties };
    delete properties[prop];
    // links through this property go too, so the draft stays publishable
    onRemoveProperty(prop, { properties, key: type.key === prop ? undefined : type.key,
                mappings: type.mappings.map((m) => { const columns = { ...m.columns }; delete columns[prop]; return { ...m, columns }; }) });
  }
  function addProp() {
    const prop = toName(newProp);
    if (!NAME.test(prop) || type.properties[prop]) return;
    onChange({ properties: { ...type.properties, [prop]: { type: "text" } } });
    setNewProp("");
  }
  const links = draft.links.filter((l) => l.from === name || l.to === name);
  const [linkVia, setLinkVia] = useState("");
  const [linkTo, setLinkTo] = useState("");
  function addLink() {
    if (!linkVia || !linkTo) return;
    const linkName = `${name}_${linkVia}`.slice(0, 63);
    if (draft.links.some((l) => l.name === linkName)) return;
    onLinks([...draft.links, { name: linkName, from: name, to: linkTo, via: linkVia }]);
    setLinkVia(""); setLinkTo("");
  }
  return (
    <div className="stack">
      <div className="on-type-head">
        <div className="ab-field"><label htmlFor="on-label">Label</label>
          <input id="on-label" className="input-field" value={type.label} disabled={!canEdit} maxLength={200} onChange={(e) => onChange({ label: e.target.value })} /></div>
        <div className="ab-field"><label htmlFor="on-key">Key (identifies one)</label>
          <select id="on-key" className="input-field" value={type.key ?? ""} disabled={!canEdit} onChange={(e) => onChange({ key: e.target.value || undefined })}>
            <option value="">Choose…</option>{props.map(([p]) => <option key={p} value={p}>{p}</option>)}
          </select></div>
      </div>
      <div className="ab-field"><label htmlFor="on-desc">What it is (agents read this)</label>
        <textarea id="on-desc" className="input-field" rows={2} value={type.description ?? ""} disabled={!canEdit} maxLength={2000}
                  onChange={(e) => onChange({ description: e.target.value || undefined })} /></div>
      <div className="ab-field"><label htmlFor="on-priority">How important (auto tests check important items more)</label>
        <select id="on-priority" className="input-field" value={type.priority ?? "normal"} disabled={!canEdit}
                onChange={(e) => onChange({ priority: e.target.value === "normal" ? undefined : e.target.value as OntologyType["priority"] })}>
          {PRIORITIES.map((p) => <option key={p} value={p}>{p}</option>)}</select></div>

      <h3 className="cd-h3">Properties</h3>
      <div className="table-card"><table className="data-table on-props">
        <thead><tr><th scope="col">Name</th><th scope="col">Type</th><th scope="col">Sensitive</th><th scope="col">Mask</th><th scope="col">Priority</th><th scope="col"><span className="sr-only">Remove</span></th></tr></thead>
        <tbody>{props.map(([p, info]) => (
          <tr key={p}>
            <th scope="row"><code>{p}</code>{p === type.key && <span className="muted help-small"> key</span>}</th>
            <td><select className="input-field" value={info.type} disabled={!canEdit} aria-label={`${p} type`} onChange={(e) => setProp(p, { type: e.target.value })}>
              {PROPERTY_TYPES.map((t) => <option key={t}>{t}</option>)}</select></td>
            <td><input type="checkbox" checked={!!info.sensitive} disabled={!canEdit} aria-label={`${p} is sensitive`} onChange={(e) => setProp(p, { sensitive: e.target.checked })} /></td>
            <td><select className="input-field" value={info.mask ?? ""} disabled={!canEdit} aria-label={`${p} mask`} onChange={(e) => setProp(p, { mask: e.target.value })}>
              {MASKS.map((m) => <option key={m} value={m}>{m || "none"}</option>)}</select></td>
            <td><select className="input-field" value={info.priority ?? "normal"} disabled={!canEdit} aria-label={`${p} priority`}
                        onChange={(e) => setProp(p, { priority: e.target.value === "normal" ? undefined : e.target.value })}>
              {PRIORITIES.map((x) => <option key={x} value={x}>{x}</option>)}</select></td>
            <td className="actions">{canEdit && <button type="button" className="btn small" aria-label={`Remove ${p}`} onClick={() => removeProp(p)}><Trash2 size={14} aria-hidden /></button>}</td>
          </tr>
        ))}</tbody>
      </table></div>
      {canEdit && <div className="row-actions">
        <input className="input-field" value={newProp} placeholder="new property, e.g. insurance_plan" aria-label="New property name"
               onChange={(e) => setNewProp(e.target.value)} onKeyDown={(e) => { if (e.key === "Enter") { e.preventDefault(); addProp(); } }} />
        <button type="button" className="btn" disabled={!NAME.test(toName(newProp))} onClick={addProp}><Plus size={14} aria-hidden /> Add</button>
      </div>}

      <h3 className="cd-h3">Where it lives</h3>
      {type.mappings.length === 0 && <p className="muted">Not in any database yet: agents can&apos;t look it up.</p>}
      {type.mappings.map((m, i) => (
        <MappingEditor key={`${m.data_source_id}-${i}`} mapping={m} type={type} sources={sources} canEdit={canEdit}
          onChange={(next) => onChange({ mappings: type.mappings.map((x, j) => (j === i ? next : x)) })}
          onRemove={() => onChange({ mappings: type.mappings.filter((_, j) => j !== i) })} />
      ))}
      {canEdit && sources.some((s) => !type.mappings.some((m) => m.data_source_id === s.id)) && (
        <div className="row-actions">
          <select className="input-field" defaultValue="" aria-label="Add a database" onChange={(e) => {
            const id = Number(e.target.value);
            if (id) onChange({ mappings: [...type.mappings, { data_source_id: id, table: "", columns: {} }] });
            e.target.value = "";
          }}>
            <option value="">Map it to a database…</option>
            {sources.filter((s) => !type.mappings.some((m) => m.data_source_id === s.id)).map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
          </select>
        </div>
      )}

      <h3 className="cd-h3">Links</h3>
      {links.length === 0 && <p className="muted">No links yet.</p>}
      <ul className="on-links">{links.map((l) => (
        <li key={l.name}><code>{l.name}</code>: {l.from === name ? <>each {name} has one <strong>{l.to}</strong> (through <code>{l.via}</code>)</>
          : <>a {name} has many <strong>{l.from}</strong> (their <code>{l.via}</code>)</>}
          {canEdit && <button type="button" className="btn small" aria-label={`Remove link ${l.name}`} onClick={() => onLinks(draft.links.filter((x) => x.name !== l.name))}><Trash2 size={14} aria-hidden /></button>}</li>
      ))}</ul>
      {canEdit && <div className="row-actions">
        <select className="input-field" value={linkVia} aria-label="Through property" onChange={(e) => setLinkVia(e.target.value)}>
          <option value="">Through property…</option>{props.map(([p]) => <option key={p} value={p}>{p}</option>)}</select>
        <select className="input-field" value={linkTo} aria-label="Links to type" onChange={(e) => setLinkTo(e.target.value)}>
          <option value="">Links to…</option>{Object.keys(draft.types).sort().map((t) => <option key={t} value={t}>{t}</option>)}</select>
        <button type="button" className="btn" disabled={!linkVia || !linkTo} onClick={addLink}><Plus size={14} aria-hidden /> Add link</button>
      </div>}
      <h3 className="cd-h3">Actions</h3>
      <ActionsEditor name={name} type={type} canEdit={canEdit} onChange={(actions) => onChange({ actions: actions.length ? actions : undefined })} />
      {canEdit && <div><button type="button" className="btn danger" onClick={onRemove}><Trash2 size={14} aria-hidden /> Remove this object type</button></div>}
    </div>
  );
}

function ActionsEditor({ name, type, canEdit, onChange }: {
  name: string; type: OntologyType; canEdit: boolean; onChange: (actions: OntologyActionDef[]) => void;
}) {
  const actions = type.actions ?? [];
  const props = Object.keys(type.properties).filter((p) => p !== type.key);
  const [editing, setEditing] = useState<number | "new" | null>(null);
  const blank: OntologyActionDef = { name: "", label: "", kind: "update", set: {}, inputs: [], approval: true };
  const current = editing === "new" ? blank : editing === null ? null : actions[editing];
  function save(next: OntologyActionDef) {
    const action = { ...next, name: next.name || toName(next.label || "action") };
    onChange(editing === "new" ? [...actions, action] : actions.map((a, i) => (i === editing ? action : a)));
    setEditing(null);
  }
  return (
    <div className="stack">
      {actions.length === 0 && <p className="muted">No actions: apps can show {name} but not change it.</p>}
      <ul className="on-links">{actions.map((a, i) => (
        <li key={a.name}><strong>{a.label || a.name}</strong>
          <span className="muted help-small">{a.kind === "create" ? `makes a new ${name}` : "changes one record"}
            {Object.keys(a.set).length > 0 && ` · sets ${Object.entries(a.set).map(([k, v]) => `${k} = ${String(v)}`).join(", ")}`}
            {a.inputs.length > 0 && ` · asks for ${a.inputs.map((x) => x.property).join(", ")}`}
            {a.approval ? " · needs approval" : " · runs at once"}</span>
          {canEdit && <><button type="button" className="btn small" onClick={() => setEditing(i)}>Edit</button>
            <button type="button" className="btn small" aria-label={`Remove action ${a.name}`} onClick={() => onChange(actions.filter((_, j) => j !== i))}><Trash2 size={14} aria-hidden /></button></>}
        </li>))}</ul>
      {canEdit && editing === null && <div><button type="button" className="btn" onClick={() => setEditing("new")}><Plus size={14} aria-hidden /> Add action</button></div>}
      {current && <ActionForm key={String(editing)} action={current} props={[...props, ...(type.key ? [type.key] : [])]} keyProp={type.key}
                              onSave={save} onCancel={() => setEditing(null)} />}
    </div>
  );
}

function ActionForm({ action, props, keyProp, onSave, onCancel }: {
  action: OntologyActionDef; props: string[]; keyProp?: string; onSave: (a: OntologyActionDef) => void; onCancel: () => void;
}) {
  const [draft, setDraft] = useState<OntologyActionDef>(action);
  const [setProp, setSetProp] = useState("");
  const [setValue, setSetValue] = useState("");
  const usable = props.filter((p) => draft.kind === "create" || p !== keyProp);
  const inputOf = (p: string) => draft.inputs.find((i) => i.property === p);
  function toggleInput(p: string, on: boolean) {
    setDraft({ ...draft, inputs: on ? [...draft.inputs, { property: p, required: false }] : draft.inputs.filter((i) => i.property !== p) });
  }
  return (
    <div className="panel-box stack on-action-form">
      <div className="on-type-head">
        <div className="ab-field"><label htmlFor="act-label">Button label</label>
          <input id="act-label" className="input-field" value={draft.label ?? ""} maxLength={200} placeholder="Close referral"
                 onChange={(e) => setDraft({ ...draft, label: e.target.value })} /></div>
        <div className="ab-field"><label htmlFor="act-kind">What it does</label>
          <select id="act-kind" className="input-field" value={draft.kind} onChange={(e) => setDraft({ ...draft, kind: e.target.value as "update" | "create" })}>
            <option value="update">Changes one record</option><option value="create">Makes a new one</option></select></div>
      </div>
      <div className="ab-field"><span className="ab-help">Fixed values (always set)</span>
        <ul className="on-links">{Object.entries(draft.set).map(([p, v]) => (
          <li key={p}><code>{p}</code> = {String(v)} <button type="button" className="btn small" aria-label={`Remove fixed ${p}`}
            onClick={() => { const next = { ...draft.set }; delete next[p]; setDraft({ ...draft, set: next }); }}><Trash2 size={14} aria-hidden /></button></li>))}</ul>
        <div className="row-actions">
          <select className="input-field" value={setProp} aria-label="Property to set" onChange={(e) => setSetProp(e.target.value)}>
            <option value="">Property…</option>{usable.filter((p) => !inputOf(p)).map((p) => <option key={p}>{p}</option>)}</select>
          <input className="input-field" value={setValue} aria-label="Value to set" placeholder="closed" onChange={(e) => setSetValue(e.target.value)} />
          <button type="button" className="btn" disabled={!setProp} onClick={() => { setDraft({ ...draft, set: { ...draft.set, [setProp]: setValue } }); setSetProp(""); setSetValue(""); }}>Add</button>
        </div>
      </div>
      <div className="ab-field"><span className="ab-help">Asks the person for</span>
        <div className="ab-checks">{usable.filter((p) => !(p in draft.set)).map((p) => (
          <span key={p} className="ab-check">
            <label><input type="checkbox" checked={!!inputOf(p)} onChange={(e) => toggleInput(p, e.target.checked)} /> {p}</label>
            {inputOf(p) && <label className="muted help-small"><input type="checkbox" checked={!!inputOf(p)?.required}
              onChange={(e) => setDraft({ ...draft, inputs: draft.inputs.map((i) => (i.property === p ? { ...i, required: e.target.checked } : i)) })} /> required</label>}
          </span>))}</div>
      </div>
      <label className="ab-check"><input type="checkbox" checked={draft.approval} onChange={(e) => setDraft({ ...draft, approval: e.target.checked })} />
        Needs an approver&apos;s yes before it changes anything</label>
      <div className="ab-field"><label htmlFor="act-confirm">Ask before running (optional)</label>
        <input id="act-confirm" className="input-field" value={draft.confirm ?? ""} maxLength={300} placeholder="Close this referral?"
               onChange={(e) => setDraft({ ...draft, confirm: e.target.value || undefined })} /></div>
      <div className="row-actions">
        <button type="button" className="btn" onClick={onCancel}>Cancel</button>
        <button type="button" className="btn primary" disabled={!draft.label && !draft.name}
                onClick={() => onSave(draft)}>Keep this action</button>
      </div>
    </div>
  );
}

function MappingEditor({ mapping, type, sources, canEdit, onChange, onRemove }: {
  mapping: OntologyMapping; type: OntologyType; sources: DataSource[]; canEdit: boolean;
  onChange: (next: OntologyMapping) => void; onRemove: () => void;
}) {
  const source = sources.find((s) => s.id === mapping.data_source_id);
  const [tables, setTables] = useState<DataTable[]>([]);
  useEffect(() => { getDataSourceSchema(mapping.data_source_id).then((s) => setTables(s.tables)).catch(() => setTables([])); }, [mapping.data_source_id]);
  const columns = useMemo(() => tables.find((t) => t.name === mapping.table)?.columns.map((c) => c.name) ?? [], [tables, mapping.table]);
  return (
    <div className="panel-box on-mapping stack">
      <div className="cd-head"><strong>{source?.name ?? `Database #${mapping.data_source_id}`}</strong>
        {canEdit && <button type="button" className="btn small" aria-label="Remove this mapping" onClick={onRemove}><Trash2 size={14} aria-hidden /></button>}</div>
      <div className="ab-field"><label>Table</label>
        <select className="input-field" value={mapping.table} disabled={!canEdit} aria-label="Table" onChange={(e) => onChange({ ...mapping, table: e.target.value })}>
          <option value="">Choose a table…</option>
          {mapping.table && !tables.some((t) => t.name === mapping.table) && <option value={mapping.table}>{mapping.table}</option>}
          {tables.map((t) => <option key={t.name} value={t.name}>{t.name}</option>)}
        </select></div>
      <div className="on-columns">
        {Object.keys(type.properties).map((p) => (
          <label key={p} className="field"><span><code>{p}</code></span>
            <input className="input-field nf-mono" list={`cols-${mapping.data_source_id}`} value={mapping.columns[p] ?? ""} disabled={!canEdit}
                   placeholder="column" aria-label={`Column for ${p}`}
                   onChange={(e) => { const next = { ...mapping.columns }; if (e.target.value) next[p] = e.target.value; else delete next[p]; onChange({ ...mapping, columns: next }); }} />
          </label>
        ))}
        <datalist id={`cols-${mapping.data_source_id}`}>{columns.map((c) => <option key={c} value={c} />)}</datalist>
      </div>
      <div className="ab-field"><label>Only rows where (optional)</label>
        <input className="input-field nf-mono" value={mapping.where ?? ""} disabled={!canEdit} placeholder="vch_type = 'Receipt'"
               aria-label="Only rows where (optional)"
               onChange={(e) => onChange({ ...mapping, where: e.target.value || undefined })} /></div>
      <div className="ab-field"><label>Notes for agents</label>
        <input className="input-field" value={mapping.notes ?? ""} disabled={!canEdit} aria-label="Notes for agents"
               onChange={(e) => onChange({ ...mapping, notes: e.target.value || undefined })} /></div>
    </div>
  );
}

function TryIt({ ws, name, type }: { ws: number; name: string; type: OntologyType | null }) {
  const [prop, setProp] = useState("");
  const [value, setValue] = useState("");
  const [result, setResult] = useState<ObjectResult | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  if (!type) return <p className="muted on-try">Publish to try &apos;{name}&apos; - Try it reads the published version, like agents.</p>;
  async function run() {
    setBusy(true); setError(""); setResult(null);
    try {
      setResult(await tryOntology(ws, { action: "find", type: name, limit: 20,
        filters: prop && value ? [{ property: prop, op: "contains", value }] : [] }));
    } catch (e) { setError(e instanceof Error ? e.message : "The request failed."); }
    finally { setBusy(false); }
  }
  return (
    <section className="on-try stack" aria-label="Try it">
      <h3 className="cd-h3">Try it (published version, values masked as agents see them)</h3>
      <div className="row-actions">
        <select className="input-field" value={prop} aria-label="Filter property" onChange={(e) => setProp(e.target.value)}>
          <option value="">All</option>{Object.keys(type.properties).map((p) => <option key={p} value={p}>{p} contains…</option>)}</select>
        {prop && <input className="input-field" value={value} aria-label="Filter value" onChange={(e) => setValue(e.target.value)} />}
        <button type="button" className="btn primary" disabled={busy} onClick={() => void run()}>{busy ? "Looking…" : `Find ${type.label.toLowerCase()}`}</button>
      </div>
      {error && <p className="form-error" role="alert">{error}</p>}
      {result && <><p className="muted help-small">{result.row_count} from {result.source}{result.truncated ? " (more exist)" : ""}</p><ResultView output={result.rows} /></>}
    </section>
  );
}
