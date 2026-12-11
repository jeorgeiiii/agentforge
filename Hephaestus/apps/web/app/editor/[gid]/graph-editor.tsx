"use client";

import {
  addEdge,
  Background,
  Controls,
  Handle,
  MiniMap,
  Panel,
  Position,
  ReactFlow,
  ReactFlowProvider,
  useEdgesState,
  useNodesState,
  useReactFlow,
  ViewportPortal,
  type Connection,
  type Edge,
  type Node,
  type NodeProps,
} from "@xyflow/react";
import { CircleAlert, Maximize2, Network, PanelLeftClose, PanelLeftOpen, RotateCw } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";

import {
  duplicateGraph,
  getGraph,
  getRunDetails,
  listCredentials,
  listGraphVersions,
  listNodeTypes,
  publishGraph,
  rollbackGraph,
  startRun,
  updateGraph,
  validateNodeConfig,
  type BlockGroup,
  type CredentialSummary,
  type McpSettings,
  type SkillChoice,
  type GraphDefinition,
  type GraphEdge,
  type NodeType,
  type NodeTypeSpec,
} from "@/lib/api";
import { cleanDefinition, defaultConfigFor, withDraftKeys } from "@/lib/block-defaults";
import { friendlyGraphErrors } from "@/lib/friendly-errors";
import { ActionsMenu, BlockMenu, type BlockAction } from "./editor-menus";
import McpPanel from "./mcp-panel";
import SkillsPicker from "./skills-picker";

/** The AI Agent's skills have their own picker (skills-picker.tsx), not the generic form field. */
function withoutSkills(schema: NodeTypeSpec["parameters"]): NodeTypeSpec["parameters"] {
  const properties = { ...((schema as { properties?: Record<string, unknown> }).properties ?? {}) };
  delete properties.skills;
  return { ...schema, properties } as NodeTypeSpec["parameters"];
}
import { BUTTON_HELP, nodeHelp } from "@/lib/help";
import { roleHelp, useRole } from "@/lib/roles";
import NodeForm from "./node-form";
import RunDialog, { findInputNames } from "./run-dialog";
import RunResult from "./run-result";
import { layeredLayout } from "./auto-layout";
import { useTheme } from "@/lib/theme";

// Canvas colours per theme (React Flow takes plain colour values, not CSS variables).
const CANVAS = {
  dark: { bg: "#16181f", dots: "#2b3040", edge: "#5b6478", mini: "#1c1f2a", mask: "rgba(0, 0, 0, 0.45)",
          selected: "#ffffff", miniBorder: "#2f3446", miniShadow: "0 6px 20px rgba(0, 0, 0, 0.45)" },
  light: { bg: "#F4F5F8", dots: "#CBD0DA", edge: "#8A91A5", mini: "#FFFFFF", mask: "rgba(30, 35, 56, 0.12)",
           selected: "#1E2338", miniBorder: "#E2E5EB", miniShadow: "0 6px 20px rgba(30, 35, 56, 0.12)" },
} as const;

// runStatus: set while a run started from the editor is shown (block turns green / red); never saved.
// disabled = Deactivate; pin = Pin (its result, used by editor test runs) - both saved with the block.
type NodeData = { label: string; nodeType: NodeType; config: Record<string, unknown>; runStatus?: string;
  disabled?: boolean; pin?: { value: unknown } };
type FlowNode = Node<NodeData, "agent">;

const HIDDEN_TYPES = new Set(["trigger", "output"]); // legacy aliases kept only for old graphs
const CATEGORY_ORDER = ["trigger", "ai", "flow", "data", "integration", "core"];
const CATEGORY_TITLES: Record<string, string> = {
  trigger: "How it starts", ai: "AI helpers", flow: "Decide & wait", data: "Work with information",
  integration: "Other apps & websites", core: "Basics",
};
const CATEGORY_COLORS: Record<string, string> = {
  trigger: "#059669", ai: "#6366f1", flow: "#ea580c", data: "#3b82f6", integration: "#0891b2", core: "#10b981",
};

/** A string that changes whenever something that gets saved changes (name, blocks, settings, lines, positions). */
function snapshotKey(name: string, description: string, nodes: FlowNode[], edges: Edge[], groups: BlockGroup[] = [],
                     mcp: McpSettings | null = null): string {
  return JSON.stringify([name, description, mcp,
    nodes.map((n) => [n.id, n.data.nodeType, n.data.label, n.data.config, Math.round(n.position.x), Math.round(n.position.y),
                      !!n.data.disabled, n.data.pin ?? null]),
    edges.map((e) => [e.source, e.target, e.sourceHandle ?? null]), groups]);
}

/** Node specs from the API, shared with the custom node renderer. */
const SpecsContext = createContext<Record<string, NodeTypeSpec>>({});

function outputsOf(spec: NodeTypeSpec | undefined, config: Record<string, unknown>): string[] {
  if (!spec) return ["main"];
  if (spec.type === "switch") {
    const cases = Array.isArray(config.cases) ? (config.cases as { id?: unknown }[]) : [];
    return [...cases.map((c) => String(c?.id ?? "")).filter(Boolean), "default"];
  }
  return spec.outputs.length ? spec.outputs : ["main"];
}

/** Block height on the canvas (multi-output blocks grow with their outputs); used by the automatic layout. */
function nodeHeight(spec: NodeTypeSpec | undefined, config: Record<string, unknown>): number {
  const outs = outputsOf(spec, config);
  return outs.length > 1 ? Math.max(64, outs.length * 24 + 22) : 64;
}

/** Positions for every block: the saved ones, or an automatic left-to-right layout when any are missing
 *  (graphs from the assistant or the API arrive without positions). */
function autoPositions(definition: GraphDefinition, specs: Record<string, NodeTypeSpec>) {
  const saved = definition.positions ?? {};
  if (definition.nodes.length && definition.nodes.every((n) => saved[n.id])) return saved;
  return layeredLayout(
    definition.nodes.map((n) => ({ id: n.id, height: nodeHeight(specs[n.type], n.config || {}), outputs: outputsOf(specs[n.type], n.config || {}) })),
    (definition.edges ?? []).map((e) => ({ source: e.source, target: e.target,
      sourceHandle: e.sourceHandle ?? (e as { source_handle?: string }).source_handle ?? null })),
  );
}

function toFlowNodes(definition: GraphDefinition, specs: Record<string, NodeTypeSpec>): FlowNode[] {
  const positions = autoPositions(definition, specs);
  return definition.nodes.map((node) => ({
    id: node.id,
    type: "agent",
    position: positions[node.id] ?? { x: 0, y: 0 },
    data: { label: node.label || specs[node.type]?.display_name || node.id, nodeType: node.type, config: node.config || {},
            ...(node.disabled === true ? { disabled: true } : {}),
            ...("pinned" in node ? { pin: { value: node.pinned } } : {}) },
  }));
}

/** Branch labels on lines ("true", "approved"…) as small readable chips. */
const EDGE_LABEL = { labelBgPadding: [8, 4] as [number, number], labelBgBorderRadius: 8, labelShowBg: true };

function toFlowEdges(edges: GraphEdge[] = []): Edge[] {
  return edges.map((edge, index) => {
    const handle = edge.sourceHandle ?? (edge as { source_handle?: string }).source_handle ?? null;
    return {
      id: `edge-${index}-${edge.source}-${handle ?? "main"}-${edge.target}`,
      source: edge.source,
      target: edge.target,
      sourceHandle: handle && handle !== "main" ? handle : null,
      label: handle && handle !== "main" ? handle : undefined,
      ...EDGE_LABEL,
      animated: true,
    };
  });
}

const CATEGORY_ICONS: Record<string, string> = {
  trigger: "⚡", ai: "✦", flow: "⑂", data: "▤", integration: "⇄", core: "●",
};

