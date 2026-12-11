"use client";
/**
 * App builder - /apps/[id]/edit (PRD A-01, A-02, A-07)
 *
 *   top bar   name · save state · Edit / Preview · Versions · Share · Publish
 *   left      pages, then saved queries
 *   centre    the page: rows of blocks on a 12-column grid (drag to reorder; keyboard works too)
 *   right     settings for the selected block, query or page (forms drawn from each block type's schema)
 *
 * The draft saves itself 1.5 s after the last change (Ctrl/Cmd+S saves now). People only ever see published versions.
 */
import {
  closestCenter, DndContext, KeyboardSensor, PointerSensor, useSensor, useSensors, type DragEndEvent,
} from "@dnd-kit/core";
import {
  arrayMove, horizontalListSortingStrategy, SortableContext, sortableKeyboardCoordinates, useSortable,
  verticalListSortingStrategy,
} from "@dnd-kit/sortable";
import { CSS } from "@dnd-kit/utilities";
import {
  ArrowLeft, Database, Eye, FileText, GripVertical, History, Palette, Pencil, Plus, Rocket, Share2, Trash2, X,
} from "lucide-react";
import Link from "next/link";
import { use, useCallback, useEffect, useMemo, useRef, useState } from "react";
import BlockRenderer from "@/components/app-blocks/block-renderer";
import QueryEditor from "@/components/app-blocks/query-editor";
import SchemaForm from "@/components/app-blocks/schema-form";
import { ListSkeleton } from "@/components/feedback";
import ShareDialog from "@/components/share-dialog";
import ThemePanel from "@/components/app-builder/theme-panel";
import Compare from "@/components/app-builder/compare";
import { ThemedRoot, type AppTheme } from "@/lib/app-theme";
import ThemeToggle from "@/components/theme-toggle";
import {
  appLogoUrl, getApp, getLiveApp, type LiveApp, getBlockTypes, getOntology, listAppVersions, listDataSources, listGraphs, publishApp, rollbackApp, saveAppDraft,
  type AppBlock, type AppDefinition, type AppPage, type AppQuery, type AppRow, type AppVersion, type BlockType,
  type BlockTypeInfo, type DataSource, type Graph, type HApp, type OntologyDefinition,
} from "@/lib/api";
import { timeAgo } from "@/lib/format";
import { usePermissions } from "@/lib/permissions";
import styles from "./builder.module.css";

type Selection = { kind: "page" } | { kind: "block"; id: string } | { kind: "query"; id: string };
type SaveState = "saved" | "dirty" | "saving" | "error";
const WIDTHS = [3, 4, 6, 8, 12] as const;
const DEFAULT_WIDTH: Record<BlockType, AppBlock["width"]> = { text: 12, metric: 3, table: 12, task_list: 6, approvals: 6,
  latest_result: 8, agent_form: 6, agent_chat: 6,
  object_table: 12, object_detail: 12, object_form: 6, object_search: 12, object_related: 12, chart: 6 };
const uid = (prefix: string) => `${prefix}${Math.random().toString(36).slice(2, 8)}`;
const slug = (s: string) => s.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 60) || "page";

