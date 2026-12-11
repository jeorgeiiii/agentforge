/**
 * Structural repairs that are always safe, used for AI-drafted workflows (chat route) and on Save (editor):
 * a workflow begins ONE way. When a draft has a plain Start and a real trigger (schedule, chat, webhook), the real
 * trigger wins: Start is removed and whatever followed Start now follows the trigger.
 */

export const ENTRY_TYPES = new Set(["start", "trigger", "manual_trigger", "schedule_trigger", "chat_trigger", "webhook_trigger"]);
const PLAIN_ENTRIES = new Set(["start", "trigger", "manual_trigger"]);

type N = { id: string; type: string; label?: string };
type E = { source: string; target: string; sourceHandle?: string | null };

/**
 * Takes out blocks that can't work yet (e.g. Google Sheets with no saved Google key) and joins the blocks before and
 * after each one, so the rest of the draft still saves and runs. `missing(node)` returns the service name when the
 * block's service is not connected. Returns the names removed so the person can be told what to connect.
 */
export function dropUnconnected<NN extends N, EE extends E>(nodes: NN[], edges: EE[],
                                                            missing: (node: NN) => string | null) {
  const removed = new Map<string, string>();
  for (const node of nodes) {
    const service = missing(node);
    if (service) removed.set(node.id, service);
  }
  if (!removed.size) return { nodes, edges, services: [] as string[] };
  let current = edges;
  for (const id of removed.keys()) {
    const into = current.filter((e) => e.target === id);
    const outOf = current.filter((e) => e.source === id);
    const bridged = into.flatMap((a) => outOf.map((b) => ({ ...a, target: b.target })));
    current = [...current.filter((e) => e.source !== id && e.target !== id), ...bridged];
  }
  const seen = new Set<string>();
  current = current.filter((e) => e.source !== e.target).filter((e) => {
    const key = `${e.source}>${e.target}>${e.sourceHandle ?? ""}`;
    return seen.has(key) ? false : (seen.add(key), true);
  });
  return { nodes: nodes.filter((n) => !removed.has(n.id)), edges: current, services: [...new Set(removed.values())] };
}

/** Blocks with named exits: a plain line drawn from them (no exit given) means the "yes" exit. */
const YES_EXIT: Record<string, string> = { approval: "approved", if: "true" };

/**
 * The assistant often draws "Approval -> End" without saying which exit; saving then fails with "Edge from
 * 'approval' must use one of its outputs". Every line without an exit from such a block gets its "yes" exit
 * (approved / true). Never the "no" exit: two plain lines after an approval are two things to do once APPROVED
 * (24 Nov: guessing "rejected" for the second line put "send the email" on the reject path).
 */
export function namedExits<NN extends N, EE extends E>(nodes: NN[], edges: EE[]): { edges: EE[]; fixed: number } {
  const typeOf = new Map(nodes.map((n) => [n.id, n.type]));
  let fixed = 0;
  const out = edges.map((e) => {
    const type = typeOf.get(e.source) ?? "";
    if (e.sourceHandle || !YES_EXIT[type]) return e;
    fixed++;
    return { ...e, sourceHandle: YES_EXIT[type] };
  });
  return { edges: fixed ? out : edges, fixed };
}

/**
 * An AI Agent answers in text: its output is {text, ...} (plus .json only when "JSON output" is on). The assistant
 * often writes $node["Research"].json.report / .leads / .summary in the next block (an email body ...), which fails
 * at run time - after the person approved. Those references become .json.text (24 Nov: the report email).
 */
export function fixAgentOutputRefs<NN extends N & { config: Record<string, unknown> }>(nodes: NN[]): { nodes: NN[]; fixed: number } {
  const agents = new Set(nodes.filter((n) => n.type === "agent" && n.config?.json_output !== true)
    .flatMap((n) => [n.label ?? "", n.id]).filter(Boolean));
  if (!agents.size) return { nodes, fixed: 0 };
  const KEEP = new Set(["text", "json", "memory", "citations", "steps", "usage"]);
  let fixed = 0;
  const rewrite = (text: string) => text.replace(/(\$node\[\s*["']([^"']+)["']\s*\]\.json)\.([A-Za-z_]\w*)/g,
    (whole, head: string, name: string, field: string) => (agents.has(name) && !KEEP.has(field) ? (fixed++, `${head}.text`) : whole));
  const walk = (value: unknown): unknown => typeof value === "string" ? rewrite(value)
    : Array.isArray(value) ? value.map(walk)
    : value && typeof value === "object" ? Object.fromEntries(Object.entries(value).map(([k, v]) => [k, walk(v)]))
    : value;
  const out = nodes.map((n) => (n.type === "agent" ? n : { ...n, config: walk(n.config) as Record<string, unknown> }));
  return { nodes: fixed ? out : nodes, fixed };
}

const SEARCH_TOOLS = new Set(["tavily", "serper", "exa", "wikipedia", "firecrawl"]);
export const HONEST_RESEARCH = "Use ONLY companies, people, numbers and email addresses that appear in your search "
  + "results, each with its source link. Never invent a company, website, email or statistic; write \"not found\" "
  + "when the results don't show it, and list fewer items rather than made-up ones.";

/**
 * Research agents (AI Agent + a web-search tool) asked for "20 businesses with emails" fill the gaps with invented
 * names and info@ addresses (24 Nov). Every drafted research agent gets the honesty rule in its task.
 */
