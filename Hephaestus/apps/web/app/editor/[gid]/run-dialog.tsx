"use client";
/**
 * Run window - opens when you press ▶ Run in the editor (replaces the old browser prompt).
 *
 * It looks through the workflow's blocks for {{ $input.something }} and shows one box per input,
 * so people never have to type JSON. "Edit as JSON" is there for nested data.
 * Nothing runs until the input is valid; errors show inside the window, not in a corner.
 */
import { useEffect, useMemo, useState } from "react";
import { createPortal } from "react-dom";
import { guessValue } from "../../run-view";

export { findInputNames } from "../../run-view";

type Remembered = { values?: Record<string, string>; jsonText?: string; jsonMode?: boolean };

/** The last inputs typed for this workflow, kept in this browser only - so a failed run never means typing again. */
function recall(key?: string): Remembered {
  if (!key || typeof window === "undefined") return {};
  try {
    const value = JSON.parse(window.localStorage.getItem(`hephaestus.run-input.${key}`) || "{}");
    return value && typeof value === "object" ? value as Remembered : {};
  } catch {
    return {};
  }
}

function remember(key: string | undefined, value: Remembered | null) {
  if (!key) return;
  try {
    if (value === null) window.localStorage.removeItem(`hephaestus.run-input.${key}`);
    else window.localStorage.setItem(`hephaestus.run-input.${key}`, JSON.stringify(value));
  } catch { /* storage full or blocked: the window still works, it just won't remember */ }
}

export default function RunDialog({ inputNames, onRun, onCancel, busy, rememberAs }: {
  inputNames: string[]; onRun: (input: Record<string, unknown>) => void; onCancel: () => void; busy: boolean;
  /** remember the inputs under this name (one per workflow) */
  rememberAs?: string;
}) {
  const [saved] = useState(() => recall(rememberAs));
  const [values, setValues] = useState<Record<string, string>>(saved.values ?? {});
  const [jsonMode, setJsonMode] = useState(saved.jsonMode === true);
  const [jsonText, setJsonText] = useState(saved.jsonText ?? "{}");
  const [error, setError] = useState("");
  const hadSaved = Boolean(saved.jsonMode ? saved.jsonText && saved.jsonText !== "{}"
    : Object.values(saved.values ?? {}).some((v) => v.trim()));

  function clearRemembered() {
    remember(rememberAs, null);
    setValues({});
    setJsonText("{}");
    setError("");
  }
  const asObject = useMemo(
    () => Object.fromEntries(inputNames.map((n) => [n, guessValue(values[n] ?? "")])), [inputNames, values]);

  useEffect(() => {
    const close = (e: KeyboardEvent) => { if (e.key === "Escape") onCancel(); };
    window.addEventListener("keydown", close);
    return () => window.removeEventListener("keydown", close);
  }, [onCancel]);

  function switchToJson() {
    setJsonText(JSON.stringify(asObject, null, 2));
    setJsonMode(true);
    setError("");
  }

  function submit(event: React.FormEvent) {
    event.preventDefault();
    if (!jsonMode && inputNames.length === 0) {   // the optional free-text box
      const message = (values.message ?? "").trim();
      remember(rememberAs, { values: { message: values.message ?? "" }, jsonMode: false });
      return onRun(message ? { message } : {});
    }
    if (!jsonMode) {
      const missing = inputNames.filter((n) => !(values[n] ?? "").trim());
      if (missing.length) return setError(`Please fill in: ${missing.join(", ")}.`);
      remember(rememberAs, { values, jsonMode: false });   // kept before the run starts, so a failed run keeps it too
      return onRun(asObject);
    }
    try {
      const parsed = JSON.parse(jsonText || "{}");
      if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) throw new Error();
      remember(rememberAs, { jsonText, jsonMode: true });
      onRun(parsed as Record<string, unknown>);
    } catch {
      setError('This is not valid JSON. It must look like {"topic": "Alan_Turing"} - keys and text in double quotes.');
    }
  }

  // Rendered straight into <body> so no editor panel (canvas, split view, hephaestus) can cover or clip it.
  return createPortal(
    <div className="rd-backdrop" role="presentation" onMouseDown={(e) => { if (e.target === e.currentTarget) onCancel(); }}>
      <form className="rd-card" role="dialog" aria-modal="true" aria-labelledby="rd-title" onSubmit={submit}>
        <h2 id="rd-title">Run this workflow</h2>
        {!jsonMode && inputNames.length === 0 && (
          <label className="field">
            <span>What should it work on? <span className="muted">(optional)</span></span>
            <textarea className="input-field" rows={3} autoFocus value={values.message ?? ""}
                      placeholder="e.g. Shah Rukh Khan, Taylor Swift, Lionel Messi"
                      onChange={(e) => { setValues({ ...values, message: e.target.value }); setError(""); }} />
            <small className="muted">An AI Agent gets this text along with its task. Leave it empty if the task says it all.</small>
          </label>
        )}
        {!jsonMode && inputNames.length > 0 && (
          <>
            <p className="muted help-small">Your blocks use these inputs (written as <code>{"{{ $trigger.name }}"}</code> in their settings):</p>
            {inputNames.map((name, index) => (
              <label key={name} className="field">
                <span>{name.replace(/_/g, " ")}</span>
                <input className="input-field" value={values[name] ?? ""} autoFocus={index === 0}
                       onChange={(e) => { setValues({ ...values, [name]: e.target.value }); setError(""); }} />
              </label>
            ))}
          </>
        )}
        {jsonMode && (
          <label className="field">
            <span>Run input (JSON)</span>
            <textarea className="input-field nf-mono" rows={7} value={jsonText} autoFocus
                      onChange={(e) => { setJsonText(e.target.value); setError(""); }} />
          </label>
        )}
        {hadSaved && (
          <p className="muted help-small">Filled in with what you used last time.{" "}
            <button className="link-button" type="button" onClick={clearRemembered}>Clear</button></p>
        )}
        {error && <p className="form-error" role="alert">{error}</p>}
        <div className="row-actions">
          <button className="btn primary" type="submit" disabled={busy}>{busy ? "Starting…" : "▶ Run"}</button>
          <button className="btn" type="button" onClick={onCancel}>Cancel</button>
          {!jsonMode && <button className="link-button rd-json" type="button" onClick={switchToJson}>Edit as JSON</button>}
        </div>
      </form>
    </div>,
    document.body,
  );
}
