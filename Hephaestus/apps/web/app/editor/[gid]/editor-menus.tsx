"use client";
/**
 * The editor's two menus (drawing only - graph-editor.tsx does the work):
 *   ActionsMenu - the "Actions" button in the canvas toolbar: publish, clone, open an old version, download.
 *   BlockMenu   - right-click on a block (or on the empty canvas): open, rename, replace, copy, duplicate, ...
 * Styles: the `.ge-menu*` classes in app/material.css.
 */
import { ChevronDown } from "lucide-react";
import { useEffect, useRef, useState } from "react";

import type { GraphVersion, NodeTypeSpec } from "@/lib/api";

const MAC = typeof navigator !== "undefined" && /Mac|iPhone|iPad/.test(navigator.platform);
const MOD = MAC ? "⌘" : "Ctrl";
const ALT = MAC ? "⌥" : "Alt";

/** Keyboard shortcuts, shown in the menu and handled in graph-editor.tsx. */
export const SHORTCUTS: Record<string, string> = {
  open: "Enter", chat: `${ALT} I`, execute: "Shift Enter", rename: "F2", replace: "R", deactivate: "D", pin: "P",
  copy: `${MOD} C`, paste: `${MOD} V`, duplicate: `${MOD} D`, tidy: `${ALT} T`, group: `${MOD} G`,
  selectAll: `${MOD} A`, clear: "Esc", delete: "Del",
};

/** Closes a menu on a click outside it or on Escape. */
function useDismiss(ref: React.RefObject<HTMLElement | null>, onClose: () => void) {
  useEffect(() => {
    const down = (e: MouseEvent) => { if (ref.current && !ref.current.contains(e.target as Node)) onClose(); };
    const key = (e: KeyboardEvent) => { if (e.key === "Escape") { e.stopPropagation(); onClose(); } };
    document.addEventListener("mousedown", down);
    document.addEventListener("keydown", key, true);
    return () => { document.removeEventListener("mousedown", down); document.removeEventListener("keydown", key, true); };
  }, [ref, onClose]);
}

type ItemProps = { label: string; shortcut?: string; onClick: () => void; disabled?: boolean; danger?: boolean;
  hint?: string };

function Item({ label, shortcut, onClick, disabled, danger, hint }: ItemProps) {
  return (
    <button type="button" role="menuitem" className={`ge-menu-item${danger ? " danger" : ""}`} disabled={disabled}
            title={hint} onClick={onClick}>
      <span>{label}</span>
      {shortcut && <kbd className="ge-menu-kbd">{shortcut}</kbd>}
    </button>
  );
}

const Divider = () => <div className="ge-menu-divider" role="separator" />;

// ------------------------------------------------------------------------------------------------ Actions

