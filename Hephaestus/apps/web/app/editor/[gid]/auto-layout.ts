/**
 * Automatic layout for the workflow canvas: a layered, left-to-right layout.
 *
 * 1. Each block goes in a column by its longest distance from a starting block, so every connection points right.
 * 2. Blocks in a column are ordered by the average row of the blocks feeding them, which keeps lines short and
 *    reduces crossings (the barycentre heuristic), and branches ("true"/"false", "approved"/"rejected") keep the
 *    order of their outputs.
 * 3. Columns are centred on each other.
 * Loops are tolerated: an edge that would go backwards is ignored for layering.
 */
export type LayoutNode = { id: string; height?: number; outputs?: string[] };
export type LayoutEdge = { source: string; target: string; sourceHandle?: string | null };

export const COLUMN_GAP = 280;   // block width (~210) + room for the line and its label
export const ROW_GAP = 40;       // space between blocks in the same column
const DEFAULT_HEIGHT = 64;

export function layeredLayout(nodes: LayoutNode[], edges: LayoutEdge[]): Record<string, { x: number; y: number }> {
  const ids = new Set(nodes.map((n) => n.id));
  const valid = edges.filter((e) => ids.has(e.source) && ids.has(e.target) && e.source !== e.target);
  const incoming = new Map<string, LayoutEdge[]>(nodes.map((n) => [n.id, []]));
  const outgoing = new Map<string, LayoutEdge[]>(nodes.map((n) => [n.id, []]));
  for (const e of valid) { outgoing.get(e.source)!.push(e); incoming.get(e.target)!.push(e); }

  // 1. layers: longest path from the sources, via a DFS that ignores back edges (loops)
  const layer = new Map<string, number>();
  const state = new Map<string, 0 | 1 | 2>();   // 0 new, 1 on stack, 2 done
  const backEdges = new Set<LayoutEdge>();
  function visit(id: string) {
    state.set(id, 1);
    for (const e of outgoing.get(id)!) {
      const s = state.get(e.target) ?? 0;
      if (s === 1) backEdges.add(e);
      else if (s === 0) visit(e.target);
    }
    state.set(id, 2);
  }
  const sources = nodes.filter((n) => incoming.get(n.id)!.length === 0).map((n) => n.id);
  for (const id of [...sources, ...nodes.map((n) => n.id)]) if (!state.get(id)) visit(id);
  const forward = valid.filter((e) => !backEdges.has(e));
  // relax in topological order (Kahn) over forward edges
  const indeg = new Map(nodes.map((n) => [n.id, 0]));
  for (const e of forward) indeg.set(e.target, indeg.get(e.target)! + 1);
  const queue = nodes.filter((n) => indeg.get(n.id) === 0).map((n) => n.id);
  for (const id of queue) layer.set(id, 0);
  while (queue.length) {
    const id = queue.shift()!;
    for (const e of forward.filter((f) => f.source === id)) {
      layer.set(e.target, Math.max(layer.get(e.target) ?? 0, layer.get(id)! + 1));
      indeg.set(e.target, indeg.get(e.target)! - 1);
      if (indeg.get(e.target) === 0) queue.push(e.target);
    }
  }

  // 2. order inside each column
  const columns: string[][] = [];
  for (const n of nodes) (columns[layer.get(n.id) ?? 0] ??= []).push(n.id);
  const byId = new Map(nodes.map((n) => [n.id, n]));
  const rank = new Map<string, number>();
  columns.forEach((col, c) => {
    if (c === 0) { col.forEach((id, i) => rank.set(id, i)); return; }
    const score = (id: string) => {
      const parents = incoming.get(id)!.filter((e) => !backEdges.has(e) && rank.has(e.source));
      if (!parents.length) return Number.MAX_SAFE_INTEGER;
      return parents.reduce((sum, e) => {
        const outs = byId.get(e.source)?.outputs ?? [];
        const port = e.sourceHandle ? Math.max(0, outs.indexOf(e.sourceHandle)) : 0;
        return sum + rank.get(e.source)! + port / Math.max(outs.length, 1);   // branch order breaks ties
      }, 0) / parents.length;
    };
    col.sort((a, b) => score(a) - score(b));
    col.forEach((id, i) => rank.set(id, i));
  });

  // 3. coordinates, each column centred on y = 0
  const positions: Record<string, { x: number; y: number }> = {};
  columns.forEach((col, c) => {
    const heights = col.map((id) => byId.get(id)?.height ?? DEFAULT_HEIGHT);
    const total = heights.reduce((a, b) => a + b, 0) + ROW_GAP * (col.length - 1);
    let y = -total / 2;
    col.forEach((id, i) => { positions[id] = { x: c * COLUMN_GAP, y: Math.round(y) }; y += heights[i] + ROW_GAP; });
  });
  return positions;
}
