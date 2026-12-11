"use client";
/**
 * Editor page - /editor/[gid]
 *
 * Layout:  top bar (back link, title, view tabs)
 *          + the canvas (./graph-editor.tsx) and/or the Hephaestus chat (./hephaestus-chat.tsx).
 *
 * Data flow between the two panels:
 *   canvas  ──onGraphChange──▶ canvasGraph   ──▶ Hephaestus (so the AI knows what is on the board)
 *   Hephaestus ──onApplyGraph──▶  aiAppliedGraph ──▶ canvas  (draws the AI's suggestion)
 *
 * Styles: the `.ep-*` classes in app/globals.css.
 */
import { Columns2, MessageSquare, Share2, Workflow } from "lucide-react";
import Link from "next/link";
import { use, useEffect, useState } from "react";
import ShareDialog from "@/components/share-dialog";
import ThemeToggle from "@/components/theme-toggle";
import type { GraphDefinition } from "@/lib/api";
import GraphEditor from "./graph-editor";
import HephaestusChat from "./hephaestus-chat";
import { toGraphDefinition, type AgentGraph } from "./hephaestus-api";

type View = "canvas" | "split" | "chat";

/** The three view buttons in the top bar. */
const VIEWS: { id: View; label: string; icon: typeof Workflow }[] = [
  { id: "canvas", label: "Canvas", icon: Workflow },
  { id: "split", label: "Split", icon: Columns2 },
  { id: "chat", label: "Assistant", icon: MessageSquare },
];
const NARROW = "(max-width: 899px)";   // below this, canvas and assistant take turns instead of sharing the screen

export default function Page({ params }: { params: Promise<{ gid: string }> }) {
  const { gid } = use(params);
  const [view, setView] = useState<View>("split");
  const [canvasGraph, setCanvasGraph] = useState<GraphDefinition | null>(null);       // latest canvas state
  const [aiAppliedGraph, setAiAppliedGraph] = useState<GraphDefinition | null>(null); // last AI suggestion
  const [lastAction, setLastAction] = useState("");
  const [runRequest, setRunRequest] = useState(0);  // "▶ Run" pressed in the chat -> the canvas runs (any view)
  const [narrow, setNarrow] = useState(false);
  const [sharing, setSharing] = useState(false);
  const [chatDraft, setChatDraft] = useState<{ text: string; n: number } | null>(null);  // right-click > Add to chat
  // ?version=N (Actions > Open version in new tab): that old version, read-only. Read before the editor loads.
  const [versionView, setVersionView] = useState<number | null | undefined>(undefined);
  useEffect(() => {
    const raw = Number(new URLSearchParams(window.location.search).get("version"));
    setVersionView(Number.isInteger(raw) && raw > 0 ? raw : null);
  }, []);
  useEffect(() => {
    const query = window.matchMedia(NARROW);
    const apply = () => setNarrow(query.matches);
    apply();
    query.addEventListener("change", apply);
    return () => query.removeEventListener("change", apply);
  }, []);
  const effectiveView: View = narrow && view === "split" ? "canvas" : view;

  /** Called when the Hephaestus suggests a workflow: draw it on the canvas. */
  function applyGraph(graph: AgentGraph) {
    setAiAppliedGraph(toGraphDefinition(graph));
    setLastAction("Canvas modified by AI Agent");
  }

  /** A block's details into the assistant's message box; the assistant comes into view. */
  function addToChat(text: string) {
    setChatDraft((d) => ({ text, n: (d?.n ?? 0) + 1 }));
    if (effectiveView === "canvas") setView(narrow ? "chat" : "split");
  }

  const showCanvas = effectiveView !== "chat";
  const showChat = effectiveView !== "canvas";

  return (
    <div className="ep-root">
      <header className="ep-header">
        <div className="ep-header-left">
          <Link href="/build" className="ep-back md-interactive" aria-label="Back to workflows">←<span>Workflows</span></Link>
          <span className="ep-title">Hephaestus Studio</span>
          <span className="ep-pill" title="Workflow ID">#{gid}</span>
          {lastAction && <span className="ep-pill ok">✨ {lastAction}</span>}
        </div>
        <div className="ep-header-right">
          <div className="ep-tabs" role="group" aria-label="View">
            {VIEWS.filter((v) => !(narrow && v.id === "split")).map((v) => {
              const Icon = v.icon;
              const on = effectiveView === v.id;
              return (
                <button key={v.id} type="button" className={`ep-tab${on ? " active" : ""}`}
                        aria-pressed={on} onClick={() => setView(v.id)}>
                  <Icon size={16} aria-hidden /><span>{v.label}</span>
                </button>
              );
            })}
          </div>
          <button type="button" className="ep-tab" onClick={() => setSharing(true)} aria-haspopup="dialog">
            <Share2 size={16} aria-hidden /><span>Share</span>
          </button>
          <ThemeToggle />
        </div>
      </header>
      {sharing && <ShareDialog graphId={gid} onClose={() => setSharing(false)} />}

      <div className="ep-body">
        {/* the canvas stays loaded (hidden) in the Hephaestus-only view, so Hephaestus changes are saved and Run works */}
        <div className={`ep-canvas${effectiveView === "split" ? " split" : ""}`} hidden={!showCanvas}>
          {versionView !== undefined && (
            <GraphEditor graphId={gid} externalGraph={aiAppliedGraph} onGraphChange={setCanvasGraph} runRequest={runRequest}
                         versionView={versionView} onAddToChat={addToChat} />
          )}
        </div>
        {showChat && (
          <div className={`ep-chat${effectiveView === "split" ? " split" : ""}`}>
            <HephaestusChat gid={gid} currentCanvasGraph={canvasGraph} onApplyGraph={applyGraph}
                         onRun={() => setRunRequest((n) => n + 1)} draft={chatDraft} />
          </div>
        )}
      </div>
    </div>
  );
}