function AgentNode({ data, selected }: NodeProps<FlowNode>) {
  const specs = useContext(SpecsContext);
  const spec = specs[data.nodeType];
  const category = spec?.category ?? "core";
  const color = CATEGORY_COLORS[category] ?? "#6366f1";
  const outputs = outputsOf(spec, data.config);
  const isEntry = spec?.is_entry ?? (data.nodeType === "start" || data.nodeType === "trigger");
  const isEnd = spec?.is_end ?? (data.nodeType === "end" || data.nodeType === "output");
  const multi = outputs.length > 1;
  const handleStyle = { background: color, width: 11, height: 11, border: "2px solid var(--background)" };

  return (
    <div
      className={`af-node${selected ? " selected" : ""}${isEntry ? " entry" : ""}${data.runStatus ? ` run-${data.runStatus}` : ""}${data.disabled ? " off" : ""}`}
      title={data.disabled ? "Turned off: skipped in runs, its input goes on unchanged" : undefined}
      style={{
        ["--node-color" as string]: color,
        paddingRight: multi ? 76 : undefined,
        minHeight: multi ? outputs.length * 24 + 22 : undefined,
      }}
    >
      {!isEntry && <Handle type="target" position={Position.Left} style={handleStyle} />}
      <div className="af-node-row">
        <span className="af-node-icon" aria-hidden="true">{CATEGORY_ICONS[category] ?? "●"}</span>
        <div className="af-node-text">
          <span className="af-node-type">{spec?.display_name ?? data.nodeType}</span>
          <strong className="af-node-name">{data.label}</strong>
        </div>
      </div>
      {(data.disabled || data.pin) && (
        <div className="af-node-badges">
          {data.disabled && <span className="af-badge">Off</span>}
          {data.pin && <span className="af-badge pin" title="Pinned: test runs from the editor use the saved result">📌 Pinned</span>}
        </div>
      )}
      {!isEnd && !multi && <Handle type="source" position={Position.Right} style={handleStyle} />}
      {!isEnd && multi && outputs.map((output, index) => {
        const top = `${((index + 1) / (outputs.length + 1)) * 100}%`;
        return (
          <div key={output}>
            <span className="af-node-port" style={{ top }}>{output}</span>
            <Handle id={output} type="source" position={Position.Right} style={{ ...handleStyle, top }} />
          </div>
        );
      })}
    </div>
  );
}

const nodeTypes = { agent: AgentNode };

/** Groups as saved, minus blocks that no longer exist (and groups left empty). */
function cleanGroups(raw: unknown, nodes: { id: string }[]): BlockGroup[] {
  if (!Array.isArray(raw)) return [];
  const ids = new Set(nodes.map((n) => n.id));
  return raw.flatMap((g) => {
    const group = g as Partial<BlockGroup>;
    const nodeIds = Array.isArray(group.nodeIds) ? group.nodeIds.filter((id) => ids.has(id)) : [];
    return nodeIds.length && typeof group.id === "string"
      ? [{ id: group.id, label: String(group.label ?? "Group").slice(0, 80), nodeIds }] : [];
  });
}

/** Copied blocks (Copy / Paste), shared by every editor tab of this page. */
type Clip = { nodes: FlowNode[]; edges: Edge[] };
const CLIP_KIND = "hephaestus-blocks";

function newEdge(source: string, target: string, sourceHandle?: string | null): Edge {
  const handle = sourceHandle && sourceHandle !== "main" ? sourceHandle : null;
  return { id: `edge-${crypto.randomUUID().slice(0, 8)}`, source, target, sourceHandle: handle,
           label: handle ?? undefined, ...EDGE_LABEL, animated: true };
}

/** Typing in a text box must not trigger canvas shortcuts. */
function typingIn(target: EventTarget | null): boolean {
  const el = target as HTMLElement | null;
  return !!el && (el.isContentEditable || ["INPUT", "TEXTAREA", "SELECT"].includes(el.tagName));
}