export function withHonestResearch<NN extends N & { config: Record<string, unknown> }>(nodes: NN[]): NN[] {
  return nodes.map((n) => {
    if (n.type !== "agent" || typeof n.config?.prompt !== "string" || n.config.prompt.includes("Never invent")) return n;
    const tools = Array.isArray(n.config.tools) ? n.config.tools : [];
    const searches = tools.some((t) => {
      const node = (t as { node?: { type?: unknown } } | null)?.node;
      return typeof node?.type === "string" && SEARCH_TOOLS.has(node.type);
    });
    return searches ? { ...n, config: { ...n.config, prompt: `${n.config.prompt.trim()}\n\n${HONEST_RESEARCH}` } } : n;
  });
}

const MESSAGE_BLOCKS = new Set(["gmail", "resend", "slack", "discord", "draft_message"]);
export const READABLE_ANSWER = "Your answer is emailed to a person: write it as a clear report with short headings, "
  + "bullet lists and links - never JSON or code blocks.";

/**
 * An agent whose answer goes into an email / Slack message was often told to "Output JSON with keys ..." and the
 * person received braces and \n (24 Nov). Such agents are told to write a readable report instead.
 */
export function withReadableAnswer<NN extends N & { config: Record<string, unknown> }>(nodes: NN[]): NN[] {
  const sent = nodes.filter((n) => MESSAGE_BLOCKS.has(n.type)).map((n) => JSON.stringify(n.config ?? {})).join(" ");
  return nodes.map((n) => {
    if (n.type !== "agent" || n.config?.json_output === true || typeof n.config?.prompt !== "string") return n;
    const named = [n.id, n.label].filter(Boolean).some((name) => sent.includes(`$node[\\"${name}\\"]`)
      || sent.includes(`$node['${name}']`));
    if (!named || n.config.prompt.includes("never JSON")) return n;
    const prompt = n.config.prompt.replace(/\s*(Output|Return|Respond with)\s+(a\s+)?JSON[^.]*\./gi, "").trim();
    return { ...n, config: { ...n.config, prompt: `${prompt}\n\n${READABLE_ANSWER}` } };
  });
}

/** Block types that are not integrations even though some have an "action" setting. */
const NOT_INTEGRATIONS = new Set(["database", "objects", "knowledge", "http", "agent", "llm", "template", "set", "if", "switch",
  "merge", "code", "mcp", "tasks", "documents", "update_records", "classify", "draft_messages", "consent", "schedule"]);

/**
 * An integration block (Slack, Tavily ...) returns {ok, status_code, data}: the AI often guesses the service's own
 * name for the list (.json.results / .items / .organic) and the run fails with "has no attribute 'results'".
 * Rewrites those references to .json.data - only for blocks that are integrations. Returns how many were fixed.
 */
export function fixIntegrationOutputRefs<NN extends N & { config: Record<string, unknown> }>(nodes: NN[]): { nodes: NN[]; fixed: number } {
  const integrations = new Set(nodes
    .filter((n) => typeof n.config?.action === "string" && !NOT_INTEGRATIONS.has(n.type) && !ENTRY_TYPES.has(n.type))
    .flatMap((n) => [n.label ?? "", n.id]).filter(Boolean));
  if (!integrations.size) return { nodes, fixed: 0 };
  let fixed = 0;
  const rewrite = (text: string) => text.replace(
    /(\$node\[\s*["']([^"']+)["']\s*\]\.json)\.(results|items|organic|records|response|hits)\b/g,
    (whole, head: string, name: string) => (integrations.has(name) ? (fixed++, `${head}.data`) : whole));
  const walk = (value: unknown): unknown => typeof value === "string" ? rewrite(value)
    : Array.isArray(value) ? value.map(walk)
    : value && typeof value === "object" ? Object.fromEntries(Object.entries(value).map(([k, v]) => [k, walk(v)]))
    : value;
  const out = nodes.map((n) => ({ ...n, config: walk(n.config) as Record<string, unknown> }));
  return { nodes: fixed ? out : nodes, fixed };
}

export function keepOneEntry<NN extends N, EE extends E>(nodes: NN[], edges: EE[]): {
  nodes: NN[]; edges: EE[]; note?: string;
} {
  const entries = nodes.filter((n) => ENTRY_TYPES.has(n.type));
  if (entries.length < 2) return { nodes, edges };
  const keep = entries.find((n) => !PLAIN_ENTRIES.has(n.type)) ?? entries[0];
  const dropped = new Set(entries.filter((n) => n.id !== keep.id).map((n) => n.id));
  const rewired = edges
    .filter((e) => !(dropped.has(e.source) && e.target === keep.id) && !(e.source === keep.id && dropped.has(e.target)))
    .map((e) => (dropped.has(e.source) ? { ...e, source: keep.id } : e))
    .filter((e) => !dropped.has(e.target) && e.source !== e.target);
  const seen = new Set<string>();
  const unique = rewired.filter((e) => {
    const key = `${e.source}>${e.target}>${e.sourceHandle ?? ""}`;
    return seen.has(key) ? false : (seen.add(key), true);
  });
  const names = nodes.filter((n) => dropped.has(n.id)).map((n) => `“${n.label || n.type}”`).join(", ");
  return {
    nodes: nodes.filter((n) => !dropped.has(n.id)),
    edges: unique,
    note: `Kept “${keep.label || keep.type}” as the only starting block (removed ${names}).`,
  };
}
