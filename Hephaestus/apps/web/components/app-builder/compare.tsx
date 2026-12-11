"use client";
/**
 * Compare (App builder slice 3, A-07): one page of the draft next to the same page of the live version, both drawn by
 * the real BlockRenderer in their own theme, with live data. Blocks on one side only are marked New or Removed.
 * Under 900 px the two sides are a Draft | Live toggle.
 */
import { X } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import BlockRenderer from "@/components/app-blocks/block-renderer";
import { ThemedRoot, type AppTheme } from "@/lib/app-theme";
import type { AppDefinition, AppPage } from "@/lib/api";

type Side = { definition: AppDefinition; theme: AppTheme | null; version: "draft" | "live"; title: string };

function blockIds(page: AppPage | undefined): Set<string> {
  return new Set((page?.rows ?? []).flatMap((r) => r.blocks.map((b) => b.id)));
}

function Column({ appId, side, page, other }: { appId: number; side: Side; page: AppPage | undefined; other: Set<string> }) {
  return (
    <section className="cmp-col" aria-label={side.title}>
      <h2 className="cmp-head">{side.title}</h2>
      <ThemedRoot theme={side.theme} className="cmp-body">
        {!page ? <p className="muted">This page is not in this version.</p> : (
          <>
            <h3 className="ar-title">{page.title}</h3>
            {page.rows.length === 0 && <p className="muted">This page has no blocks.</p>}
            {page.rows.map((row) => (
              <div key={row.id} className="ar-row">
                {row.blocks.map((b) => (
                  <div key={b.id} className="ar-cell" style={{ gridColumn: `span ${b.width}` }}>
                    <div className="ar-card cmp-card">
                      {!other.has(b.id) && <span className={`status-chip ${side.version === "draft" ? "info" : "warn"} cmp-chip`}>
                        {side.version === "draft" ? "New" : "Removed"}</span>}
                      <BlockRenderer appId={appId} block={b} version={side.version} />
                    </div>
                  </div>
                ))}
              </div>
            ))}
          </>
        )}
      </ThemedRoot>
    </section>
  );
}

export default function Compare({ appId, draft, live, onClose }: { appId: number; draft: Side; live: Side; onClose: () => void }) {
  const pages = useMemo(() => {
    const seen = new Map<string, string>();
    for (const p of [...draft.definition.pages, ...live.definition.pages]) if (!seen.has(p.path)) seen.set(p.path, p.title);
    return [...seen.entries()];
  }, [draft, live]);
  const [path, setPath] = useState(pages[0]?.[0] ?? "");
  const [side, setSide] = useState<"draft" | "live">("draft");
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") onClose(); };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);
  const draftPage = draft.definition.pages.find((p) => p.path === path);
  const livePage = live.definition.pages.find((p) => p.path === path);
  const draftIds = blockIds(draftPage), liveIds = blockIds(livePage);
  return (
    <div className="cmp" role="dialog" aria-modal="true" aria-label="Compare draft and live">
      <header className="cmp-top">
        <strong>Compare draft and live</strong>
        <div className="chip-row" role="tablist" aria-label="Page">
          {pages.map(([p, title]) => <button key={p} type="button" role="tab" aria-selected={p === path}
                                              className={`chip${p === path ? " active" : ""}`} onClick={() => setPath(p)}>{title}</button>)}
        </div>
        <div className="chip-row cmp-toggle" role="tablist" aria-label="Side">
          {(["draft", "live"] as const).map((s) => <button key={s} type="button" role="tab" aria-selected={side === s}
                                                       className={`chip${side === s ? " active" : ""}`} onClick={() => setSide(s)}>{s === "draft" ? "Draft" : "Live"}</button>)}
        </div>
        <span className="ar-spacer" />
        <button type="button" className="btn small" onClick={onClose} aria-label="Close"><X size={16} aria-hidden /></button>
      </header>
      <div className={`cmp-cols show-${side}`}>
        <Column appId={appId} side={draft} page={draftPage} other={liveIds} />
        <Column appId={appId} side={live} page={livePage} other={draftIds} />
      </div>
    </div>
  );
}
