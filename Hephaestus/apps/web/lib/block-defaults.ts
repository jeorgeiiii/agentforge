/**
 * Sensible defaults so people do not have to understand every setting:
 *  - a new AI block gets the workspace's AI key and a matching model when the choice is obvious;
 *  - picking a key fills in a matching model when none is typed;
 *  - saving quietly repairs common mistakes (old tool format, impossible choices, placeholder text in number
 *    fields) and says what it changed. Anything still missing is reported by the checker in plain words.
 */
import type { CredentialSummary, GraphDefinition, JsonSchema, NodeTypeSpec } from "@/lib/api";
import { keyMatchesService } from "@/lib/key-match";

type Config = Record<string, unknown>;

const AI_PROVIDERS: { match: RegExp; model: string }[] = [
  // the Groq model this deployment's own settings use (GROQ_MODEL in .env); llama-3.3-70b-versatile was refused
  // with model_not_found on a Groq key here (run 3, 20 Nov 2026)
  { match: /groq/i, model: "openai/gpt-oss-120b" },
  { match: /claude|anthropic/i, model: "claude-sonnet-5-5" },
  { match: /openai|gpt|chatgpt/i, model: "gpt-4o-mini" },
];

/** "five results" -> 5 (index = value); the server reads the same words (core human_input.py). */
const NUMBER_WORDS = ("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen "
  + "sixteen seventeen eighteen nineteen twenty").split(" ");

const props = (spec?: NodeTypeSpec): Record<string, JsonSchema> => (spec?.parameters?.properties ?? {}) as Record<string, JsonSchema>;

/** An AI block: it has both a model and a key to choose. */
export const isAiBlock = (spec?: NodeTypeSpec) => "model" in props(spec) && "credential_id" in props(spec);

/** The model that goes with a saved AI key, judged by the key's name ("Groq API key" -> a Groq model). */
export function modelForCredential(credential?: CredentialSummary | null): string | undefined {
  if (!credential) return undefined;
  return AI_PROVIDERS.find((p) => p.match.test(credential.name))?.model;
}

const aiKeys = (credentials: CredentialSummary[]) => credentials.filter((c) => AI_PROVIDERS.some((p) => p.match.test(c.name)));

/** Settings a brand-new block starts with. Only obvious choices: one AI key, or one key named after the service. */
export function defaultConfigFor(spec: NodeTypeSpec, credentials: CredentialSummary[]): Config {
  const config: Config = {};
  const p = props(spec);
  // an integration with a single action (Serper: Google search) has nothing to choose
  if (Array.isArray(p.action?.enum) && p.action.enum.length === 1) config.action = p.action.enum[0];
  if (isAiBlock(spec)) {
    const keys = aiKeys(credentials);
    const key = keys.length === 1 ? keys[0] : credentials.length === 1 ? credentials[0] : undefined;
    if (key) {
      config.credential_id = key.id;
      const model = modelForCredential(key);
      if (model) config.model = model;
    }
  } else if ("credential_id" in p) {
    const named = credentials.filter((c) => keyMatchesService(c.name, spec.type, spec.display_name));
    if (named.length === 1) config.credential_id = named[0].id;
  }
  return config;
}

/** One old-style tool ({type: "integration", integration, action}) -> the format the editor uses. */
function modernTool(tool: unknown): unknown {
  if (!tool || typeof tool !== "object") return tool;
  const t = tool as Config;
  if (t.node || !t.integration) return tool;
  const type = String(t.integration);
  const action = t.action ? String(t.action) : undefined;
  return { name: `${type}_${action ?? "tool"}`.replace(/[^A-Za-z0-9_-]/g, "_").slice(0, 64),
           description: `${type} ${action ?? ""}`.trim(), node: { type, config: action ? { action } : {} } };
}

/**
 * Keys for a block the assistant drafted. The AI can't know saved-key ids, so it writes placeholders such as
 * "groq_key": anything that is not the id of a saved key is dropped and the obvious key is filled in (same rule as
 * dropping a new block). Its tools (also old-style {integration, action} ones) get their service's key the same way.
 * Returns the config unchanged when there is nothing to fix.
 */
