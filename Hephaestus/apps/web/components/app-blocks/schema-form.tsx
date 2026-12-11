"use client";
/**
 * A settings form drawn from a block type's JSON schema (PRD A-02: config-driven components).
 * Supports string, markdown text, number/integer, enum, boolean, "x-ref": "query" (pick a saved query), "agent", and
 * the ontology pickers: "object_type", "object_properties", "object_links", "object_actions", "object_action"
 * (choices from the published ontology, for the type chosen in the same block).
 */
import type { AppQuery, BlockSchema, Graph, OntologyDefinition } from "@/lib/api";

type Props = { schema: BlockSchema; value: Record<string, unknown>; onChange: (v: Record<string, unknown>) => void;
               queries: AppQuery[]; idPrefix: string; agents?: Graph[]; ontology?: OntologyDefinition | null };

function Checks({ id, options, value, onChange }: { id: string; options: { value: string; label: string }[];
  value: unknown; onChange: (v: string[]) => void }) {
  const chosen = Array.isArray(value) ? (value as string[]) : [];
  if (options.length === 0) return <p className="ab-help" id={id}>Nothing to choose yet.</p>;
  return (
    <div className="ab-checks" id={id}>
      {options.map((o) => (
        <label key={o.value} className="ab-check">
          <input type="checkbox" checked={chosen.includes(o.value)}
                 onChange={(e) => onChange(e.target.checked ? [...chosen, o.value] : chosen.filter((c) => c !== o.value))} />
          {o.label}
        </label>
      ))}
    </div>
  );
}

type Ontology = NonNullable<Props["ontology"]>;

/** The types a path of links walks through, starting at `start` (stops at the first link that doesn't fit). */
function walk(ontology: Ontology | null, start: string, path: string[]): string[] {
  const types = [start];
  for (const name of path) {
    const link = ontology?.links.find((l) => l.name === name);
    const here = types[types.length - 1];
    if (!link || (link.from !== here && link.to !== here)) break;
    types.push(link.from === here ? link.to : link.from);
  }
  return types;
}

/** Up to 3 links in order; each step lists the links of the type reached so far. */
function PathPicker({ id, ontology, start, value, onChange }: { id: string; ontology: Ontology | null; start: string;
  value: unknown; onChange: (v: string[]) => void }) {
  const path = Array.isArray(value) ? (value as string[]) : [];
  if (!start) return <p className="ab-help" id={id}>Choose the object type first.</p>;
  const types = walk(ontology, start, path);
  const steps = path.length < 3 && types.length === path.length + 1 ? [...path, ""] : path;
  return (
    <div className="ab-path" id={id}>
      {steps.map((step, i) => {
        const here = types[i];
        const options = (ontology?.links ?? []).filter((l) => l.from === here || l.to === here);
        return (
          <div key={i} className="ab-path-step">
            <select className="input-field" aria-label={`Step ${i + 1}`} value={step}
                    onChange={(e) => onChange([...path.slice(0, i), ...(e.target.value ? [e.target.value] : [])])}>
              <option value="">{i === 0 ? "Choose a link" : "Add a step (optional)"}</option>
              {options.map((l) => <option key={l.name} value={l.name}>
                {`${ontology?.types[here]?.label ?? here} → ${ontology?.types[l.from === here ? l.to : l.from]?.label ?? (l.from === here ? l.to : l.from)}`}{l.label ? ` (${l.label})` : ` (${l.name})`}
              </option>)}
            </select>
          </div>
        );
      })}
    </div>
  );
}

