"use client";

import { useEffect, useState } from "react";
import { listCredentialModels, type CredentialSummary, type JsonSchema } from "@/lib/api";
import { modelForCredential } from "@/lib/block-defaults";
import { FIELD_HELP } from "@/lib/help";
import DataSourceSelect, { DatabaseToolsButton } from "./data-source-select";
import IntegrationToolPicker from "./integration-tool-picker";

type Config = Record<string, unknown>;

const LONG_TEXT = new Set(["prompt", "system", "template", "body", "message"]);

function pretty(value: unknown): string {
  return value === undefined ? "" : JSON.stringify(value, null, 2);
}

/** "Urgent, Watch, Ignore" / one item per line / "- item" bullets -> ["Urgent", "Watch", "Ignore"] */
function splitList(text: string): string[] {
  return text.split(/[\n,;]/).map((s) => s.trim().replace(/^[-•*]\s*/, "").replace(/^["']|["']$/g, "").trim())
    .filter(Boolean);
}

/** A JSON text box that only commits when the text parses. With `plain` (integration fields), text that is not
 *  JSON is kept as typed - "bug, urgent" or "Name: Ada" - and the server reads it (core human_input.py). */
function JsonField({ id, value, onChange, rows = 4, plain = false, list = false }: {
  id: string; value: unknown; onChange: (v: unknown) => void; rows?: number; plain?: boolean;
  /** a simple list (categories, tags): "Urgent, Watch, Ignore" or one per line becomes ["Urgent", "Watch", "Ignore"] */
  list?: boolean;
}) {
  const [text, setText] = useState(typeof value === "string" ? value : pretty(value));
  const [error, setError] = useState("");
  useEffect(() => {
    // only replace the text when the value changed from outside (not while the user types valid JSON)
    if (typeof value === "string" && value === text) return;
    if (list && JSON.stringify(splitList(text)) === JSON.stringify(value)) return;   // typed as words: keep them
    try {
      if (JSON.stringify(JSON.parse(text)) === JSON.stringify(value)) return;
    } catch {
      /* text is mid-edit; fall through */
    }
    setText(pretty(value));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [value]);
  return (
    <>
      <textarea
        id={id}
        className="nf-input nf-mono"
        rows={rows}
        value={text}
        onChange={(event) => {
          setText(event.target.value);
          if (!event.target.value.trim()) {
            setError("");
            onChange(undefined);
            return;
          }
          try {
            onChange(JSON.parse(event.target.value));
            setError("");
          } catch {
            if (list) {
              onChange(splitList(event.target.value));
              setError("");
            } else if (plain) {
              onChange(event.target.value);
              setError("");
            } else {
              setError("Not valid JSON yet.");
            }
          }
        }}
      />
      {error && <small className="nf-error">{error}</small>}
    </>
  );
}

const SAFETY_MODES: { value: string; label: string }[] = [
  { value: "flag", label: "Flag (default)" },
  { value: "block", label: "Block" },
  { value: "off", label: "Off" },
];

/** AI Agent "safety" (agentforge_core/safety.py): input = prompt-injection check of outside text, output = check of
 *  what leaves. Defaults: flag / flag / model checks on - so only differences from the default are saved. */
function SafetyField({ value, onChange }: { value: unknown; onChange: (v: unknown) => void }) {
  const current = (value && typeof value === "object" ? value : {}) as Config;
  const input = typeof current.input === "string" ? current.input : "flag";
  const output = typeof current.output === "string" ? current.output : "flag";
  const models = current.model_checks !== false;
  function set(key: string, v: unknown, fallback: unknown) {
    const next: Config = { ...current, [key]: v };
    if (v === fallback) delete next[key];
    onChange(Object.keys(next).length ? next : undefined);
  }
  return (
    <fieldset className="nf-fieldset nf-safety">
      <legend className="nf-label">Safety</legend>
      <div className="nf-field">
        <label htmlFor="nf-safety-input" className="nf-label">Input check - prompt injection</label>
        <select id="nf-safety-input" className="nf-input" value={input} onChange={(e) => set("input", e.target.value, "flag")}>
          {SAFETY_MODES.map((m) => <option key={m.value} value={m.value}>{m.label}</option>)}
        </select>
        <small className="nf-help">Text from outside (web pages, MCP servers, emails, documents, read-only integration
          results) is checked for hidden instructions. Flag: the AI is told it is an attack and must not follow it.
          Block: the text is not shown to the AI - only when the AI safety model agrees; a phrase match alone flags.</small>
      </div>
      <div className="nf-field">
        <label htmlFor="nf-safety-output" className="nf-label">Output check - secrets, personal data, harmful content</label>
        <select id="nf-safety-output" className="nf-input" value={output} onChange={(e) => set("output", e.target.value, "flag")}>
          {SAFETY_MODES.map((m) => <option key={m.value} value={m.value}>{m.label}</option>)}
        </select>
        <small className="nf-help">Checked once, at the exit: the final answer and messages an integration tool would send.
          Flag: noted in the run. Block: an answer with secrets, card numbers or content against the policy is held,
          and the message is not sent.</small>
      </div>
      <div className="nf-field nf-check">
        <input id="nf-safety-models" type="checkbox" checked={models} onChange={(e) => set("model_checks", e.target.checked, true)} />
        <label htmlFor="nf-safety-models" className="nf-label">Use AI safety models too</label>
        <span className="nf-check-help"><small className="nf-help">On top of the free code checks: Llama Prompt Guard 2
          (input) and gpt-oss-safeguard (output). They run only when this agent uses a Groq AI key.</small></span>
      </div>
    </fieldset>
  );
}

const TYPE_OWN = "__type_own__";

/** The AI model: a dropdown of the models the chosen saved key can use (asked live), or typing when that fails. */
function ModelField({ id, label, help, value, onChange, credentialId }: {
  id: string; label: React.ReactNode; help: React.ReactNode; value: unknown; onChange: (v: unknown) => void;
  credentialId: unknown;
}) {
  const [models, setModels] = useState<string[] | null>(null);
  const [problem, setProblem] = useState("");
  const [typing, setTyping] = useState(false);
  const current = typeof value === "string" ? value : "";
  const keyId = typeof credentialId === "number" ? credentialId : null;

  useEffect(() => {
    setModels(null);
    setProblem("");
    if (keyId === null) return;
    let cancelled = false;
    listCredentialModels(keyId)
      .then((answer) => { if (!cancelled) { setModels(answer.models); setProblem(answer.error ?? ""); } })
      .catch(() => { if (!cancelled) { setModels([]); setProblem("Could not load the models. Type the name instead."); } });
    return () => { cancelled = true; };
  }, [keyId]);

  const showList = !typing && models !== null && models.length > 0;
  return (
    <div className="nf-field">
      {label}
      {showList ? (
        <select id={id} className="nf-input" value={current}
                onChange={(e) => (e.target.value === TYPE_OWN ? setTyping(true) : onChange(e.target.value || undefined))}>
          <option value="">- choose a model -</option>
          {current && !models.includes(current) && <option value={current}>{current} (not offered by this key)</option>}
          {models.map((m) => <option key={m} value={m}>{m}</option>)}
          <option value={TYPE_OWN}>Type another name…</option>
        </select>
      ) : (
        <input id={id} className="nf-input" value={current} placeholder={keyId === null ? "Pick a saved key first" : ""}
               onChange={(e) => onChange(e.target.value === "" ? undefined : e.target.value)} />
      )}
      {keyId === null && <small className="nf-help">Choose the saved key below - its models then appear as a list.</small>}
      {keyId !== null && models === null && <small className="nf-help">Loading the models this key can use…</small>}
      {problem && <small className="nf-help">{problem}</small>}
      {typing && models && models.length > 0 && (
        <button type="button" className="link-button" onClick={() => setTyping(false)}>Show the list again</button>
      )}
      {help}
    </div>
  );
}

function Field({
  name, schema, required, value, onChange, credentials, allowWrites = false, credentialId,
}: {
  name: string; schema: JsonSchema; required: boolean; value: unknown;
  onChange: (value: unknown) => void; credentials: CredentialSummary[]; allowWrites?: boolean;
  /** the block's chosen saved key (for the model list) */
  credentialId?: unknown;
}) {
  const id = `nf-${name}`;
  const label = (
    <label htmlFor={id} className="nf-label">
      {schema.title ?? name.replace(/_/g, " ")}
      {required && <span className="nf-required" title="required"> *</span>}
    </label>
  );
  const helpText = schema.description ?? FIELD_HELP[name];
  const help = helpText && <small className="nf-help">{helpText}</small>;

  if (name === "safety" && schema.type === "object") return <SafetyField value={value} onChange={onChange} />;
  if (name === "model" && schema.type === "string" && credentialId !== undefined) {
    return <ModelField id={id} label={label} help={help} value={value} onChange={onChange} credentialId={credentialId} />;
  }
  if (name === "credential_id") {
    return (
      <div className="nf-field">
        {label}
        <select id={id} className="nf-input" value={value === undefined ? "" : String(value)}
                onChange={(e) => onChange(e.target.value ? Number(e.target.value) : undefined)}>
          <option value="">- choose a credential -</option>
          {credentials.map((c) => <option key={c.id} value={c.id}>{c.name} ({c.type})</option>)}
        </select>
        {help}
        {credentials.length === 0 && <small className="nf-help">No credentials in this workspace yet.</small>}
      </div>
    );
  }
  if (name === "data_source_id") {
    return (
      <div className="nf-field">
        {label}
        <DataSourceSelect id={id} value={value} onChange={onChange} />
        {help}
      </div>
    );
  }
  if (schema.enum) {
    return (
      <div className="nf-field">
        {label}
        <select id={id} className="nf-input" value={value === undefined ? "" : String(value)}
                onChange={(e) => onChange(e.target.value || undefined)}>
          <option value="">{name === "action" ? "- choose an action -" : "- default -"}</option>
          {schema.enum.map((option) => (
            <option key={String(option)} value={String(option)}>{schema["x-enum-labels"]?.[String(option)] ?? String(option)}</option>
          ))}
        </select>
        {help}
      </div>
    );
  }
  if (schema.type === "boolean") {
    return (
      <div className="nf-field nf-check">
        <input id={id} type="checkbox" checked={value === true} onChange={(e) => onChange(e.target.checked || undefined)} />
        {label}
        {help && <span className="nf-check-help">{help}</span>}
      </div>
    );
  }
  if (schema.type === "number" || schema.type === "integer") {
    return (
      <div className="nf-field">
        {label}
        {/* a text box, not type="number": that one throws away "five results" (keeping only the "e").
            A plain number is stored as a number; other text is kept and read by the server or on Save. */}
        <input id={id} className="nf-input" type="text" inputMode="decimal"
               value={value === undefined ? "" : String(value)}
               onChange={(e) => {
                 const typed = e.target.value;
                 if (typed.trim() === "") return onChange(undefined);
                 const n = Number(typed);
                 onChange(Number.isNaN(n) || /^\s*$/.test(typed) || /[.]$/.test(typed) ? typed : n);
               }} />
        {help}
      </div>
    );
  }
  if (schema.type === "object" && schema.properties && Object.keys(schema.properties).length) {
    const nested = (value as Config | undefined) ?? {};
    return (
      <fieldset className="nf-fieldset">
        <legend className="nf-label">{name.replace(/_/g, " ")}</legend>
        {help}
        {Object.entries(schema.properties).map(([key, sub]) => (
          <Field key={key} name={key} schema={sub} required={!!schema.required?.includes(key)} value={nested[key]}
                 credentials={credentials}
                 onChange={(v) => {
                   const next = { ...nested, [key]: v };
                   if (v === undefined) delete next[key];
                   onChange(Object.keys(next).length ? next : undefined);
                 }} />
        ))}
      </fieldset>
    );
  }
  if (schema.type === "object" || schema.type === "array") {
    return (
      <div className="nf-field">
        {label}
        <JsonField id={id} value={value} onChange={onChange} rows={name === "tools" ? 8 : 4}
                   plain={Boolean(schema["x-actions"])}
                   list={!schema["x-actions"] && schema.type === "array" && name !== "tools"
                         && (!schema.items || (schema.items as JsonSchema).type === "string")} />
        {help}
        {name === "tools" && (
          <>
            <DatabaseToolsButton tools={value} onAdd={onChange} />
            <IntegrationToolPicker tools={value} onAdd={onChange} credentials={credentials} allowWrites={allowWrites} />
          </>
        )}
      </div>
    );
  }
  // strings and "any" (condition, body, body_file ...) are edited as text
  const text = value === undefined ? "" : typeof value === "string" ? value : JSON.stringify(value);
  return (
    <div className="nf-field">
      {label}
      {LONG_TEXT.has(name) || schema["x-multiline"] ? (
        <textarea id={id} className="nf-input" rows={name === "template" || name === "prompt" ? 5 : 3} value={text}
                  onChange={(e) => onChange(e.target.value === "" ? undefined : e.target.value)} />
      ) : (
        <input id={id} className="nf-input" value={text} maxLength={schema.maxLength}
               onChange={(e) => onChange(e.target.value === "" ? undefined : e.target.value)} />
      )}
      {help}
    </div>
  );
}

export default function NodeForm({
  schema, config, onChange, credentials,
}: {
  schema: JsonSchema; config: Config; onChange: (config: Config) => void; credentials: CredentialSummary[];
}) {
  const properties = schema.properties ?? {};
  if (!Object.keys(properties).length) return <p className="nf-help">This node has no settings.</p>;
  // Integration nodes: a field marked with "x-actions" only shows when its action is chosen.
  const visible = Object.entries(properties).filter(([, sub]) =>
    !sub["x-actions"] || sub["x-actions"].includes(String(config.action ?? "")));
  return (
    <div className="nf-form">
      {visible.map(([name, sub]) => (
        <Field key={name} name={name} schema={sub} required={!!schema.required?.includes(name)} value={config[name]}
               credentials={credentials} allowWrites={config.allow_writes === true}
               credentialId={"credential_id" in properties ? (config.credential_id ?? null) : undefined}
               onChange={(value) => {
                 const next = { ...config, [name]: value };
                 if (value === undefined) delete next[name];
                 // picking an AI key fills in a matching model when none is typed yet (it can still be changed)
                 if (name === "credential_id" && "model" in properties && !config.model) {
                   const model = modelForCredential(credentials.find((c) => c.id === value));
                   if (model) next.model = model;
                 }
                 onChange(next);
               }} />
      ))}
    </div>
  );
}