export function withDraftKeys(config: Config, spec: NodeTypeSpec | undefined, specs: Record<string, NodeTypeSpec>,
                              credentials: CredentialSummary[]): Config {
  const known = new Set(credentials.map((c) => c.id));
  const fixKey = (cfg: Config, s?: NodeTypeSpec): Config => {
    if (!s || !("credential_id" in props(s))) return cfg;
    if (typeof cfg.credential_id === "number" && known.has(cfg.credential_id)) return cfg;
    const { credential_id: _placeholder, ...rest } = cfg;
    const defaults = defaultConfigFor(s, credentials);
    return defaults.credential_id == null ? rest
      : { ...rest, credential_id: defaults.credential_id, ...(defaults.model && !rest.model ? { model: defaults.model } : {}) };
  };
  let out = fixKey(config, spec);
  if (Array.isArray(out.tools)) {
    out = { ...out, tools: out.tools.map((tool) => {
      const modern = modernTool(tool) as Config;
      const node = modern && typeof modern === "object" ? (modern.node as Config | undefined) : undefined;
      if (!node || typeof node.type !== "string") return modern;
      const fixed = fixKey((node.config as Config) ?? {}, specs[node.type]);
      return fixed === node.config ? modern : { ...modern, node: { ...node, config: fixed } };
    }) };
  }
  return JSON.stringify(out) === JSON.stringify(config) ? config : out;
}

/**
 * Repairs what can be repaired safely before saving. Returns the cleaned definition, the changed configs by block id
 * (to update the canvas too) and a plain-words list of what was changed.
 */
export function cleanDefinition(definition: GraphDefinition, specs: Record<string, NodeTypeSpec>,
                                labels: Record<string, string>) {
  const fixes: string[] = [];
  const changed: Record<string, Config> = {};
  const nodes = definition.nodes.map((node) => {
    const spec = specs[node.type];
    const schema = props(spec);
    const config: Config = { ...(node.config as Config) };
    const who = labels[node.id] || node.id;
    let touched = false;
    for (const [key, value] of Object.entries(config)) {
      const field = schema[key];
      if (!field) continue;
      if (Array.isArray(field.enum) && value !== undefined && value !== "" && !field.enum.includes(value as never)) {
        delete config[key];
        fixes.push(`${who}: “${(typeof field.title === "string" && field.title) || key.replace(/_/g, " ")}” was not a valid choice, so it uses the default now`);
        touched = true;
      } else if ((field.type === "integer" || field.type === "number") && typeof value === "string"
                 && value.trim() !== "" && Number.isNaN(Number(value)) && !/\{\{[\s\S]*\}\}/.test(value)) {
        // people type "10 results", "#42", "1,000": keep the number in it; only text without one is removed
        const found = /-?\d[\d,]*(?:\.\d+)?/.exec(value.replace(/^#/, ""));
        const word = NUMBER_WORDS.indexOf(value.trim().toLowerCase().split(/\s+/)[0]);
        const number = found ? Number(found[0].replace(/,/g, "")) : word >= 0 ? word : NaN;
        if (!Number.isNaN(number) && (field.type === "number" || Number.isInteger(number))) {
          config[key] = number;
          fixes.push(`${who}: read “${String(value).slice(0, 30)}” as ${number} in “${(typeof field.title === "string" && field.title) || key.replace(/_/g, " ")}”`);
        } else {
          delete config[key];
          fixes.push(`${who}: removed “${String(value).slice(0, 30)}” from “${(typeof field.title === "string" && field.title) || key.replace(/_/g, " ")}” (it needs a number)`);
        }
        touched = true;
      }
    }
    if (Array.isArray(config.tools)) {
      const seen = new Set<string>();
      const sameJob = new Set<string>();
      let repaired = 0;
      let dropped = 0;
      const tools = config.tools.map((tool) => {
        const modern = modernTool(tool);
        if (modern !== tool) repaired++;
        // the same block with the same settings twice is one tool: keep the first
        const job = modern && typeof modern === "object" ? JSON.stringify((modern as Config).node ?? null) : "";
        if (job && job !== "null" && sameJob.has(job)) { dropped++; return null; }
        if (job) sameJob.add(job);
        if (modern && typeof modern === "object" && typeof (modern as Config).name === "string") {
          let name = (modern as Config).name as string;
          for (let n = 2; seen.has(name); n++) name = `${(modern as Config).name}_${n}`;
          seen.add(name);
          if (name !== (modern as Config).name) { repaired++; return { ...(modern as Config), name }; }
        }
        return modern;
      }).filter((tool) => tool !== null);
      if (repaired || dropped) {
        config.tools = tools;
        if (repaired) fixes.push(`${who}: updated ${repaired} tool${repaired > 1 ? "s" : ""} to the current format`);
        if (dropped) fixes.push(`${who}: removed ${dropped} duplicate tool${dropped > 1 ? "s" : ""}`);
        touched = true;
      }
    }
    if (!touched) return node;
    changed[node.id] = config;
    return { ...node, config };
  });
  return { definition: { ...definition, nodes }, changed, fixes };
}