export default function SchemaForm({ schema, value, onChange, queries, idPrefix, agents = [], ontology = null }: Props) {
  const typeName = typeof value.object_type === "string" ? value.object_type : "";
  const objectType = ontology?.types[typeName];
  const props = schema.properties ?? {};
  const required = new Set(schema.required ?? []);
  const set = (key: string, v: unknown) => {
    const next = { ...value };
    if (v === "" || v === undefined || v === null) delete next[key]; else next[key] = v;
    onChange(next);
  };
  return (
    <div className="ab-form">
      {Object.entries(props).map(([key, field]) => {
        // "x-show-when": {"source": "query"} - only shown while another setting has that value
        const when = (field as { "x-show-when"?: Record<string, unknown> })["x-show-when"];
        if (when && Object.entries(when).some(([k, v]) => value[k] !== v)) return null;
        const id = `${idPrefix}-${key}`;
        const label = <label htmlFor={id}>{field.title ?? key}{required.has(key) && <span aria-hidden> *</span>}</label>;
        const current = value[key];
        let control: React.ReactNode;
        const ref = field["x-ref"];
        if (ref === "object_type") {
          control = (
            <select id={id} className="input-field" value={String(current ?? "")} onChange={(e) => set(key, e.target.value)}>
              <option value="">{ontology ? "Choose an object type" : "Publish the ontology first"}</option>
              {Object.entries(ontology?.types ?? {}).filter(([, t]) => t.mappings.length > 0).sort()
                .map(([name, t]) => <option key={name} value={name}>{t.label}</option>)}
            </select>
          );
        } else if (ref === "object_properties" || ref === "object_links" || ref === "object_actions") {
          const options = !objectType ? [] : ref === "object_properties"
            ? Object.keys(objectType.properties).map((p) => ({ value: p, label: p }))
            : ref === "object_links"
              ? (ontology?.links ?? []).filter((l) => l.from === typeName || l.to === typeName)
                  .map((l) => ({ value: l.name, label: l.from === typeName ? `${l.to} (its ${l.via})` : `${l.from} list` }))
              : (objectType.actions ?? []).filter((a) => a.kind === "update").map((a) => ({ value: a.name, label: a.label ?? a.name }));
          control = <Checks id={id} options={options} value={current} onChange={(v) => set(key, v.length ? v : "")} />;
        } else if (ref === "object_path") {
          control = <PathPicker id={id} ontology={ontology} start={typeName} value={current} onChange={(v) => set(key, v.length ? v : "")} />;
        } else if (ref === "object_path_properties") {
          const path = Array.isArray(value.path) ? (value.path as string[]) : [];
          const types = walk(ontology, typeName, path);
          const end = path.length > 0 && types.length === path.length + 1 ? ontology?.types[types[types.length - 1]] : undefined;
          control = !end ? <p className="ab-help" id={id}>Choose the links to follow first.</p>
            : <Checks id={id} options={Object.keys(end.properties).map((p) => ({ value: p, label: p }))} value={current}
                      onChange={(v) => set(key, v.length ? v : "")} />;
        } else if (ref === "object_property") {
          control = (
            <select id={id} className="input-field" value={String(current ?? "")} onChange={(e) => set(key, e.target.value)}>
              <option value="">{objectType ? "Choose a property" : "Choose the object type first"}</option>
              {Object.entries(objectType?.properties ?? {}).map(([name, p]) => (
                <option key={name} value={name} disabled={!!p.mask}>{p.label || name}{p.mask ? " (masked)" : ""}{p.type === "date" || p.type === "datetime" ? " · date" : ""}</option>
              ))}
            </select>
          );
        } else if (ref === "object_action") {
          control = (
            <select id={id} className="input-field" value={String(current ?? "")} onChange={(e) => set(key, e.target.value)}>
              <option value="">{objectType ? "Choose a create action" : "Choose the object type first"}</option>
              {(objectType?.actions ?? []).filter((a) => a.kind === "create").map((a) => <option key={a.name} value={a.name}>{a.label ?? a.name}</option>)}
            </select>
          );
        } else if (ref === "agent") {
          control = (
            <select id={id} className="input-field" value={String(current ?? "")} onChange={(e) => set(key, e.target.value ? Number(e.target.value) : "")}>
              <option value="">{agents.length ? "Choose an agent" : "Build and publish an agent first"}</option>
              {agents.map((g) => <option key={g.id} value={g.id}>{g.name}{g.published_version ? "" : " (not published)"}</option>)}
            </select>
          );
        } else if (ref === "query") {
          control = (
            <select id={id} className="input-field" value={String(current ?? "")} onChange={(e) => set(key, e.target.value)}>
              <option value="">{queries.length ? "Choose a saved query" : "Add a saved query first"}</option>
              {queries.map((q) => <option key={q.id} value={q.id}>{q.name}</option>)}
            </select>
          );
        } else if (field.enum) {
          control = (
            <select id={id} className="input-field" value={String(current ?? "")} onChange={(e) => set(key, e.target.value)}>
              <option value="">Not set</option>
              {field.enum.map((o) => <option key={o} value={o}>{o.replace(/_/g, " ")}</option>)}
            </select>
          );
        } else if (field.type === "boolean") {
          return (
            <label key={key} className="ab-check" htmlFor={id}>
              <input id={id} type="checkbox" checked={Boolean(current)} onChange={(e) => set(key, e.target.checked)} />
              {field.title ?? key}
            </label>
          );
        } else if (field.type === "integer" || field.type === "number") {
          control = <input id={id} className="input-field" type="number" min={field.minimum} max={field.maximum}
                           value={current === undefined ? "" : String(current)}
                           onChange={(e) => set(key, e.target.value === "" ? "" : Number(e.target.value))} />;
        } else if (field.format === "markdown") {
          control = <textarea id={id} className="input-field" rows={5} maxLength={field.maxLength}
                              value={String(current ?? "")} onChange={(e) => set(key, e.target.value)} />;
        } else {
          control = <input id={id} className="input-field" maxLength={field.maxLength}
                           value={String(current ?? "")} onChange={(e) => set(key, e.target.value)} />;
        }
        return (
          <div key={key} className="ab-field">
            {label}
            {control}
            {field.description && <span className="ab-help">{field.description}</span>}
          </div>
        );
      })}
    </div>
  );
}