export default function AppBuilder({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const { can } = usePermissions();
  const [app, setApp] = useState<HApp | null>(null);
  const [def, setDef] = useState<AppDefinition | null>(null);
  const [pageId, setPageId] = useState("");
  const [sel, setSel] = useState<Selection>({ kind: "page" });
  const [mode, setMode] = useState<"edit" | "preview">("edit");
  const [types, setTypes] = useState<BlockTypeInfo[]>([]);
  const [sources, setSources] = useState<DataSource[]>([]);
  const [agents, setAgents] = useState<Graph[]>([]);
  const [ontology, setOntology] = useState<OntologyDefinition | null>(null);
  const [save, setSave] = useState<SaveState>("saved");
  const [saveError, setSaveError] = useState("");
  const [loadError, setLoadError] = useState("");
  const [notice, setNotice] = useState("");
  const [refreshKey, setRefreshKey] = useState(0);
  const [palette, setPalette] = useState<string | null>(null); // row id the palette adds to ("new" = new row)
  const [versions, setVersions] = useState<AppVersion[] | null>(null);
  const [sharing, setSharing] = useState(false);
  const [publishing, setPublishing] = useState(false);
  const [theme, setTheme] = useState<AppTheme | null>(null);
  const [comparing, setComparing] = useState<LiveApp | null>(null);
  const [themeOpen, setThemeOpen] = useState(false);
  const [logoBroken, setLogoBroken] = useState(false);
  const [logoTry, setLogoTry] = useState(0);  // reload the logo once the theme is saved
  const themeTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const themeDirty = useRef<AppTheme | null | undefined>(undefined);  // a theme change not saved yet
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const latest = useRef<AppDefinition | null>(null);

  useEffect(() => {
    getApp(id).then((a) => {
      setApp(a); setDef(a.draft!); latest.current = a.draft!; setPageId(a.draft!.pages[0]?.id ?? "");
      setTheme((a.theme as AppTheme | null) ?? null);
      listDataSources(a.workspace_id).then(setSources).catch(() => setSources([]));
      listGraphs(a.workspace_id).then(setAgents).catch(() => setAgents([]));
      getOntology(a.workspace_id).then((o) => setOntology(o.published)).catch(() => setOntology(null));
    }).catch((e) => setLoadError(e.message));
    getBlockTypes().then(setTypes).catch(() => setTypes([]));
  }, [id]);

  /** Saves the draft now. Returns false when the server refused it (the reason is shown). */
  const saveNow = useCallback(async (): Promise<boolean> => {
    if (timer.current) { clearTimeout(timer.current); timer.current = null; }
    if (themeTimer.current) { clearTimeout(themeTimer.current); themeTimer.current = null; }
    if (!latest.current) return true;
    setSave("saving");
    try {
      // a pending theme change goes with it, so Publish never ships the previous theme
      const pending = themeDirty.current;
      const saved = await saveAppDraft(id, pending === undefined ? { definition: latest.current }
        : { definition: latest.current, theme: pending as Record<string, unknown> | null });
      themeDirty.current = undefined;
      setApp((a) => (a ? { ...a, updated_at: saved.updated_at } : a));
      setSave("saved"); setSaveError(""); setRefreshKey((k) => k + 1);
      return true;
    } catch (e) {
      setSave("error"); setSaveError(e instanceof Error ? e.message : "Could not save.");
      return false;
    }
  }, [id]);

  /** Theme edits show at once and are saved 800 ms after the last one. */
  const changeTheme = useCallback((next: AppTheme | null) => {
    setTheme(next); setSave("dirty"); themeDirty.current = next;
    if (themeTimer.current) clearTimeout(themeTimer.current);
    themeTimer.current = setTimeout(() => {
      themeTimer.current = null;
      setSave("saving");
      saveAppDraft(id, { theme: next as Record<string, unknown> | null })
        .then(() => { themeDirty.current = undefined; setSave("saved"); setSaveError(""); setLogoBroken(false); setLogoTry((n) => n + 1); })
        .catch((e) => { setSave("error"); setSaveError(e instanceof Error ? e.message : "Could not save the theme."); });
    }, 800);
  }, [id]);

  /** Every change goes through here: update, mark unsaved, save 1.5 s after the last change. */
  const change = useCallback((next: AppDefinition) => {
    setDef(next); latest.current = next; setSave("dirty");
    if (timer.current) clearTimeout(timer.current);
    timer.current = setTimeout(() => void saveNow(), 1500);
  }, [saveNow]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "s") { e.preventDefault(); void saveNow(); }
    };
    const onLeave = (e: BeforeUnloadEvent) => { if (save === "dirty" || save === "saving" || save === "error") e.preventDefault(); };
    window.addEventListener("keydown", onKey); window.addEventListener("beforeunload", onLeave);
    return () => { window.removeEventListener("keydown", onKey); window.removeEventListener("beforeunload", onLeave); };
  }, [saveNow, save]);

  const page = def?.pages.find((p) => p.id === pageId) ?? def?.pages[0];
  const typeInfo = useMemo(() => Object.fromEntries(types.map((t) => [t.type, t])), [types]);
  const sensors = useSensors(useSensor(PointerSensor, { activationConstraint: { distance: 6 } }),
                             useSensor(KeyboardSensor, { coordinateGetter: sortableKeyboardCoordinates }));

  if (loadError) return <main className="container"><p className="form-error" role="alert">{loadError}</p>
    <Link href="/apps" className="btn">Back to Apps</Link></main>;
  if (!app || !def || !page) return <main className="container"><ListSkeleton /></main>;

  const canManage = app.my_access === "manage";
  const canPublish = canManage && can("apps.apps.publish");

  // ------------------------------------------------------------------ edits
  const setPage = (p: AppPage) => change({ ...def, pages: def.pages.map((x) => (x.id === p.id ? p : x)) });
  const setRows = (rows: AppRow[]) => setPage({ ...page, rows });
  const findBlock = (blockId: string) => {
    for (const row of page.rows) { const b = row.blocks.find((x) => x.id === blockId); if (b) return { row, block: b }; }
    return null;
  };
  function addBlock(type: BlockType, rowId: string) {
    const block: AppBlock = { id: uid("b"), type, width: DEFAULT_WIDTH[type], config: type === "text" ? { markdown: "## New section\n\nSay what this page is for." } : {} };
    const row = page!.rows.find((r) => r.id === rowId);
    const room = row ? 12 - row.blocks.reduce((n, b) => n + b.width, 0) : 12;
    if (row && room >= 3 && row.blocks.length < 4) {
      block.width = (WIDTHS.filter((w) => w <= room).includes(block.width) ? block.width : Math.max(...WIDTHS.filter((w) => w <= room))) as AppBlock["width"];
      setRows(page!.rows.map((r) => (r.id === rowId ? { ...r, blocks: [...r.blocks, block] } : r)));
    } else {
      setRows([...page!.rows, { id: uid("r"), blocks: [block] }]);
    }
    setPalette(null); setSel({ kind: "block", id: block.id });
  }
  function updateBlock(next: AppBlock) {
    setRows(page!.rows.map((r) => ({ ...r, blocks: r.blocks.map((b) => (b.id === next.id ? next : b)) })));
  }
  function setWidth(block: AppBlock, width: AppBlock["width"]) {
    const found = findBlock(block.id)!;
    const others = found.row.blocks.filter((b) => b.id !== block.id).reduce((n, b) => n + b.width, 0);
    if (others + width > 12) { setNotice("That row is full. Make another block narrower first, or move this block to its own row."); return; }
    setNotice(""); updateBlock({ ...block, width });
  }
  function removeBlock(blockId: string) {
    setRows(page!.rows.map((r) => ({ ...r, blocks: r.blocks.filter((b) => b.id !== blockId) })).filter((r) => r.blocks.length));
    setSel({ kind: "page" });
  }
  function onDragEnd(e: DragEndEvent) {
    const a = String(e.active.id), o = e.over ? String(e.over.id) : "";
    if (!o || a === o) return;
    if (a.startsWith("row:") && o.startsWith("row:")) {
      const ids = page!.rows.map((r) => `row:${r.id}`);
      setRows(arrayMove(page!.rows, ids.indexOf(a), ids.indexOf(o)));
      return;
    }
    if (!a.startsWith("block:")) return;
    const from = findBlock(a.slice(6));
    const toRowId = o.startsWith("row:") ? o.slice(4) : findBlock(o.slice(6))?.row.id;
    if (!from || !toRowId) return;
    if (from.row.id === toRowId) {
      if (!o.startsWith("block:")) return;
      const ids = from.row.blocks.map((b) => b.id);
      setRows(page!.rows.map((r) => (r.id === toRowId ? { ...r, blocks: arrayMove(r.blocks, ids.indexOf(from.block.id), ids.indexOf(o.slice(6))) } : r)));
      return;
    }
    const target = page!.rows.find((r) => r.id === toRowId)!;
    if (target.blocks.reduce((n, b) => n + b.width, 0) + from.block.width > 12 || target.blocks.length >= 4) {
      setNotice("That row has no room for this block. Make a block narrower first."); return;
    }
    const index = o.startsWith("block:") ? target.blocks.findIndex((b) => b.id === o.slice(6)) : target.blocks.length;
    setNotice("");
    setRows(page!.rows.map((r) => {
      if (r.id === from.row.id) return { ...r, blocks: r.blocks.filter((b) => b.id !== from.block.id) };
      if (r.id === toRowId) { const blocks = [...r.blocks]; blocks.splice(index, 0, from.block); return { ...r, blocks }; }
      return r;
    }).filter((r) => r.blocks.length));
  }
  function addPage() {
    const n = def!.pages.length + 1;
    const taken = new Set(def!.pages.map((p) => p.path));
    let path = `page-${n}`; let i = n;
    while (taken.has(path)) path = `page-${++i}`;
    const p: AppPage = { id: uid("p"), title: `Page ${n}`, path, rows: [] };
    change({ ...def!, pages: [...def!.pages, p] }); setPageId(p.id); setSel({ kind: "page" });
  }
  function addQuery() {
    const q: AppQuery = { id: uid("q"), name: `Query ${def!.queries.length + 1}`, data_source_id: sources[0]?.id ?? 0, mode: "table", columns: [], limit: 100 };
    change({ ...def!, queries: [...def!.queries, q] }); setSel({ kind: "query", id: q.id });
  }

  async function publish() {
    setPublishing(true); setNotice("");
    try {
      if (!(await saveNow())) { setNotice("Not published: fix what stops the draft from saving first."); return; }
      const { version } = await publishApp(id);
      setApp({ ...app!, published_version: version });
      setNotice(`Published version ${version}. People with access see it at /a/${app!.slug}.`);
      if (versions) setVersions(await listAppVersions(id));
    } catch (e) { setNotice(e instanceof Error ? `Not published: ${e.message}` : "Not published."); }
    finally { setPublishing(false); }
  }
  async function openVersions() { setVersions(await listAppVersions(id).catch(() => [])); }
  async function rollback(version: number) {
    if (!window.confirm(`Publish version ${version} again? It becomes a new version and replaces your draft.`)) return;
    try {
      const r = await rollbackApp(id, version);
      const fresh = await getApp(id);
      setApp(fresh); setDef(fresh.draft!); latest.current = fresh.draft!; setSave("saved"); setRefreshKey((k) => k + 1);
      setVersions(await listAppVersions(id)); setNotice(`Version ${version} is live again, as version ${r.version}.`);
    } catch (e) { setNotice(e instanceof Error ? e.message : "Could not roll back."); }
  }

  const selectedBlock = sel.kind === "block" ? findBlock(sel.id)?.block : undefined;
  const selectedQuery = sel.kind === "query" ? def.queries.find((q) => q.id === sel.id) : undefined;
  const saveLabel = { saved: "Saved", dirty: "Unsaved changes", saving: "Saving…", error: "Not saved" }[save];

  return (
    <div className={styles.root}>
      <header className={styles.top}>
        <Link href="/apps" className={`${styles.back} md-interactive`} aria-label="Back to Apps"><ArrowLeft size={18} aria-hidden /></Link>
        <input className={styles.name} value={app.name} aria-label="App name" maxLength={200}
               onChange={(e) => setApp({ ...app, name: e.target.value })}
               onBlur={() => void saveAppDraft(id, { name: app.name }).catch(() => undefined)} />
        <span className={`${styles.save} ${styles[save]}`} role="status" title={saveError || undefined}>{saveLabel}</span>
        <span className={styles.spacer} />
        <div className="ep-tabs" role="group" aria-label="Mode">
          <button type="button" className={`ep-tab${mode === "edit" ? " active" : ""}`} aria-pressed={mode === "edit"} onClick={() => setMode("edit")}>
            <Pencil size={16} aria-hidden /><span>Edit</span></button>
          <button type="button" className={`ep-tab${mode === "preview" ? " active" : ""}`} aria-pressed={mode === "preview"}
                  onClick={() => { void saveNow(); setMode("preview"); }}><Eye size={16} aria-hidden /><span>Preview</span></button>
        </div>
        <button type="button" className="ep-tab" aria-label="Theme" aria-pressed={themeOpen} onClick={() => setThemeOpen((o) => !o)}><Palette size={16} aria-hidden /><span>Theme</span></button>
        <button type="button" className="ep-tab" aria-label="Versions" onClick={() => void openVersions()}><History size={16} aria-hidden /><span>Versions</span></button>
        <button type="button" className="ep-tab" aria-label="Share" onClick={() => setSharing(true)} aria-haspopup="dialog"><Share2 size={16} aria-hidden /><span>Share</span></button>
        <ThemeToggle />
        {canPublish && <button type="button" className="btn primary" disabled={publishing || save === "error"} onClick={() => void publish()}>
          <Rocket size={16} aria-hidden /> {publishing ? "Publishing…" : app.published_version ? "Publish changes" : "Publish"}</button>}
      </header>
      {(saveError || notice) && (
        <div className={styles.banner} role={save === "error" ? "alert" : "status"}>
          {save === "error" ? `Not saved: ${saveError}` : notice}
          <button type="button" className="btn small" aria-label="Dismiss" onClick={() => { setNotice(""); if (save !== "error") setSaveError(""); }}><X size={14} aria-hidden /></button>
        </div>
      )}

      <div className={`${styles.body}${mode === "preview" ? ` ${styles.previewing}` : ""}`}>
        {mode === "edit" && (
          <nav className={styles.rail} aria-label="Pages and data">
            <div className={styles.railHead}><span>Pages</span>
              <button type="button" className="btn small" onClick={addPage} aria-label="Add a page"><Plus size={14} aria-hidden /></button></div>
            {def.pages.map((p) => (
              <button key={p.id} type="button" className={`${styles.railItem}${p.id === page.id ? ` ${styles.active}` : ""}`}
                      onClick={() => { setPageId(p.id); setSel({ kind: "page" }); }}>
                <FileText size={16} aria-hidden /><span>{p.title}</span><span className="muted">/{p.path}</span></button>
            ))}
            <div className={styles.railHead}><span>Saved queries</span>
              <button type="button" className="btn small" onClick={addQuery} aria-label="Add a saved query"><Plus size={14} aria-hidden /></button></div>
            {def.queries.length === 0 && <p className={styles.railHint}>Tables and metrics read from a saved query.</p>}
            {def.queries.map((q) => (
              <button key={q.id} type="button" className={`${styles.railItem}${sel.kind === "query" && sel.id === q.id ? ` ${styles.active}` : ""}`}
                      onClick={() => setSel({ kind: "query", id: q.id })}><Database size={16} aria-hidden /><span>{q.name}</span></button>
            ))}
          </nav>
        )}

        <main className={styles.canvas} aria-label={mode === "preview" ? "Preview" : "Page"}>
          <ThemedRoot theme={theme} className="tb-themed">
          <div className="ar-brand" aria-label="App header preview">
            {theme?.logo_file_id && !logoBroken
              ? <img src={appLogoUrl(id, "draft", `${theme.logo_file_id}-${logoTry}`)} alt={`${app.name} logo`} onError={() => setLogoBroken(true)} />
              : <strong>{app.name}</strong>}
          </div>
          {mode === "preview" && (
            <div className={styles.previewBar}>
              <span>Preview of the draft, with your own access.</span>
              <div className="chip-row" role="tablist" aria-label="Pages">
                {def.pages.map((p) => <button key={p.id} type="button" role="tab" aria-selected={p.id === page.id}
                                              className={`chip${p.id === page.id ? " active" : ""}`} onClick={() => setPageId(p.id)}>{p.title}</button>)}
              </div>
            </div>
          )}
          <h1 className={styles.pageTitle}>{page.title}</h1>
          {page.rows.length === 0 && (
            <div className={styles.emptyPage}>
              <p>This page is empty.</p>
              {mode === "edit" && <button type="button" className="btn primary" onClick={() => setPalette("new")}><Plus size={16} aria-hidden /> Add a block</button>}
            </div>
          )}
          {mode === "preview" ? (
            page.rows.map((row) => (
              <div key={row.id} className={styles.row}>
                {row.blocks.map((b) => <div key={b.id} className={styles.cell} style={{ gridColumn: `span ${b.width}` }}>
                  <div className={styles.card}><BlockRenderer appId={id} block={b} version="draft" refreshKey={refreshKey} /></div></div>)}
              </div>
            ))
          ) : (
            <DndContext sensors={sensors} collisionDetection={closestCenter} onDragEnd={onDragEnd}>
              <SortableContext items={page.rows.map((r) => `row:${r.id}`)} strategy={verticalListSortingStrategy}>
                {page.rows.map((row) => (
                  <SortableRow key={row.id} row={row} onAdd={() => setPalette(row.id)}
                               full={row.blocks.length >= 4 || row.blocks.reduce((n, b) => n + b.width, 0) > 9}>
                    <SortableContext items={row.blocks.map((b) => `block:${b.id}`)} strategy={horizontalListSortingStrategy}>
                      {row.blocks.map((b) => (
                        <SortableBlock key={b.id} block={b} selected={sel.kind === "block" && sel.id === b.id}
                                       label={typeInfo[b.type]?.label ?? b.type} onSelect={() => setSel({ kind: "block", id: b.id })}>
                          <BlockRenderer appId={id} block={b} version="draft" refreshKey={refreshKey} />
                        </SortableBlock>
                      ))}
                    </SortableContext>
                  </SortableRow>
                ))}
              </SortableContext>
            </DndContext>
          )}
          {mode === "edit" && page.rows.length > 0 && (
            <button type="button" className={`btn ${styles.addRow}`} onClick={() => setPalette("new")}><Plus size={16} aria-hidden /> Add a block in a new row</button>
          )}
          {palette && (
            <div className={styles.palette} role="dialog" aria-label="Choose a block">
              <div className={styles.paletteHead}><strong>Add a block</strong>
                <button type="button" className="btn small" onClick={() => setPalette(null)} aria-label="Close"><X size={14} aria-hidden /></button></div>
              <ul>{types.map((t) => (
                <li key={t.type}><button type="button" onClick={() => addBlock(t.type, palette)}>
                  <strong>{t.label}</strong><span>{t.description}</span></button></li>
              ))}</ul>
            </div>
          )}
          </ThemedRoot>
        </main>
        {themeOpen && <ThemePanel workspaceId={app.workspace_id} theme={theme} onChange={changeTheme} onClose={() => setThemeOpen(false)} />}

        {mode === "edit" && (
          <aside className={styles.inspector} aria-label="Settings">
            {selectedBlock && typeInfo[selectedBlock.type] ? (
              <>
                <div className={styles.inspHead}><h2>{typeInfo[selectedBlock.type].label}</h2>
                  <button type="button" className="btn small danger" onClick={() => removeBlock(selectedBlock.id)}><Trash2 size={14} aria-hidden /> Remove</button></div>
                <div className="ab-field"><span className={styles.fieldLabel}>Width</span>
                  <div className="chip-row" role="radiogroup" aria-label="Width">
                    {WIDTHS.map((w) => <button key={w} type="button" role="radio" aria-checked={selectedBlock.width === w}
                                               className={`chip${selectedBlock.width === w ? " active" : ""}`} onClick={() => setWidth(selectedBlock, w)}>
                      {w === 12 ? "Full" : `${w}/12`}</button>)}
                  </div></div>
                <SchemaForm schema={typeInfo[selectedBlock.type].settings_schema} value={selectedBlock.config} queries={def.queries}
                            idPrefix={selectedBlock.id} agents={agents} ontology={ontology}
                            onChange={(config) => updateBlock({ ...selectedBlock, config })} />
              </>
            ) : selectedQuery ? (
              <>
                <div className={styles.inspHead}><h2>Saved query</h2></div>
                <QueryEditor query={selectedQuery} sources={sources}
                             onChange={(q) => change({ ...def, queries: def.queries.map((x) => (x.id === q.id ? q : x)) })}
                             onDelete={() => {
                               const used = def.pages.some((p) => p.rows.some((r) => r.blocks.some((b) => b.config.query_id === selectedQuery.id)));
                               if (used && !window.confirm("Blocks use this query. Delete it anyway? Those blocks will need new data.")) return;
                               change({ ...def, queries: def.queries.filter((x) => x.id !== selectedQuery.id) }); setSel({ kind: "page" });
                             }} />
              </>
            ) : (
              <>
                <div className={styles.inspHead}><h2>Page</h2></div>
                <div className="ab-form">
                  <div className="ab-field"><label htmlFor="page-title">Title</label>
                    <input id="page-title" className="input-field" value={page.title} maxLength={80}
                           onChange={(e) => setPage({ ...page, title: e.target.value })} /></div>
                  <div className="ab-field"><label htmlFor="page-path">Web address</label>
                    <div className="ab-slug"><span className="muted">/a/{app.slug}/</span>
                      <input id="page-path" className="input-field" value={page.path} maxLength={60}
                             onChange={(e) => setPage({ ...page, path: slug(e.target.value) })} /></div></div>
                  {def.pages.length > 1 && (
                    <button type="button" className="btn danger" onClick={() => {
                      if (!window.confirm(`Delete the page "${page.title}" and its blocks?`)) return;
                      const pages = def.pages.filter((p) => p.id !== page.id);
                      change({ ...def, pages }); setPageId(pages[0].id);
                    }}><Trash2 size={14} aria-hidden /> Delete page</button>
                  )}
                  <p className="muted">Select a block to change its settings. Drag blocks by their handle to move them.</p>
                </div>
              </>
            )}
          </aside>
        )}
      </div>

      {versions && (
        <div className="share-scrim" onMouseDown={(e) => { if (e.target === e.currentTarget) setVersions(null); }}>
          <div className="share-dialog" role="dialog" aria-modal="true" aria-labelledby="versions-title">
            <div className="page-head-row" style={{ margin: 0 }}><h2 id="versions-title">Versions</h2>
              <button type="button" className="btn small" onClick={() => setVersions(null)} aria-label="Close"><X size={16} aria-hidden /></button></div>
            <div className="row-actions" style={{ margin: "8px 0" }}>
              <button type="button" className="btn" disabled={!app.published_version}
                      title={app.published_version ? undefined : "Publish once to compare."}
                      onClick={() => void saveNow().then((ok) => { if (!ok) throw new Error("Not compared: fix what stops the draft from saving first."); })
                        .then(() => getLiveApp(app.workspace_id, app.slug)).then((l) => { setVersions(null); setComparing(l); })
                        .catch((e) => setNotice(e instanceof Error ? e.message : "Could not open the live version."))}>Compare draft and live</button>
              {!app.published_version && <span className="muted">Publish once to compare.</span>}
            </div>
            {versions.length === 0 ? <p className="muted">Nothing published yet. Publish to make the first version.</p> : (
              <ul className={styles.versions}>
                {versions.map((v) => (
                  <li key={v.version}>
                    <div><strong>Version {v.version}</strong>{v.live && <span className="status-chip good">Live</span>}
                      <span className="muted">{v.by ? `${v.by.name} · ` : ""}{timeAgo(v.created_at)}</span></div>
                    {!v.live && canPublish && <button type="button" className="btn small" onClick={() => void rollback(v.version)}>Make live again</button>}
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>
      )}
      {comparing && (
        <Compare appId={Number(id)} onClose={() => setComparing(null)}
                 draft={{ definition: latest.current ?? def, theme, version: "draft", title: "Draft" }}
                 live={{ definition: comparing.definition, theme: (comparing.theme as AppTheme | null) ?? null, version: "live",
                         title: `Live (version ${comparing.version})` }} />
      )}
      {sharing && <ShareDialog kind="app" graphId={id} onClose={() => setSharing(false)} />}
    </div>
  );
}

function SortableRow({ row, children, onAdd, full }: { row: AppRow; children: React.ReactNode; onAdd: () => void; full: boolean }) {
  const { attributes, listeners, setNodeRef, transform, transition, isDragging } = useSortable({ id: `row:${row.id}` });
  return (
    <div ref={setNodeRef} className={`${styles.row} ${styles.editRow}${isDragging ? ` ${styles.dragging}` : ""}`}
         style={{ transform: CSS.Transform.toString(transform), transition }}>
      <button type="button" className={styles.rowHandle} aria-label="Move this row" {...attributes} {...listeners}><GripVertical size={16} aria-hidden /></button>
      {children}
      {!full && <button type="button" className={styles.addInRow} onClick={onAdd} aria-label="Add a block to this row"><Plus size={16} aria-hidden /></button>}
    </div>
  );
}

function SortableBlock({ block, selected, label, onSelect, children }: {
  block: AppBlock; selected: boolean; label: string; onSelect: () => void; children: React.ReactNode;
}) {
  const { attributes, listeners, setNodeRef, transform, transition, isDragging } = useSortable({ id: `block:${block.id}` });
  return (
    <div ref={setNodeRef} className={styles.cell} style={{ gridColumn: `span ${block.width}`, transform: CSS.Transform.toString(transform), transition }}>
      <div className={`${styles.card} ${styles.editCard}${selected ? ` ${styles.selected}` : ""}${isDragging ? ` ${styles.dragging}` : ""}`}
           onClick={onSelect} onKeyDown={(e) => { if (e.key === "Enter" && e.target === e.currentTarget) onSelect(); }}
           tabIndex={0} role="button" aria-pressed={selected} aria-label={`${label} block`}>
        <div className={styles.cardBar}>
          <button type="button" className={styles.handle} aria-label={`Move the ${label} block`} {...attributes} {...listeners}
                  onClick={(e) => e.stopPropagation()}><GripVertical size={14} aria-hidden /></button>
          <span>{label}</span><span className="muted">{block.width === 12 ? "Full" : `${block.width}/12`}</span>
        </div>
        <div className={styles.cardBody}>{children}</div>
      </div>
    </div>
  );
}
