/**
 * Turns the workflow checker's technical messages into plain steps people can follow in the editor.
 *   "Node 'wiki_agent': credential_id must be of type integer.; Node 'wiki_agent': tools[0].name is required."
 *   -> "Please fix 2 things before saving:\n• Wiki Agent: choose a saved key in “Credential” (pick it from the list) ..."
 * Unknown messages are kept as they are, so nothing is ever hidden.
 */

const FIELD_NAMES: Record<string, string> = {
  credential_id: "Credential", base_url: "Base URL", response_format: "Response format", max_tokens: "Max tokens",
  max_steps: "Max steps", json_output: "JSON output", allow_writes: "Allow writes", spreadsheet_id: "Spreadsheet",
  source_handle: "connection",
};

const pretty = (field: string) => FIELD_NAMES[field] ?? field.replace(/\[\d+\]/g, "").replace(/[._]/g, " ").trim()
  .replace(/^\w/, (c) => c.toUpperCase());

function one(message: string, label: (id: string) => string): string {
  const text = message.trim().replace(/\.$/, "");
  const orphan = /^Node '([^']+)' is orphan/.exec(text);
  if (orphan) {
    const who = label(orphan[1]);
    return `${who} is not connected. Drag a line from the dot on the right of the block before it to ${who}, `
      + `and from ${who} to the next block (or delete ${who} if you don't need it).`;
  }
  let m = /^Node '([^']+)':\s*(.+)$/.exec(text);
  if (m) {
    const who = label(m[1]);
    const what = m[2];
    let f: RegExpExecArray | null;
    if (/is orphan|not reachable from the start/.test(what)) {
      return `${who} is not connected. Drag a line from the dot on the right of the block before it to ${who}, `
        + `and from ${who} to the next block (or delete ${who} if you don't need it).`;
    }
    if ((f = /^tools\[(\d+)\]\.(\w+) is required$/.exec(what))) {
      return `${who}: tool ${Number(f[1]) + 1} is not set up correctly. Clear the Tools box and add tools with “+ Add integration tool”.`;
    }
    if ((f = /^credential_id (is required|must be of type integer)$/.exec(what))) {
      return `${who}: pick the saved key in “Credential”. No key yet? Open Integrations (top menu), connect the `
        + `service once, then choose it in this block.`;
    }
    if ((f = /^(.+) is required for '(.+)'$/.exec(what))) return `${who}: fill in “${f[1]}”.`;
    if ((f = /^([\w.[\]]+) is required$/.exec(what))) return `${who}: fill in “${pretty(f[1])}”.`;
    if ((f = /^([\w.[\]]+) must be one of \[(.+)\]$/.exec(what))) {
      const options = f[2].split(",").map((s) => s.trim().replace(/^'|'$/g, "")).join(", ");
      return `${who}: “${pretty(f[1])}” must be one of: ${options}.`;
    }
    if ((f = /^([\w.[\]]+) must be of type (\w+)$/.exec(what))) {
      const kind = { integer: "a whole number", number: "a number", boolean: "on or off", string: "text",
                     array: "a list", object: "a group of settings" }[f[2]] ?? f[2];
      return `${who}: “${pretty(f[1])}” must be ${kind}.`;
    }
    return `${who}: ${what}.`;
  }
  if ((m = /^A graph must have exactly one Start\/Trigger node \(found (\d+)\)$/.exec(text))) {
    return `This workflow has ${m[1]} starting blocks (for example Start and a Schedule). A workflow begins one way: `
      + "delete the one you don't need and connect the other to the next block.";
  }
  if (/^A graph must have a Start\/Trigger node$/.test(text)) {
    return "Add a starting block (Start, or a Schedule / Chat / Webhook trigger) and connect it to the first step.";
  }
  if (/^A graph must have at least one End node$/.test(text)) return "Add an End block and connect the last step to it.";
  if ((m = /^Start\/Trigger node '([^']+)' cannot have incoming edges$/.exec(text))) {
    return `${label(m[1])} is a starting block, so nothing can lead into it. Remove the line going into it.`;
  }
  m = /^Edge from '([^']+)' must use one of its outputs \[(.+)\] \(got '([^']*)'\)$/.exec(text);
  if (m) {
    const outputs = m[2].split(",").map((s) => `“${s.trim().replace(/^'|'$/g, "")}”`).join(" or ");
    return `${label(m[1])}: connect the next block from its ${outputs} dot, not from the block itself.`;
  }
  return text + ".";
}

/** A checker message (one or several joined by "; ") -> readable text; a single problem stays one line. */
export function friendlyGraphErrors(message: string, labels: Record<string, string> = {}): string {
  const label = (id: string) => labels[id] || id;
  // the checker joins its messages with "; " - every message starts with a capital ("Node '…", "A graph must …")
  const parts = message.split(/;\s+(?=[A-Z])/).map((p) => p.trim()).filter(Boolean);
  const looksTechnical = parts.some((p) => /^(Node '|Edge from '|A graph must|Start\/Trigger node ')/.test(p));
  if (!looksTechnical) return message;
  const lines = [...new Set(parts.map((p) => one(p.replace(/;$/, ""), label)))];
  return lines.length === 1 ? lines[0] : `Please fix these ${lines.length} things first:\n${lines.map((l) => `• ${l}`).join("\n")}`;
}