function GraphEditorCanvas({
  graphId,
  externalGraph,
  onGraphChange,
  runRequest = 0,
  versionView = null,
  onAddToChat,
}: {
  graphId: string;
  externalGraph?: GraphDefinition | null;
  onGraphChange?: (definition: GraphDefinition) => void;
  runRequest?: number;
  versionView?: number | null;                        // show this old saved version, read-only
  onAddToChat?: (text: string) => void;               // "Add to chat": a block's details into the assistant's box
}) {
  const theme = useTheme();
  const canvas = CANVAS[theme];
  const [specs, setSpecs] = useState<Record<string, NodeTypeSpec>>({});
  const [nodes, setNodes, onNodesChange] = useNodesState<FlowNode>([]);
  const [edges, setEdges, onEdgesChange] = useEdgesState<Edge>([]);
  const [groups, setGroups] = useState<BlockGroup[]>([]);   // labelled frames around blocks (visual only)
  const [mcpSettings, setMcpSettings] = useState<McpSettings | null>(null);   // "Expose as MCP tool"
  const [workspaceId, setWorkspaceId] = useState<number | null>(null);
  const [publishedCurrent, setPublishedCurrent] = useState(false);   // the saved version is the published one
  const [mcpOpen, setMcpOpen] = useState(false);
  const [selectedId, setSelectedId] = useState<string>();
  const [graphName, setGraphName] = useState("Agent Workflow");
  const [description, setDescription] = useState("");
  const [credentials, setCredentials] = useState<CredentialSummary[]>([]);
  const [search, setSearch] = useState("");
  const [rawMode, setRawMode] = useState(false);
  const [rawText, setRawText] = useState("{}");
  const [nodeErrors, setNodeErrors] = useState<string[]>([]);
  const [notice, setNotice] = useState<{ text: string; kind: "ok" | "error" | "info" } | null>(null);
  // the notice is a toast now: it goes away by itself (errors stay longer); "Saving…" stays until the save answers
  useEffect(() => {
    if (!notice || notice.text === "Saving…") return;
    // a list of things to fix stays until clicked away; a single error 10 s; "Saved" and the like 4 s
    if (notice.kind === "error" && notice.text.includes("\n")) return;
    const timer = window.setTimeout(() => setNotice(null), notice.kind === "error" || notice.text.includes("\n") ? 10000 : 4000);
    return () => window.clearTimeout(timer);
  }, [notice]);
  const [ready, setReady] = useState(false);
  const [loadError, setLoadError] = useState("");
  const [reloadKey, setReloadKey] = useState(0);
  const [saving, setSaving] = useState(false);
  const [savedKey, setSavedKey] = useState("");          // what was last loaded or saved, to spot unsaved changes
  const [paletteOpen, setPaletteOpen] = useState(true);
  const { fitView, getNodesBounds, setViewport } = useReactFlow();
  const canvasRef = useRef<HTMLDivElement>(null);
  const router = useRouter();

  // --- load node types + graph + the graph's workspace credentials
  useEffect(() => {
    let cancelled = false;
    (async () => {
      setReady(false);
      setLoadError("");
      try {
        const [specList, graph, versions] = await Promise.all([listNodeTypes(), getGraph(Number(graphId)),
          versionView ? listGraphVersions(Number(graphId)) : Promise.resolve(null)]);
        if (cancelled) return;
        // an old version (opened from Actions > Open version in new tab) is shown read-only
        const old = versions?.find((v) => v.version === versionView);
        if (versionView && !old) throw new Error(`Version ${versionView} of this workflow was not found.`);
        const shown = old ?? graph;
        const byType = Object.fromEntries(specList.map((s) => [s.type, s]));
        setSpecs(byType);
        setGraphName(shown.name || "Agent Workflow");
        setDescription(shown.description || "");
        const loadedNodes = toFlowNodes(shown.definition, byType);
        const loadedEdges = toFlowEdges(shown.definition.edges);
        const loadedGroups = cleanGroups(shown.definition.groups, loadedNodes);
        const loadedMcp = shown.definition.mcp && typeof shown.definition.mcp === "object" ? shown.definition.mcp : null;
        setNodes(loadedNodes);
        setEdges(loadedEdges);
        setGroups(loadedGroups);
        setMcpSettings(loadedMcp);
        setWorkspaceId(graph.workspace_id ?? null);
        setPublishedCurrent(graph.published_version != null && graph.published_version === graph.version);
        setSavedKey(snapshotKey(shown.name || "Agent Workflow", shown.description || "", loadedNodes, loadedEdges,
                                loadedGroups, loadedMcp));
        listCredentials(graph.workspace_id).then((c) => !cancelled && setCredentials(c)).catch(() => undefined);
      } catch (error) {
        if (!cancelled) setLoadError(error instanceof Error ? error.message : "Could not load the workflow.");
      } finally {
        if (!cancelled) setReady(true);
      }
    })();
    return () => { cancelled = true; };
  }, [graphId, setEdges, setNodes, reloadKey, versionView]);

  // editing is allowed only once the workflow really loaded - and never on an old version
  const readOnly = versionView !== null;
  const canEdit = ready && !loadError && !readOnly;
  const dirty = canEdit && savedKey !== "" &&
    snapshotKey(graphName, description, nodes, edges, groups, mcpSettings) !== savedKey;

  // leaving with unsaved changes asks first; Ctrl/Cmd+S saves
  useEffect(() => {
    if (!dirty) return;
    const warn = (event: BeforeUnloadEvent) => { event.preventDefault(); event.returnValue = ""; };
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [dirty]);
  useEffect(() => {
    function onKey(event: KeyboardEvent) {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "s") {
        event.preventDefault();
        if (canEdit && !saving) void saveGraph();
      }
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  });

  // the blocks panel starts closed on narrow screens
  useEffect(() => { if (window.innerWidth < 1100) setPaletteOpen(false); }, []);

  /** Shows the workflow at a size people can read: the whole thing if it fits at 60% zoom or more,
   *  otherwise its beginning (the left edge) at a readable zoom - the rest is a scroll away. */
  const frame = useCallback((duration = 0) => {
    const box = canvasRef.current?.getBoundingClientRect();
    if (!box || !nodes.length) return;
    const bounds = getNodesBounds(nodes);
    const pad = 48;
    const fit = Math.min((box.width - pad * 2) / Math.max(bounds.width, 1), (box.height - pad * 2) / Math.max(bounds.height, 1));
    const zoom = Math.min(1, Math.max(0.6, fit));
    const x = fit >= 0.6 ? (box.width - bounds.width * zoom) / 2 - bounds.x * zoom : pad + 24 - bounds.x * zoom;
    const y = (box.height - bounds.height * zoom) / 2 - bounds.y * zoom;
    void setViewport({ x, y, zoom }, { duration });
  }, [nodes, getNodesBounds, setViewport]);

  // frame the workflow once it has loaded (after the blocks have been measured)
  const framed = useRef(false);
  useEffect(() => {
    if (!canEdit || framed.current || !nodes.length || !nodes.every((n) => n.measured?.width)) return;
    framed.current = true;
    frame();
  }, [canEdit, nodes, frame]);

  /** Re-arranges every block left to right in flow order, then frames the view. */
  function tidyUp() {
    const positions = autoPositions({ ...definition, positions: {} }, specs);
    setNodes((current) => current.map((node) => ({ ...node, position: positions[node.id] ?? node.position })));
    window.setTimeout(() => frame(400), 30);
  }

  const selectedNode = nodes.find((node) => node.id === selectedId);
  const selectedSpec = selectedNode ? specs[selectedNode.data.nodeType] : undefined;

  useEffect(() => {
    setRawText(selectedNode ? JSON.stringify(selectedNode.data.config, null, 2) : "{}");
    setNodeErrors([]);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedId]);

  // --- validate the selected node's settings against the API (debounced)
  const selectedConfig = selectedNode?.data.config;
  const selectedType = selectedNode?.data.nodeType;
  useEffect(() => {
    if (!selectedType || !selectedConfig) return;
    const timer = setTimeout(() => {
      validateNodeConfig(selectedType, selectedConfig)
        .then((result) => setNodeErrors(result.errors))
        .catch(() => undefined);
    }, 400);
    return () => clearTimeout(timer);
  }, [selectedType, selectedConfig]);

  const definition = useMemo<GraphDefinition>(() => ({
    nodes: nodes.map((node) => ({ id: node.id, type: node.data.nodeType, label: node.data.label, config: node.data.config,
                                  ...(node.data.disabled ? { disabled: true } : {}),
                                  ...(node.data.pin ? { pinned: node.data.pin.value } : {}) })),
    edges: edges.map(({ source, target, sourceHandle }) => (sourceHandle ? { source, target, sourceHandle } : { source, target })),
    ...(groups.length ? { groups } : {}),
    ...(mcpSettings ? { mcp: mcpSettings } : {}),
  }), [edges, nodes, groups, mcpSettings]);

  useEffect(() => { onGraphChange?.(definition); }, [definition, onGraphChange]);

  // a deleted block leaves its group (and an empty group goes away)
  useEffect(() => {
    setGroups((current) => {
      const cleaned = cleanGroups(current, nodes);
      const same = cleaned.length === current.length && cleaned.every((g, i) => g.nodeIds.length === current[i].nodeIds.length);
      return same ? current : cleaned;
    });
  }, [nodes]);

  // Apply canvas modifications generated by the AI Hephaestus
  useEffect(() => {
    if (externalGraph && Array.isArray(externalGraph.nodes) && externalGraph.nodes.length > 0) {
      // a drafted Slack/AI/... block gets the obvious saved key, also in place of a made-up one ("groq_key"),
      // and so do its tools (same rule as dropping a new block)
      const drawn = toFlowNodes(externalGraph, specs).map((node) => {
        const config = (node.data.config ?? {}) as Record<string, unknown>;
        const keyed = withDraftKeys(config, specs[node.data.nodeType], specs, credentials);
        return keyed === config ? node : { ...node, data: { ...node.data, config: keyed } };
      });
      setNodes(drawn);
      setEdges(toFlowEdges(externalGraph.edges));
      setGroups((current) => cleanGroups(externalGraph.groups ?? current, drawn));
      setNotice({ text: "Canvas updated by the assistant - saving…", kind: "info" });
      framed.current = false;   // frame the new workflow once it is drawn
      setPendingAutoSave(true);   // saved right after React has drawn the new blocks (effect below)
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [externalGraph, setEdges, setNodes]);

  const onConnect = useCallback((connection: Connection) => {
    setEdges((current) => addEdge({
      ...connection, animated: true, label: connection.sourceHandle ?? undefined, ...EDGE_LABEL,
    }, current));
  }, [setEdges]);

  function updateNode(id: string, patch: Partial<NodeData>) {
    setNodes((current) => current.map((node) => (node.id === id ? { ...node, data: { ...node.data, ...patch } } : node)));
  }

  function addNode(spec: NodeTypeSpec) {
    if (spec.is_entry && nodes.some((node) => specs[node.data.nodeType]?.is_entry)) {
      setNotice({ text: "This workflow already has a start block. To change it: right-click it › Replace (or press R), "
                        + "or delete it first.", kind: "error" });
      return;
    }
    const id = `${spec.type}-${crypto.randomUUID().slice(0, 6)}`;
    let position = { x: 120 + (nodes.length % 3) * 240, y: 120 + Math.floor(nodes.length / 3) * 150 };
    // A new step joins the flow by itself, just before End (like adding a line to a list): no one has to know about
    // dragging connections. Only when the place is obvious: one End block with at most one line into it.
    const ends = nodes.filter((n) => specs[n.data.nodeType]?.is_end ?? n.data.nodeType === "end");
    const end = ends.length === 1 ? ends[0] : undefined;
    const into = end ? edges.filter((e) => e.target === end.id) : [];
    const autoConnect = Boolean(end) && !spec.is_entry && !spec.is_end && into.length <= 1;
    if (autoConnect && end) {
      position = { ...end.position };
      setEdges((current) => [
        ...current.filter((e) => e !== into[0]),
        ...(into[0] ? [newEdge(into[0].source, id, into[0].sourceHandle)] : []),
        newEdge(id, end.id),
      ]);
    }
    setNodes((current) => [
      ...current.map((n) => (autoConnect && end && n.id === end.id
        ? { ...n, position: { x: n.position.x + 240, y: n.position.y } } : n)),
      { id, type: "agent", position,
        data: { label: spec.display_name, nodeType: spec.type, config: defaultConfigFor(spec, credentials) } },
    ]);
    setSelectedId(id);
    setNotice(autoConnect ? { text: `“${spec.display_name}” added before End and connected.`, kind: "ok" } : null);
  }

  /** Deleting a step in a straight line (one line in, one line out) joins its neighbours, like removing an item from
   *  a list - so nobody has to redraw the connection. Branches (several lines) are left for a person to decide. */
  function bridgesFor(ids: string[]): Edge[] {
    const gone = new Set(ids);
    return ids.flatMap((id) => {
      const into = edges.filter((e) => e.target === id);
      const out = edges.filter((e) => e.source === id);
      if (into.length !== 1 || out.length !== 1) return [];
      const [a, b] = [into[0], out[0]];
      if (gone.has(a.source) || gone.has(b.target) || edges.some((e) => e.source === a.source && e.target === b.target)) return [];
      return [newEdge(a.source, b.target, a.sourceHandle)];
    });
  }

  function deleteSelected() {
    if (!selectedId) return;
    const bridges = bridgesFor([selectedId]);
    setNodes((current) => current.filter((node) => node.id !== selectedId));
    setEdges((current) => [...current.filter((edge) => edge.source !== selectedId && edge.target !== selectedId), ...bridges]);
    setSelectedId(undefined);
  }

  // ------------------------------------------------------------------ block menu (right-click) and shortcuts
  const [menu, setMenu] = useState<{ x: number; y: number; ids: string[]; mode?: "menu" | "rename" | "replace" } | null>(null);
  const clip = useRef<Clip | null>(null);
  const isEntry = (n: FlowNode) => specs[n.data.nodeType]?.is_entry ?? (n.data.nodeType === "start");
  /** Block id -> the name people see on the canvas, so error messages name blocks the way the canvas does. */
  const blockLabels = () => Object.fromEntries(nodes.map((n) => [n.id, n.data.label || specs[n.data.nodeType]?.display_name || n.id]));

  /** The blocks an action applies to: the selected ones, or the one right-clicked. */
  const selectedIds = () => nodes.filter((n) => n.selected).map((n) => n.id);

  function selectOnly(ids: string[]) {
    const set = new Set(ids);
    setNodes((current) => current.map((n) => (n.selected === set.has(n.id) ? n : { ...n, selected: set.has(n.id) })));
  }

  function openMenuAt(event: { clientX: number; clientY: number; preventDefault: () => void }, node?: FlowNode) {
    event.preventDefault();
    let ids: string[] = [];
    if (node) {
      const chosen = selectedIds();
      ids = chosen.includes(node.id) ? chosen : [node.id];
      if (!chosen.includes(node.id)) selectOnly([node.id]);
    }
    setMenu({ x: event.clientX, y: event.clientY, ids });
  }

  /** Opens the menu next to a block from the keyboard (F2 = rename, R = replace). */
  function openMenuOnBlock(id: string, mode: "rename" | "replace") {
    const box = document.querySelector(`.react-flow__node[data-id="${CSS.escape(id)}"]`)?.getBoundingClientRect();
    setMenu({ x: box ? box.left : window.innerWidth / 2, y: box ? box.bottom + 6 : window.innerHeight / 3, ids: [id], mode });
  }

  /** Puts copies of blocks (and the lines between them) on the board, selected, slightly offset. */
  function insertCopies(source: Clip, offset = 48) {
    const hasEntry = nodes.some(isEntry);
    const skipped = source.nodes.filter((n) => isEntry(n) && hasEntry);
    const ids = new Map<string, string>();
    const copies: FlowNode[] = source.nodes.filter((n) => !skipped.includes(n)).map((n) => {
      const id = `${n.data.nodeType}-${crypto.randomUUID().slice(0, 6)}`;
      ids.set(n.id, id);
      return { id, type: "agent", selected: true, position: { x: n.position.x + offset, y: n.position.y + offset },
               data: { label: n.data.label, nodeType: n.data.nodeType, config: structuredClone(n.data.config) } };
    });
    const lines = source.edges.filter((e) => ids.has(e.source) && ids.has(e.target))
      .map((e) => newEdge(ids.get(e.source)!, ids.get(e.target)!, e.sourceHandle));
    setNodes((current) => [...current.map((n) => (n.selected ? { ...n, selected: false } : n)), ...copies]);
    setEdges((current) => [...current, ...lines]);
    if (skipped.length) setNotice({ text: "A workflow has exactly one start block, so it was not copied.", kind: "info" });
    else if (copies.length) setNotice({ text: `${copies.length} block${copies.length > 1 ? "s" : ""} added.`, kind: "ok" });
  }

  function clipOf(ids: string[]): Clip {
    const set = new Set(ids);
    return { nodes: nodes.filter((n) => set.has(n.id)), edges: edges.filter((e) => set.has(e.source) && set.has(e.target)) };
  }

  async function copyBlocks(ids: string[]) {
    if (!ids.length) return;
    clip.current = clipOf(ids);
    try {   // also on the system clipboard, so blocks can be pasted into another workflow tab
      const payload = { kind: CLIP_KIND, nodes: clip.current.nodes.map((n) => ({ id: n.id, type: n.data.nodeType,
        label: n.data.label, config: n.data.config, position: n.position })),
        edges: clip.current.edges.map((e) => ({ source: e.source, target: e.target, sourceHandle: e.sourceHandle ?? null })) };
      await navigator.clipboard.writeText(JSON.stringify(payload));
    } catch { /* the in-page copy still works */ }
    setNotice({ text: `Copied ${ids.length} block${ids.length > 1 ? "s" : ""}.`, kind: "ok" });
  }

  /** Blocks from copied text (Copy in this or another workflow tab); null when the text is something else. */
  function clipFromText(text: string): Clip | null {
    try {
      const data = JSON.parse(text) as { kind?: string; nodes?: { id: string; type: NodeType; label: string;
        config: Record<string, unknown>; position: { x: number; y: number } }[]; edges?: GraphEdge[] };
      if (data.kind !== CLIP_KIND || !Array.isArray(data.nodes)) return null;
      return {
        nodes: data.nodes.filter((n) => specs[n.type]).map((n) => ({ id: n.id, type: "agent",
          position: n.position ?? { x: 120, y: 120 }, data: { label: n.label, nodeType: n.type, config: n.config ?? {} } })),
        edges: (data.edges ?? []).map((e) => newEdge(e.source, e.target, e.sourceHandle)),
      };
    } catch {
      return null;
    }
  }

  /** Paste from the menu: this tab's copy; only without one, the system clipboard (the browser may ask first). */
  async function pasteBlocks() {
    if (!canEdit) return;
    if (!clip.current?.nodes.length) {
      try {
        clip.current = clipFromText(await navigator.clipboard.readText()) ?? clip.current;
      } catch { /* not allowed: nothing to paste */ }
    }
    if (clip.current?.nodes.length) insertCopies(clip.current);
    else setNotice({ text: "Nothing to paste: copy a block first (right-click > Copy, or Ctrl+C).", kind: "info" });
  }

  // Ctrl+V: the browser's paste event carries the copied text without a permission prompt
  useEffect(() => {
    function onPaste(event: ClipboardEvent) {
      if (!canEdit || typingIn(event.target) || menu) return;
      const fromText = clipFromText(event.clipboardData?.getData("text/plain") ?? "");
      const source = fromText ?? clip.current;
      if (!source?.nodes.length) return;
      event.preventDefault();
      clip.current = source;
      insertCopies(source);
    }
    window.addEventListener("paste", onPaste);
    return () => window.removeEventListener("paste", onPaste);
  });

  function deleteBlocks(ids: string[]) {
    const set = new Set(ids);
    const bridges = bridgesFor(ids);
    setNodes((current) => current.filter((n) => !set.has(n.id)));
    setEdges((current) => [...current.filter((e) => !set.has(e.source) && !set.has(e.target)), ...bridges]);
    if (selectedId && set.has(selectedId)) setSelectedId(undefined);
  }

  /** Replace: another block type in the same place - connections kept where the new block has that output. */
  function replaceBlock(id: string, type: string) {
    const node = nodes.find((n) => n.id === id);
    const spec = specs[type];
    if (!node || !spec) return;
    if (spec.is_entry && nodes.some((n) => n.id !== id && isEntry(n))) {
      setNotice({ text: "A workflow has exactly one start block. Delete the current one first.", kind: "error" });
      return;
    }
    const oldName = specs[node.data.nodeType]?.display_name;
    const outs = new Set(outputsOf(spec, {}));
    updateNode(id, { nodeType: type as NodeType, config: {},
                     label: !node.data.label || node.data.label === oldName ? spec.display_name : node.data.label });
    setEdges((current) => current.filter((e) => {
      if (e.target === id) return !spec.is_entry;
      if (e.source !== id) return true;
      return !spec.is_end && outs.has(e.sourceHandle ?? "main");
    }));
    setNotice({ text: `Replaced with ${spec.display_name}. Fill in its settings.`, kind: "info" });
  }

  function addToChat(ids: string[]) {
    if (!onAddToChat || !ids.length) return;
    const text = nodes.filter((n) => ids.includes(n.id)).map((n) => {
      const settings = JSON.stringify(n.data.config);
      return `the block "${n.data.label}" (${specs[n.data.nodeType]?.display_name ?? n.data.nodeType}, id ${n.id}` +
        `, settings ${settings.length > 600 ? settings.slice(0, 600) + "…" : settings})`;
    }).join(" and ");
    onAddToChat(`About ${text}: `);
  }

  /** Deactivate / Activate: all chosen blocks turn off, or (when they all are off) back on. Never the start block. */
  function toggleOff(ids: string[]) {
    const chosen = nodes.filter((n) => ids.includes(n.id) && !isEntry(n));
    if (!chosen.length) {
      setNotice({ text: "The start block can't be turned off.", kind: "info" });
      return;
    }
    const turnOn = chosen.every((n) => n.data.disabled);
    const set = new Set(chosen.map((n) => n.id));
    setNodes((current) => current.map((n) => (set.has(n.id)
      ? { ...n, data: { ...n.data, disabled: turnOn ? undefined : true } } : n)));
    setNotice({ text: turnOn ? `Turned on ${chosen.length} block${chosen.length > 1 ? "s" : ""}.`
      : `Turned off ${chosen.length} block${chosen.length > 1 ? "s" : ""}: skipped in runs, their input goes on unchanged.`,
      kind: "ok" });
  }

  /** Pin: keep each block's result from the run shown on the canvas; Unpin when they all are pinned. */
  async function togglePin(ids: string[]) {
    const chosen = nodes.filter((n) => ids.includes(n.id));
    if (chosen.length && chosen.every((n) => n.data.pin)) {
      const set = new Set(chosen.map((n) => n.id));
      setNodes((current) => current.map((n) => (set.has(n.id) ? { ...n, data: { ...n.data, pin: undefined } } : n)));
      setNotice({ text: `Unpinned ${chosen.length} block${chosen.length > 1 ? "s" : ""}.`, kind: "ok" });
      return;
    }
    if (activeRunId === null) {
      setNotice({ text: "Run the workflow first (▶ Run or Execute step), then pin a block to keep its result.", kind: "info" });
      return;
    }
    try {
      const details = await getRunDetails(Number(graphId), activeRunId);
      const results = new Map(details.nodes.filter((d) => d.status === "success").map((d) => [d.node_id, d.output]));
      const pinned = chosen.filter((n) => results.has(n.id));
      if (!pinned.length) {
        setNotice({ text: "These blocks have no result in the run shown. Run them first, then pin.", kind: "info" });
        return;
      }
      const values = new Map(pinned.map((n) => [n.id, results.get(n.id)]));
      setNodes((current) => current.map((n) => (values.has(n.id)
        ? { ...n, data: { ...n.data, pin: { value: values.get(n.id) } } } : n)));
      const missed = chosen.length - pinned.length;
      setNotice({ text: `Pinned ${pinned.length} block${pinned.length > 1 ? "s" : ""}: test runs from here reuse the result.` +
        (missed ? ` ${missed} had no result to pin.` : ""), kind: "ok" });
    } catch (error) {
      setNotice({ text: error instanceof Error ? error.message : "Could not read the run's results.", kind: "error" });
    }
  }

  /** Execute step: this block and the blocks that lead to it (asks for the workflow's inputs first, if any). */
  function executeStep(id: string) {
    if (!canEdit) return;
    if (runInputNames.length) {
      setPendingUntil(id);
      setRunOpen(true);
    } else {
      void runGraph({}, id);
    }
  }

  /** Group: a labelled frame around the blocks; Ungroup when they all are in groups already. */
  function toggleGroup(ids: string[]) {
    if (!ids.length) return;
    const containing = groups.filter((g) => g.nodeIds.some((id) => ids.includes(id)));
    if (containing.length && ids.every((id) => containing.some((g) => g.nodeIds.includes(id)))) {
      setGroups((current) => current.filter((g) => !containing.includes(g)));
      setNotice({ text: `Ungrouped.`, kind: "ok" });
      return;
    }
    const set = new Set(ids);   // a block is in one group at a time
    setGroups((current) => [
      ...cleanGroups(current.map((g) => ({ ...g, nodeIds: g.nodeIds.filter((id) => !set.has(id)) })), nodes),
      { id: `group-${crypto.randomUUID().slice(0, 6)}`, label: `Group ${current.length + 1}`, nodeIds: ids },
    ]);
    setNotice({ text: "Grouped. Click the group's name to rename it.", kind: "ok" });
  }

  function runBlockAction(action: BlockAction, ids: string[]) {
    switch (action) {
      case "execute": if (ids.length === 1) executeStep(ids[0]); break;
      case "deactivate": if (canEdit) toggleOff(ids); break;
      case "pin": if (canEdit) void togglePin(ids); break;
      case "group": if (canEdit) toggleGroup(ids); break;
      case "open": if (ids.length === 1) setSelectedId(ids[0]); break;
      case "chat": addToChat(ids); break;
      case "copy": void copyBlocks(ids); break;
      case "paste": void pasteBlocks(); break;
      case "duplicate": if (canEdit) insertCopies(clipOf(ids)); break;
      case "tidy": if (canEdit) tidyUp(); break;
      case "selectAll": selectOnly(nodes.map((n) => n.id)); break;
      case "clear": selectOnly([]); setSelectedId(undefined); break;
      case "delete": if (canEdit) deleteBlocks(ids); break;
      default: break;
    }
  }

  // shortcuts (not while typing in a box)
  useEffect(() => {
    function onKey(event: KeyboardEvent) {
      if (typingIn(event.target) || menu) return;
      const mod = event.metaKey || event.ctrlKey;
      const key = event.key.toLowerCase();
      const ids = selectedIds();
      const one = ids.length === 1 ? ids[0] : undefined;
      const handled = (fn: () => void) => { event.preventDefault(); fn(); };
      if (mod && key === "c" && ids.length && !window.getSelection()?.toString()) handled(() => void copyBlocks(ids));
      else if (mod && key === "d" && ids.length && canEdit) handled(() => insertCopies(clipOf(ids)));
      else if (mod && key === "a") handled(() => selectOnly(nodes.map((n) => n.id)));
      else if (event.altKey && key === "t" && canEdit) handled(tidyUp);
      else if (event.altKey && key === "i" && ids.length) handled(() => addToChat(ids));
      else if (mod && key === "g" && ids.length && canEdit) handled(() => toggleGroup(ids));
      else if (mod || event.altKey) return;
      else if (key === "enter" && event.shiftKey && one && canEdit) handled(() => executeStep(one));
      else if (key === "d" && ids.length && canEdit) handled(() => toggleOff(ids));
      else if (key === "p" && ids.length && canEdit) handled(() => void togglePin(ids));
      else if (key === "escape" && (ids.length || selectedId)) handled(() => { selectOnly([]); setSelectedId(undefined); });
      else if (key === "enter" && !event.shiftKey && one) handled(() => setSelectedId(one));
      else if (key === "f2" && one && canEdit) handled(() => openMenuOnBlock(one, "rename"));
      else if (key === "r" && one && canEdit) handled(() => openMenuOnBlock(one, "replace"));
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  });

  // ------------------------------------------------------------------ Actions menu
  const [acting, setActing] = useState(false);

  async function publishVersion() {
    setActing(true);
    try {
      if (dirty && !(await saveGraph())) return;
      const result = await publishGraph(Number(graphId));
      setPublishedCurrent(true);
      setNotice({ text: `Published version ${result.published_version}: its triggers now use it` +
        (mcpSettings?.enabled ? ", and MCP apps see it as a tool." : "."), kind: "ok" });
    } catch (error) {
      setNotice({ text: error instanceof Error ? friendlyGraphErrors(error.message, blockLabels()) : "Could not publish.", kind: "error" });
    } finally {
      setActing(false);
    }
  }

  async function cloneWorkflow() {
    setActing(true);
    try {
      if (dirty && !(await saveGraph())) return;
      const copy = await duplicateGraph(Number(graphId), `${graphName} (copy)`.slice(0, 200));
      router.push(`/editor/${copy.id}`);
    } catch (error) {
      setNotice({ text: error instanceof Error ? error.message : "Could not clone the workflow.", kind: "error" });
    } finally {
      setActing(false);
    }
  }

  function downloadWorkflow() {
    const positions = Object.fromEntries(nodes.map((node) => [node.id, node.position]));
    const file = { name: graphName, description, definition: { ...definition, positions },
                   exported_from: "Hephaestus", ...(versionView ? { version: versionView } : {}),
                   exported_at: new Date().toISOString() };
    const url = URL.createObjectURL(new Blob([JSON.stringify(file, null, 2)], { type: "application/json" }));
    const link = document.createElement("a");
    link.href = url;
    link.download = `${(graphName || "workflow").replace(/[^\w.-]+/g, "_").slice(0, 80)}${versionView ? `_v${versionView}` : ""}.json`;
    link.click();
    window.setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  async function restoreVersion() {
    if (!versionView) return;
    setActing(true);
    try {
      await rollbackGraph(Number(graphId), versionView);
      window.location.assign(`/editor/${graphId}`);
    } catch (error) {
      setNotice({ text: error instanceof Error ? error.message : "Could not restore this version.", kind: "error" });
      setActing(false);
    }
  }

  function applyRawJson() {
    if (!selectedId) return;
    try {
      const config = JSON.parse(rawText) as Record<string, unknown>;
      if (!config || Array.isArray(config) || typeof config !== "object") throw new Error("Settings must be a JSON object.");
      updateNode(selectedId, { config });
      setNotice({ text: "Settings updated.", kind: "ok" });
    } catch (error) {
      setNotice({ text: error instanceof Error ? error.message : "Invalid JSON.", kind: "error" });
    }
  }

  // Hephaestus changes are saved automatically, so "Run" (from the chat or here) always uses them
  const [pendingAutoSave, setPendingAutoSave] = useState(false);
  useEffect(() => {
    if (!pendingAutoSave || !canEdit) return;
    setPendingAutoSave(false);
    void saveGraph();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [pendingAutoSave, ready, nodes, edges]);

  async function saveGraph(): Promise<boolean> {
    if (!canEdit) return false;   // never save over a workflow that did not load
    setSaving(true);
    setNotice({ text: "Saving…", kind: "info" });
    try {
      const positions = Object.fromEntries(nodes.map((node) => [node.id, node.position]));
      // repair what is safe to repair (old tool format, impossible choices ...) and show the same on the canvas
      const cleaned = cleanDefinition(definition, specs, blockLabels());
      const savedNodes = cleaned.fixes.length
        ? nodes.map((n) => (cleaned.changed[n.id] ? { ...n, data: { ...n.data, config: cleaned.changed[n.id] } } : n))
        : nodes;
      if (cleaned.fixes.length) setNodes(savedNodes);
      const saved = await updateGraph(Number(graphId), {
        name: graphName,
        description,
        definition: { ...cleaned.definition, positions },
      });
      setSavedKey(snapshotKey(graphName, description, savedNodes, edges, groups, mcpSettings));
      setPublishedCurrent(false);   // a new saved version is not published yet
      const version = (saved as { version?: number }).version ?? "?";
      setNotice(cleaned.fixes.length
        ? { text: `Saved (version ${version}). Fixed for you:\n${cleaned.fixes.map((f) => `• ${f}`).join("\n")}`, kind: "ok" }
        : { text: `Saved (version ${version}).`, kind: "ok" });
      return true;
    } catch (error) {
      // 422 = the compiler's message (e.g. "Node 'check': condition is required"); 403 = no edit rights
      setNotice({ text: error instanceof Error ? friendlyGraphErrors(error.message, blockLabels()) : "Could not save.", kind: "error" });
      return false;
    } finally {
      setSaving(false);
    }
  }

  /** ▶ Run opens the Run window (run-dialog.tsx), which asks for the inputs the blocks use. */
  const [runOpen, setRunOpen] = useState(false);
  const [starting, setStarting] = useState(false);
  const [activeRunId, setActiveRunId] = useState<number | null>(null);

  /** Colours the canvas blocks with the run's step results (cleared when the result panel closes). */
  const showNodeStatus = useCallback((statuses: Record<string, string>) => {
    setNodes((current) => current.map((node) =>
      node.data.runStatus === statuses[node.id] ? node : { ...node, data: { ...node.data, runStatus: statuses[node.id] } }));
  }, [setNodes]);
  const runInputNames = useMemo(() => findInputNames(nodes.map((n) => n.data.config)), [nodes]);

  // "Run" pressed in the Hephaestus chat: ask for inputs if the workflow needs any, otherwise run straight away
  useEffect(() => {
    if (!runRequest || !canEdit) return;
    if (runInputNames.length) setRunOpen(true);
    else void runGraph({});
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [runRequest]);

  /** Runs use the SAVED graph, so save first; then start and open the run inspector. Runs from the editor are test
   *  runs (pinned blocks return their pinned result); `until` = "Execute step" (that block and what leads to it). */
  const [pendingUntil, setPendingUntil] = useState<string | null>(null);
  async function runGraph(input: Record<string, unknown>, until: string | null = null) {
    setStarting(true);
    try {
      if (!(await saveGraph())) return;
      const run = await startRun(Number(graphId), input, { editorTest: true, ...(until ? { until } : {}) });
      setRunOpen(false);
      setPendingUntil(null);
      showNodeStatus({});
      setActiveRunId(run.id); // the result panel opens over the canvas - no page change
      if (until) setNotice({ text: `Running “${nodes.find((n) => n.id === until)?.data.label ?? until}” and the blocks before it.`, kind: "info" });
    } catch (error) {
      setNotice({ text: error instanceof Error ? friendlyGraphErrors(error.message, blockLabels()) : "Could not start the run.", kind: "error" });
      setRunOpen(false);
    } finally {
      setStarting(false);
    }
  }

  const [role] = useRole();
  const help = (type: string) => roleHelp(nodeHelp(type), type, role);

  const palette = useMemo(() => {
    const term = search.trim().toLowerCase();
    const visible = Object.values(specs).filter((spec) => !HIDDEN_TYPES.has(spec.type) &&
      (!term || `${spec.display_name} ${spec.type} ${spec.description}`.toLowerCase().includes(term)));
    const groups: Record<string, NodeTypeSpec[]> = {};
    for (const spec of visible) (groups[spec.category] ??= []).push(spec);
    return CATEGORY_ORDER.filter((c) => groups[c]).map((c) => [c, groups[c]] as const)
      .concat(Object.keys(groups).filter((c) => !CATEGORY_ORDER.includes(c)).map((c) => [c, groups[c]] as const));
  }, [specs, search]);

  return (
    <SpecsContext.Provider value={specs}>
      <div className="graph-editor" style={{ display: "flex", width: "100%", height: "100%", minWidth: 0, minHeight: 0, overflow: "hidden", position: "relative" }}>
        <aside className="ge-sidebar" hidden={!paletteOpen} aria-label="Blocks and workflow actions">
          <input className="ge-title" value={graphName} onChange={(e) => setGraphName(e.target.value)} aria-label="Graph name" maxLength={200} />
          <details className="ge-guide" open={nodes.length <= 3}>
            <summary>How to build a workflow</summary>
            <ol>
              <li><strong>Add blocks:</strong> click a block below to put it on the board.</li>
              <li><strong>Connect them:</strong> drag from the dot on a block&apos;s right side to the next block. Work flows left to right.</li>
              <li><strong>Fill in settings:</strong> click a block to open its settings on the right.</li>
              <li><strong>Try it:</strong> press ▶ Run and watch each step happen.</li>
            </ol>
          </details>
          <input className="ge-search" placeholder="Search blocks, e.g. email, AI, wait…" value={search} onChange={(e) => setSearch(e.target.value)} aria-label="Search blocks" />
          <div className="ge-palette" aria-label="Add a node">
            {palette.map(([category, items]) => (
              <div key={category}>
                <div className="ge-category">{CATEGORY_TITLES[category] ?? category}</div>
                {items.map((spec) => (
                  <button key={spec.type} type="button" className="ge-palette-item" onClick={() => addNode(spec)}
                          title={`${help(spec.type).what}

Example: ${help(spec.type).example}`}>
                    <span className="ge-dot" style={{ background: CATEGORY_COLORS[spec.category] ?? "#6366f1" }} />
                    <span className="ge-palette-name">
                      {spec.display_name}
                      <small className="ge-palette-short">{help(spec.type).short}</small>
                    </span>
                    <span aria-hidden="true" className="ge-plus">+</span>
                  </button>
                ))}
              </div>
            ))}
            {ready && palette.length === 0 && <p className="ge-help">No block matches “{search}”. Try another word.</p>}
          </div>
          <div className="ge-save">
            <button type="button" className="ge-primary" onClick={() => void saveGraph()} disabled={!canEdit || saving}
                    title={BUTTON_HELP.save}>
              {saving ? "Saving…" : dirty ? "Save changes" : "Save workflow"}
            </button>
            <div className="ge-run-row">
              <button type="button" className="ge-secondary" onClick={() => setRunOpen(true)} disabled={!canEdit || saving}
                      title={BUTTON_HELP.run}>▶ Run</button>
              <Link className="ge-secondary" href={`/graphs/${graphId}/runs`} title={BUTTON_HELP.history}>Run history</Link>
            </div>
            <Link className="ge-secondary ge-full" href={`/use/${graphId}`}
                  title="A simple page where anyone can fill in the inputs and see the result - share it with your team">
              Try page for users
            </Link>
            <Link className="ge-secondary ge-full" href={`/graphs/${graphId}/triggers`} title={BUTTON_HELP.triggers}>Publish and triggers</Link>
            {notice && <p role="status" className={`ge-notice ge-${notice.kind}`} title="Click to close"
                          onClick={() => setNotice(null)}>{notice.text}</p>}
          </div>
        </aside>
        {activeRunId !== null && (
          <RunResult graphId={Number(graphId)} runId={activeRunId} onNodeStatus={showNodeStatus}
                     blocks={Object.fromEntries([...nodes]
                       .sort((a, b) => a.position.x - b.position.x || a.position.y - b.position.y)  // left-to-right = flow order
                       .map((n) => [n.id, { label: n.data.label, type: n.data.nodeType }]))}
                     onNewRun={(id) => { showNodeStatus({}); setActiveRunId(id); }}
                     onClose={() => { setActiveRunId(null); showNodeStatus({}); }} />
        )}
        {mcpOpen && (
          <McpPanel settings={mcpSettings} onChange={setMcpSettings} workspaceId={workspaceId} graphId={graphId}
                    canEdit={canEdit} published={publishedCurrent && !dirty} onClose={() => setMcpOpen(false)} />
        )}
        {runOpen && (
          <RunDialog inputNames={runInputNames} busy={starting} rememberAs={`workflow-${graphId}`}
                     onCancel={() => { setRunOpen(false); setPendingUntil(null); }}
                     onRun={(input) => void runGraph(input, pendingUntil)} />
        )}

        <div className="graph-canvas" ref={canvasRef} style={{ flex: 1, height: "100%", minWidth: 0, minHeight: 0, position: "relative" }}>
          <ReactFlow
            colorMode={theme}
            nodes={nodes}
            edges={edges}
            nodeTypes={nodeTypes}
            defaultEdgeOptions={{ animated: true, style: { stroke: canvas.edge, strokeWidth: 2 } }}
            proOptions={{ hideAttribution: true }}
            onNodesChange={onNodesChange}
            onEdgesChange={onEdgesChange}
            onNodesDelete={(deleted) => {   // the Delete key: join the neighbours of a step in a straight line
              const bridges = bridgesFor(deleted.map((n) => n.id));
              if (bridges.length) setEdges((current) => [...current, ...bridges]);
            }}
            onConnect={onConnect}
            onNodeClick={(_event, node) => setSelectedId(node.id)}
            onPaneClick={() => setSelectedId(undefined)}
            onNodeContextMenu={(event, node) => openMenuAt(event, node)}
            onSelectionContextMenu={(event) => { event.preventDefault(); setMenu({ x: event.clientX, y: event.clientY, ids: selectedIds() }); }}
            onPaneContextMenu={(event) => openMenuAt(event)}
            minZoom={0.2}
            snapToGrid
            snapGrid={[16, 16]}
            nodesDraggable={canEdit}
            nodesConnectable={canEdit}
            deleteKeyCode={canEdit ? ["Backspace", "Delete"] : null}
            style={{ width: "100%", height: "100%" }}
          >
            <Background color={canvas.dots} gap={22} size={1.6} bgColor={canvas.bg} />
            {/* Default minimap colours are light grey on white - nearly invisible. Colour blocks by type instead. */}
            <MiniMap
              pannable
              zoomable
              ariaLabel="Mini map of the whole workflow"
              bgColor={canvas.mini}
              maskColor={canvas.mask}
              maskStrokeColor="#818cf8"
              maskStrokeWidth={2}
              nodeBorderRadius={6}
              nodeStrokeWidth={3}
              nodeColor={(node) => CATEGORY_COLORS[specs[(node.data as NodeData).nodeType]?.category ?? "core"] ?? "#6366f1"}
              nodeStrokeColor={(node) => (node.id === selectedId ? canvas.selected : canvas.mini)}
              style={{ border: `1px solid ${canvas.miniBorder}`, borderRadius: 10, boxShadow: canvas.miniShadow }}
            />
            <Controls showInteractive={false} />
            {groups.length > 0 && (
              <ViewportPortal>
                {groups.map((group) => {
                  const members = nodes.filter((n) => group.nodeIds.includes(n.id));
                  if (!members.length) return null;
                  const pad = 20;
                  const left = Math.min(...members.map((n) => n.position.x)) - pad;
                  const top = Math.min(...members.map((n) => n.position.y)) - pad - 22;
                  const right = Math.max(...members.map((n) => n.position.x + (n.measured?.width ?? 180))) + pad;
                  const bottom = Math.max(...members.map((n) => n.position.y + (n.measured?.height ?? 64))) + pad;
                  return (
                    <div key={group.id} className="ge-group" style={{ transform: `translate(${left}px, ${top}px)`,
                                                                     width: right - left, height: bottom - top }}>
                      <input className="ge-group-label" value={group.label} maxLength={80} aria-label="Group name"
                             readOnly={!canEdit} title="Click to select this group's blocks; type to rename it"
                             onFocus={() => selectOnly(group.nodeIds)}
                             onChange={(e) => setGroups((current) => current.map((g) => (g.id === group.id
                               ? { ...g, label: e.target.value } : g)))} />
                    </div>
                  );
                })}
              </ViewportPortal>
            )}
            <Panel position="top-left" className="ge-toolbar">
              <button type="button" className="ge-tool" onClick={() => setPaletteOpen((v) => !v)}
                      aria-pressed={paletteOpen} title={paletteOpen ? "Hide the blocks panel" : "Show the blocks panel"}>
                {paletteOpen ? <PanelLeftClose size={18} aria-hidden /> : <PanelLeftOpen size={18} aria-hidden />}
                <span>Blocks</span>
              </button>
              <button type="button" className="ge-tool" onClick={tidyUp} disabled={!canEdit || nodes.length < 2}
                      title="Arrange the blocks left to right in the order they run">
                <Network size={18} aria-hidden /><span>Tidy up</span>
              </button>
              <button type="button" className="ge-tool ge-tool-icon" onClick={() => fitView({ padding: 0.15, duration: 400 })}
                      aria-label="Show the whole workflow" title="Show the whole workflow (zooms out for long ones)">
                <Maximize2 size={18} aria-hidden />
              </button>
              {ready && !loadError && (
                <ActionsMenu canEdit={canEdit} readOnly={readOnly} busy={acting || saving}
                             onPublish={() => void publishVersion()} onClone={() => void cloneWorkflow()}
                             onLoadVersions={() => listGraphVersions(Number(graphId))}
                             onOpenVersion={(v) => window.open(`/editor/${graphId}?version=${v}`, "_blank", "noopener")}
                             onDownload={downloadWorkflow} onRestore={() => void restoreVersion()}
                             onMcp={() => setMcpOpen(true)} />
              )}
              {canEdit && (
                <span className={`ge-state${dirty ? " dirty" : ""}`} role="status">
                  {saving ? "Saving…" : dirty ? "Unsaved changes" : "All changes saved"}
                </span>
              )}
              {readOnly && ready && !loadError && (
                <span className="ge-state dirty" role="status" title={`Version ${versionView}, read-only`}>
                  v{versionView} · read-only · <Link href={`/editor/${graphId}`}>current</Link>
                </span>
              )}
            </Panel>
          </ReactFlow>
          {!ready && <div className="ge-loading" role="status"><span className="ge-spinner" aria-hidden="true" />Loading workflow…</div>}
          {loadError && (
            <div className="ge-load-error" role="alert">
              <CircleAlert size={28} aria-hidden />
              <h3>This workflow did not load</h3>
              <p>{loadError}</p>
              <p className="ge-help">Nothing was changed. Editing is off until it loads, so the saved workflow cannot be overwritten.</p>
              <button type="button" className="btn primary" onClick={() => setReloadKey((k) => k + 1)}>
                <RotateCw size={16} aria-hidden /> Try again
              </button>
            </div>
          )}
          {canEdit && nodes.length === 0 && (
            <div className="ge-empty">Click a block on the left to start building.</div>
          )}
          {menu && (
            <BlockMenu key={`${menu.x},${menu.y},${menu.mode ?? "menu"}`} x={menu.x} y={menu.y} count={menu.ids.length}
                       initialMode={menu.mode}
                       allOff={menu.ids.length > 0 && nodes.filter((n) => menu.ids.includes(n.id)).every((n) => n.data.disabled)}
                       allPinned={menu.ids.length > 0 && nodes.filter((n) => menu.ids.includes(n.id)).every((n) => n.data.pin)}
                       allGrouped={menu.ids.length > 0 && menu.ids.every((id) => groups.some((g) => g.nodeIds.includes(id)))}
                       label={nodes.find((n) => n.id === menu.ids[0])?.data.label ?? ""} canEdit={canEdit}
                       canPaste={!!clip.current?.nodes.length || canEdit}
                       specs={Object.values(specs).filter((s) => !HIDDEN_TYPES.has(s.type))
                         .sort((a, b) => a.display_name.localeCompare(b.display_name))}
                       onAction={(action) => runBlockAction(action, menu.ids)}
                       onRename={(name) => updateNode(menu.ids[0], { label: name })}
                       onReplace={(type) => replaceBlock(menu.ids[0], type)}
                       onClose={() => setMenu(null)} />
          )}
        </div>

        {selectedNode && (
          <aside className="ge-settings" aria-label="Node settings">
            <div className="ge-settings-head">
              <div>
                <div className="ge-category">{selectedSpec?.display_name ?? selectedNode.data.nodeType}</div>
                <small className="ge-help">{selectedNode.id}</small>
              </div>
              <button type="button" className="ge-close" onClick={() => setSelectedId(undefined)} aria-label="Close settings">×</button>
            </div>
            <div className="ge-help-card">
              <p><strong>What it does:</strong> {help(selectedNode.data.nodeType).what}</p>
              <p><strong>Example:</strong> {help(selectedNode.data.nodeType).example}</p>
              <p><strong>Where to put it:</strong> {help(selectedNode.data.nodeType).where}</p>
            </div>
            <label className="nf-label" htmlFor="ge-node-label">name of this block</label>
            <input id="ge-node-label" className="nf-input" value={selectedNode.data.label}
                   onChange={(e) => updateNode(selectedNode.id, { label: e.target.value })} />

            <div className="ge-tabs">
              <button type="button" className={!rawMode ? "active" : ""} onClick={() => setRawMode(false)} title={BUTTON_HELP.formTab}>Form</button>
              <button type="button" className={rawMode ? "active" : ""} title={BUTTON_HELP.jsonTab}
                      onClick={() => { setRawText(JSON.stringify(selectedNode.data.config, null, 2)); setRawMode(true); }}>JSON</button>
            </div>
            {!rawMode && selectedSpec && (
              <NodeForm schema={selectedNode.data.nodeType === "agent" ? withoutSkills(selectedSpec.parameters) : selectedSpec.parameters}
                        config={selectedNode.data.config} credentials={credentials}
                        onChange={(config) => updateNode(selectedNode.id, { config })} />
            )}
            {!rawMode && selectedNode.data.nodeType === "agent" && (
              <SkillsPicker workspaceId={workspaceId} disabled={!canEdit}
                            value={Array.isArray(selectedNode.data.config.skills) ? selectedNode.data.config.skills as SkillChoice[] : []}
                            onChange={(skills) => {
                              const { skills: _old, ...rest } = selectedNode.data.config;   // eslint-disable-line @typescript-eslint/no-unused-vars
                              updateNode(selectedNode.id, { config: skills.length ? { ...rest, skills } : rest });
                            }} />
            )}
            {!rawMode && !selectedSpec && <p className="ge-help">Unknown node type - edit it as JSON.</p>}
            {rawMode && (
              <>
                <textarea className="nf-input nf-mono" rows={12} value={rawText} onChange={(e) => setRawText(e.target.value)} />
                <button type="button" className="ge-primary" onClick={applyRawJson}>Apply JSON</button>
              </>
            )}
            {nodeErrors.length > 0 && (
              <ul className="ge-errors" role="alert">
                {nodeErrors.map((error) => <li key={error}>{error}</li>)}
              </ul>
            )}
            <button type="button" className="ge-danger" onClick={deleteSelected} title={BUTTON_HELP.deleteNode}>Delete block</button>
            <small className="ge-btn-help">{BUTTON_HELP.deleteNode}</small>
          </aside>
        )}
      </div>
    </SpecsContext.Provider>
  );
}

export default function GraphEditor(props: {
  graphId: string;
  externalGraph?: GraphDefinition | null;
  onGraphChange?: (definition: GraphDefinition) => void;
  runRequest?: number;   // increases when "Run" is pressed outside the canvas (the Hephaestus chat)
  versionView?: number | null;            // ?version=N: an old saved version, read-only
  onAddToChat?: (text: string) => void;   // right-click > Add to chat
}) {
  return (
    <ReactFlowProvider>
      <GraphEditorCanvas {...props} />
    </ReactFlowProvider>
  );
}