export function ActionsMenu({ canEdit, readOnly, busy, onPublish, onClone, onLoadVersions, onOpenVersion,
  onDownload, onRestore, onMcp }: {
  onMcp?: () => void;                                 // "Use in Claude (MCP)…"
  canEdit: boolean;
  readOnly: boolean;                                  // viewing an old version
  busy: boolean;
  onPublish: () => void;
  onClone: () => void;
  onLoadVersions: () => Promise<GraphVersion[]>;
  onOpenVersion: (version: number) => void;
  onDownload: () => void;
  onRestore?: () => void;
}) {
  const [open, setOpen] = useState(false);
  const [versions, setVersions] = useState<GraphVersion[] | null>(null);
  const [versionError, setVersionError] = useState("");
  const [showVersions, setShowVersions] = useState(false);
  const ref = useRef<HTMLDivElement>(null);
  useDismiss(ref, () => { setOpen(false); setShowVersions(false); });

  function pick(action: () => void) {
    setOpen(false);
    setShowVersions(false);
    action();
  }

  async function toggleVersions() {
    setShowVersions((v) => !v);
    if (versions !== null) return;
    try {
      setVersions((await onLoadVersions()).slice().sort((a, b) => b.version - a.version));   // newest first
    } catch (error) {
      setVersionError(error instanceof Error ? error.message : "Could not load the versions.");
    }
  }

  return (
    <div className="ge-menu-anchor" ref={ref}>
      <button type="button" className="ge-tool" aria-haspopup="menu" aria-expanded={open} disabled={busy}
              onClick={() => setOpen((v) => !v)} title="Publish, clone, open an old version or download this workflow">
        <span>Actions</span><ChevronDown size={16} aria-hidden />
      </button>
      {open && (
        <div className="ge-menu ge-menu-down" role="menu" aria-label="Workflow actions">
          {readOnly && onRestore && (
            <Item label="Restore this version" onClick={() => pick(onRestore)}
                  hint="Make this old version the current one again (saved as a new version - nothing is lost)" />
          )}
          {!readOnly && (
            <Item label="Publish version" onClick={() => pick(onPublish)} disabled={!canEdit}
                  hint="Save, then make this version live: its triggers and web addresses use it" />
          )}
          <Item label="Clone to new workflow" onClick={() => pick(onClone)} disabled={!readOnly && !canEdit}
                hint="A copy of the saved workflow, as a new workflow you can change freely" />
          <Item label={`Open version in new tab ${showVersions ? "▴" : "▾"}`} onClick={() => void toggleVersions()}
                hint="Look at an older saved version without changing anything" />
          {showVersions && (
            <div className="ge-menu-sub" role="group" aria-label="Saved versions">
              {versionError && <p className="ge-menu-note">{versionError}</p>}
              {versions === null && !versionError && <p className="ge-menu-note">Loading…</p>}
              {versions?.length === 0 && <p className="ge-menu-note">No saved versions yet.</p>}
              {versions?.map((v) => (
                <Item key={v.version} label={`Version ${v.version}`}
                      shortcut={new Date(v.created_at).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" })}
                      onClick={() => pick(() => onOpenVersion(v.version))} />
              ))}
            </div>
          )}
          <Divider />
          {!readOnly && onMcp && (
            <Item label="Use in Claude (MCP)…" onClick={() => pick(onMcp)}
                  hint="Let Claude Code or other MCP apps run this workflow as a tool" />
          )}
          <Item label="Download" onClick={() => pick(onDownload)} hint="Save this workflow as a .json file" />
        </div>
      )}
    </div>
  );
}

// ------------------------------------------------------------------------------------------------ block menu

export type BlockAction =
  | "open" | "chat" | "execute" | "rename" | "replace" | "deactivate" | "pin" | "copy" | "paste" | "duplicate"
  | "tidy" | "group" | "selectAll" | "clear" | "delete";

export function BlockMenu({ x, y, count, label, canEdit, canPaste, onAction, onRename, specs, onReplace, onClose,
  initialMode = "menu", allOff = false, allPinned = false, allGrouped = false }: {
  initialMode?: "menu" | "rename" | "replace";      // F2 / R open the menu straight on rename / replace
  allOff?: boolean;                                  // every chosen block is off -> "Activate"
  allPinned?: boolean;                               // ... pinned -> "Unpin"
  allGrouped?: boolean;                              // ... in a group -> "Ungroup"
  x: number;
  y: number;
  count: number;                                     // blocks it applies to (0 = the empty canvas)
  label: string;                                     // the right-clicked block's name
  canEdit: boolean;
  canPaste: boolean;
  onAction: (action: BlockAction) => void;
  onRename: (name: string) => void;
  specs: NodeTypeSpec[];                             // block types a block can be replaced with
  onReplace: (type: string) => void;
  onClose: () => void;
}) {
  const [mode, setMode] = useState<"menu" | "rename" | "replace">(initialMode);
  const [name, setName] = useState(label);
  const [search, setSearch] = useState("");
  const ref = useRef<HTMLDivElement>(null);
  useDismiss(ref, onClose);

  // keep the menu on screen
  const [pos, setPos] = useState({ left: x, top: y });
  useEffect(() => {
    const box = ref.current?.getBoundingClientRect();
    if (!box) return;
    setPos({ left: Math.max(8, Math.min(x, window.innerWidth - box.width - 8)),
             top: Math.max(8, Math.min(y, window.innerHeight - box.height - 8)) });
  }, [x, y, mode]);

  const one = count === 1;
  const some = count > 0;
  const act = (a: BlockAction) => () => { onAction(a); onClose(); };
  const term = search.trim().toLowerCase();

  return (
    <div ref={ref} className="ge-menu ge-menu-float" role="menu" style={pos}
         aria-label={some ? `Actions for ${one ? label : `${count} blocks`}` : "Canvas actions"}
         onContextMenu={(e) => e.preventDefault()}>
      {mode === "rename" && (
        <form className="ge-menu-form" onSubmit={(e) => { e.preventDefault(); if (name.trim()) onRename(name.trim()); onClose(); }}>
          <label className="ge-menu-note" htmlFor="ge-rename">New name</label>
          <input id="ge-rename" className="nf-input" value={name} autoFocus maxLength={200}
                 onChange={(e) => setName(e.target.value)} />
          <button type="submit" className="ge-primary" disabled={!name.trim()}>Rename</button>
        </form>
      )}
      {mode === "replace" && (
        <div className="ge-menu-form">
          <label className="ge-menu-note" htmlFor="ge-replace">Replace “{label}” with…</label>
          <input id="ge-replace" className="nf-input" value={search} autoFocus placeholder="Search blocks"
                 onChange={(e) => setSearch(e.target.value)} />
          <p className="ge-menu-note">Its connections stay where they fit; its settings start empty.</p>
          <div className="ge-menu-list">
            {specs.filter((s) => !term || `${s.display_name} ${s.type}`.toLowerCase().includes(term)).map((s) => (
              <Item key={s.type} label={s.display_name} onClick={() => { onReplace(s.type); onClose(); }} />
            ))}
          </div>
        </div>
      )}
      {mode === "menu" && (
        <>
          {some && (
            <>
              <Item label="Open" shortcut={SHORTCUTS.open} onClick={act("open")} disabled={!one} />
              <Item label="Add to chat" shortcut={SHORTCUTS.chat} onClick={act("chat")}
                    hint="Put this block into the assistant's message box, to ask about it or change it" />
              <Item label="Execute step" shortcut={SHORTCUTS.execute} onClick={act("execute")} disabled={!canEdit || !one}
                    hint="Save, then run this block and the blocks that lead to it - not the rest" />
              <Divider />
              <Item label="Rename" shortcut={SHORTCUTS.rename} onClick={() => setMode("rename")} disabled={!canEdit || !one} />
              <Item label="Replace" shortcut={SHORTCUTS.replace} onClick={() => setMode("replace")} disabled={!canEdit || !one} />
              <Item label={allOff ? "Activate" : "Deactivate"} shortcut={SHORTCUTS.deactivate} onClick={act("deactivate")}
                    disabled={!canEdit}
                    hint={allOff ? "Turn back on" : "Skip in runs: the data coming in goes on to the next block unchanged"} />
              <Item label={allPinned ? "Unpin" : "Pin"} shortcut={SHORTCUTS.pin} onClick={act("pin")} disabled={!canEdit}
                    hint={allPinned ? "Run this block again in test runs"
                      : "Keep this block's result from the run shown: test runs from the editor reuse it (live runs don't)"} />
              <Divider />
              <Item label="Copy" shortcut={SHORTCUTS.copy} onClick={act("copy")} />
              <Item label="Duplicate" shortcut={SHORTCUTS.duplicate} onClick={act("duplicate")} disabled={!canEdit} />
              <Divider />
            </>
          )}
          {!some && (
            <>
              <Item label="Paste" shortcut={SHORTCUTS.paste} onClick={act("paste")} disabled={!canEdit || !canPaste} />
              <Divider />
            </>
          )}
          <Item label="Tidy up workflow" shortcut={SHORTCUTS.tidy} onClick={act("tidy")} disabled={!canEdit} />
          {some && <Item label={allGrouped ? "Ungroup" : "Group blocks"} shortcut={SHORTCUTS.group} onClick={act("group")}
                         disabled={!canEdit} hint="A labelled frame around blocks - it doesn't change how they run" />}
          <Item label="Select all" shortcut={SHORTCUTS.selectAll} onClick={act("selectAll")} />
          <Item label="Clear selection" shortcut={SHORTCUTS.clear} onClick={act("clear")} />
          {some && (
            <>
              <Divider />
              <Item label={one ? "Delete" : `Delete ${count} blocks`} shortcut={SHORTCUTS.delete} onClick={act("delete")}
                    disabled={!canEdit} danger />
            </>
          )}
        </>
      )}
    </div>
  );
}
