"use client";
/**
 * Run viewer - opens next to the canvas right after ▶ Run, written for people who don't read code.
 *   - a plain headline: Working on step 3 of 7 / Finished / Waiting for your approval / Stopped at "Check invoices"
 *   - every step by the name it has on the canvas, with its status; click a step to see what it produced
 *   - problems explained in plain words + what to do (technical details folded away)
 *   - Approve / Reject right here when the workflow waits for a person
 *   - "Please check": every warning any step raised, in one list
 * Checks the run every second until it finishes; canvas blocks turn green / red via onNodeStatus.
 */
import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { createPortal } from "react-dom";
import { decideApproval, getRunDetails, retryRun, type RunDetails, type RunNodeDetail } from "@/lib/api";
import { ResultView } from "../../run-view";

const ACTIVE = new Set(["queued", "running", "waiting", "pending"]);
export type BlockInfo = { label: string; type: string };

/** Plain-language explanation of an error message: what happened + what the person can do. */
export function explainError(raw: string | null | undefined): { title: string; hint: string } {
  const text = raw ?? "";
  const rules: [RegExp, string, string][] = [
    [/429|rate.?limit|too many requests|quota|tokens per day|TPD|TPM/i, "The AI service is busy or today's AI limit is used up",
     "Wait a few minutes and run again, or pick another AI model in this step's settings."],
    [/model_not_found|model[^.]{0,40}(does not exist|not found|decommissioned|not available|no longer supported)/i,
     "The AI model name isn't available on your AI key",
     "Click this step and change \"model\" to a model your provider offers (for Groq, e.g. openai/gpt-oss-120b), then run again."],
    [/has no attribute|is undefined|'[^']+' is not defined/i, "This step used a value an earlier step didn't produce",
     "Open the earlier step below (▸) to see what it really returned, then match the name in this step's settings. "
     + "An AI Agent's answer is in .json.text (or .json.json when JSON output is on)."],
    [/approval/i, "This change needs a person's approval first",
     "Add a Human Approval step before this one, then run again."],
    [/data-protection agreement|data agreement|sensitive data/i, "This workflow handles sensitive data",
     "Use an AI key from a provider you have a data agreement with, and mark that key with \"data_agreement\": true."],
    [/temporal|worker|unable to start|503/i, "The workflow engine is not running",
     "Ask whoever set up Hephaestus to start the worker, then run again."],
    [/saved key|credential|api key|api_key|401|403|unauthori[sz]ed|forbidden|invalid.*token/i,
     "A saved key is missing, wrong or not allowed", "Open Saved keys and check the key this step uses."],
    [/changed since|different from the approved preview/i, "The records changed after they were approved",
     "Run the workflow again so the new values can be previewed and approved."],
    [/database said|could not connect|connection refused|timed? ?out|timeout|could not reach/i,
     "Couldn't get an answer from a connected system", "Check the connection (Company data → Test connection, or the integration's key) and try again."],
    [/not found|404|no record|does not exist|there is no/i, "Something this step looked for doesn't exist",
     "Check names and ids in this step's settings (for example a table, column or record id)."],
    [/must be|is not a|needs|required|missing|pick |say which|list the/i, "A setting in this step needs fixing",
     "Click the step on the canvas and check its settings - the message below says which one."],
  ];
  for (const [pattern, title, hint] of rules) if (pattern.test(text)) return { title, hint };
  return { title: "This step couldn't finish", hint: "Read the details below, or ask the assistant to explain and fix it." };
}

/** Warnings a step's output raised (needs_attention, warnings, problems, blocked/skipped people ...). */
function stepWarnings(output: unknown): string[] {
  if (!output || typeof output !== "object") return [];
  const main = (output as Record<string, unknown>).main ?? output;
  if (!main || typeof main !== "object") return [];
  const o = main as Record<string, unknown>;
  const found: string[] = [];
  for (const key of ["warnings", "problems"]) {
    const list = o[key];
    if (Array.isArray(list)) found.push(...list.filter((x) => typeof x === "string") as string[]);
  }
  if (typeof o.blocked_count === "number" && o.blocked_count > 0) found.push(`${o.blocked_count} people may not be contacted (no consent or opted out)`);
  if (Array.isArray(o.skipped) && o.skipped.length) found.push(`${o.skipped.length} recipient(s) skipped - they may not be contacted`);
  if (Array.isArray(o.unscheduled) && o.unscheduled.length) found.push(`${o.unscheduled.length} request(s) could not be scheduled`);
  if (Array.isArray(o.violations) && o.violations.length) found.push(`${o.violations.length} rule problem(s) found`);
  return [...new Set(found)].slice(0, 20);
}

function plainStatus(status: string): { word: string; tone: "ok" | "wait" | "err" | "idle" } {
  if (status === "success" || status === "completed") return { word: "Done", tone: "ok" };
  if (status === "paused" || status === "waiting") return { word: "Waiting for approval", tone: "wait" };
  if (ACTIVE.has(status)) return { word: "Working…", tone: "wait" };
  if (status === "skipped") return { word: "Skipped", tone: "idle" };
  if (status === "cancelled") return { word: "Stopped", tone: "idle" };
  if (status === "not_started") return { word: "Not started yet", tone: "idle" };
  return { word: "Problem", tone: "err" };
}

export default function RunResult({ graphId, runId, blocks, onClose, onNodeStatus, onNewRun }: {
  graphId: number; runId: number; blocks: Record<string, BlockInfo>; onClose: () => void;
  onNodeStatus: (statuses: Record<string, string>) => void; onNewRun?: (runId: number) => void;
}) {
  const [details, setDetails] = useState<RunDetails | null>(null);
  const [loadError, setLoadError] = useState("");
  const [open, setOpen] = useState<string | null>(null);
  const [wide, setWide] = useState(false);
  const [comment, setComment] = useState("");
  const [deciding, setDeciding] = useState(false);
  const [refresh, setRefresh] = useState(0);
  const [startedAt] = useState(() => Date.now());
  const [now, setNow] = useState(() => Date.now());

  useEffect(() => {
    let stopped = false;
    let timer: ReturnType<typeof setTimeout>;
    async function check() {
      try {
        const next = await getRunDetails(graphId, runId);
        if (stopped) return;
        setDetails(next);
        setLoadError("");
        onNodeStatus(Object.fromEntries(next.nodes.map((n) => [n.node_id, n.status])));
        if (ACTIVE.has(next.run.status) || next.run.status === "paused") timer = setTimeout(check, 1000);
      } catch (e) {
        if (stopped) return;
        setLoadError(e instanceof Error ? e.message : "Could not load the run.");
        timer = setTimeout(check, 3000);
      }
    }
    void check();
    return () => { stopped = true; clearTimeout(timer); };
  }, [graphId, runId, onNodeStatus, refresh]);

  useEffect(() => {
    const tick = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(tick);
  }, []);

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => { if (event.key === "Escape") onClose(); };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  const status = details?.run.status ?? "queued";
  const running = ACTIVE.has(status);
  const waiting = status === "paused" && !!details?.run.waiting_for;
  const label = (id: string) => blocks[id]?.label ?? id.replace(/^tool:/, "tool: ");

  // steps that ran (in order) + canvas blocks that have not started yet
  const steps: RunNodeDetail[] = useMemo(() => {
    const ran = details?.nodes ?? [];
    const seen = new Set(ran.map((n) => n.node_id));
    const rest = Object.keys(blocks).filter((id) => !seen.has(id)).map((id) => ({
      node_id: id, status: running || waiting ? "not_started" : "skipped", error: null, started_at: null,
      finished_at: null, duration_ms: null, output: null, agent: null,
    }));
    return [...ran, ...rest].filter((n) => !["start", "end"].includes(blocks[n.node_id]?.type ?? ""));
  }, [details, blocks, running, waiting]);

  const done = steps.filter((s) => s.status === "success").length;
  const failed = steps.find((s) => s.error || ["failed", "error"].includes(s.status));
  const allWarnings = steps.flatMap((s) => stepWarnings(s.output).map((w) => ({ step: label(s.node_id), text: w })));
  const runProblem = details?.run.error ?? failed?.error ?? null;
  const problem = runProblem ? explainError(runProblem) : null;
  const elapsed = details?.run.duration_ms != null ? details.run.duration_ms / 1000 : (now - startedAt) / 1000;
  const lastOutput = [...(details?.nodes ?? [])].reverse().find((n) => n.status === "success" && n.output != null)?.output;

  let headline: string;
  let tone: "ok" | "wait" | "err";
  if (!details) { headline = "Starting your workflow…"; tone = "wait"; }
  else if (waiting) { headline = "Waiting for your approval"; tone = "wait"; }
  else if (status === "queued") {
    headline = (now - startedAt) > 15000 ? "Still waiting to start - the workflow engine may be off" : "Getting ready…"; tone = "wait";
  } else if (running) { headline = `Working on step ${Math.min(done + 1, steps.length)} of ${steps.length}`; tone = "wait"; }
  else if (status === "success") { headline = allWarnings.length ? "Finished - a few things need a look" : "Finished"; tone = allWarnings.length ? "wait" : "ok"; }
  else if (status === "cancelled") { headline = "Stopped"; tone = "err"; }
  else { headline = failed ? `Stopped at "${label(failed.node_id)}"` : "Something went wrong"; tone = "err"; }

  async function decide(approved: boolean) {
    if (!details?.run.waiting_for) return;
    setDeciding(true);
    try {
      await decideApproval(graphId, runId, details.run.waiting_for.node_id, approved, comment);
      setComment("");
      setRefresh((r) => r + 1);
    } catch (e) {
      setLoadError(e instanceof Error ? e.message : "Could not send your decision.");
    } finally {
      setDeciding(false);
    }
  }

  async function runAgain() {
    try {
      const next = await retryRun(graphId, runId);
      onNewRun?.(next.id);
    } catch (e) {
      setLoadError(e instanceof Error ? e.message : "Could not start again.");
    }
  }

  return createPortal(
    <aside className={`rv2 ${wide ? "rv2-wide" : ""}`} aria-live="polite" aria-label={`Run ${runId}`}>
      <header className="rv2-head">
        <div className={`rv2-hero rv2-${tone}`}>
          <span className="rv2-icon" aria-hidden>{tone === "ok" ? "✓" : tone === "err" ? "!" : running || !details ? <span className="rv2-spin" /> : "…"}</span>
          <div>
            <h2 className="rv2-title">{headline}</h2>
            <p className="rv2-sub">
              {steps.length > 0 && `${done} of ${steps.length} steps done`}
              {` · ${elapsed < 60 ? `${elapsed.toFixed(0)} s` : `${Math.floor(elapsed / 60)} min ${Math.round(elapsed % 60)} s`}`}
              {details?.cost.total_cost_usd ? ` · AI cost about $${details.cost.total_cost_usd.toFixed(3)}` : ""}
            </p>
          </div>
        </div>
        <div className="rv2-head-actions">
          <button type="button" className="rv2-iconbtn" onClick={() => setWide(!wide)} title={wide ? "Smaller" : "Bigger"}
                  aria-label={wide ? "Make the panel smaller" : "Make the panel bigger"}>{wide ? "⇲" : "⤢"}</button>
          <button type="button" className="rv2-iconbtn" onClick={onClose} aria-label="Close (Esc)" title="Close (Esc)">✕</button>
        </div>
      </header>
      {steps.length > 0 && (
        <div className="rv2-progress" role="progressbar" aria-valuemin={0} aria-valuemax={steps.length} aria-valuenow={done}>
          <span style={{ width: `${(done / steps.length) * 100}%` }} className={`rv2-${tone}`} />
        </div>
      )}

      <div className="rv2-body">
        {loadError && <p className="rv2-note rv2-note-err">{loadError}</p>}

        {status === "queued" && (now - startedAt) > 15000 && (
          <div className="rv2-card rv2-card-wait">
            <strong>Nothing has started yet.</strong>
            <p>The part of Hephaestus that runs workflows (the worker) may be switched off. Ask whoever set it up to start it - your run will continue on its own.</p>
          </div>
        )}

        {waiting && details?.run.waiting_for && (
          <section className="rv2-card rv2-card-approve">
            <h3>Your decision is needed</h3>
            <p className="rv2-big">{details.run.waiting_for.message || `"${label(details.run.waiting_for.node_id)}" needs a person to approve before the workflow continues.`}</p>
            {lastOutput != null && (
              <details className="rv2-preview" open>
                <summary>What you are approving</summary>
                <ResultView output={lastOutput} />
              </details>
            )}
            <textarea className="input-field" rows={2} placeholder="Comment (optional) - e.g. why you approve or reject"
                      value={comment} onChange={(e) => setComment(e.target.value)} aria-label="Comment" />
            <div className="rv2-actions">
              <button type="button" className="btn primary rv2-bigbtn" disabled={deciding} onClick={() => void decide(true)}>✓ Approve</button>
              <button type="button" className="btn danger rv2-bigbtn" disabled={deciding} onClick={() => void decide(false)}>✕ Reject</button>
            </div>
          </section>
        )}

        {problem && !running && (
          <section className="rv2-card rv2-card-err">
            <h3>{problem.title}</h3>
            <p><strong>What you can do:</strong> {problem.hint}</p>
            <details>
              <summary>Technical details</summary>
              <pre className="rv-json">{runProblem}</pre>
            </details>
          </section>
        )}

        {status === "success" && (
          <section className="rv2-card rv2-card-ok">
            <h3>Result</h3>
            <ResultView output={details?.run.output} />
          </section>
        )}

        {allWarnings.length > 0 && (
          <section className="rv2-card rv2-card-wait">
            <h3>Please check ({allWarnings.length})</h3>
            <ul className="rv2-warnings">
              {allWarnings.map((w, i) => <li key={i}><span className="muted">{w.step}:</span> {w.text}</li>)}
            </ul>
          </section>
        )}

        <section>
          <h3 className="rv2-h3">Steps</h3>
          <ol className="rv2-steps">
            {steps.map((step, index) => {
              const s = plainStatus(step.status);
              const isOpen = open === step.node_id;
              const canOpen = step.output != null || !!step.error;
              const warnings = stepWarnings(step.output);
              return (
                <li key={step.node_id} className={`rv2-step rv2-step-${s.tone}`}>
                  <button type="button" className="rv2-step-row" disabled={!canOpen} aria-expanded={isOpen}
                          onClick={() => setOpen(isOpen ? null : step.node_id)}>
                    <span className={`rv2-dot rv2-${s.tone}`} aria-hidden>
                      {s.tone === "ok" ? "✓" : s.tone === "err" ? "!" : ACTIVE.has(step.status) ? <span className="rv2-spin" /> : index + 1}
                    </span>
                    <span className="rv2-step-name">{label(step.node_id)}</span>
                    {warnings.length > 0 && <span className="rv2-chip rv2-chip-wait">{warnings.length} to check</span>}
                    <span className={`rv2-chip rv2-chip-${s.tone}`}>{s.word}</span>
                    {step.duration_ms != null && <span className="muted rv2-time">{step.duration_ms < 1000 ? `${step.duration_ms} ms` : `${(step.duration_ms / 1000).toFixed(1)} s`}</span>}
                    {canOpen && <span className="rv2-caret" aria-hidden>{isOpen ? "▾" : "▸"}</span>}
                  </button>
                  {isOpen && (
                    <div className="rv2-step-body">
                      {step.error && (() => {
                        const e = explainError(step.error);
                        return (
                          <div className="rv2-note rv2-note-err">
                            <strong>{e.title}.</strong> {e.hint}
                            <details><summary>Technical details</summary><pre className="rv-json">{step.error}</pre></details>
                          </div>
                        );
                      })()}
                      {step.output != null && <ResultView output={step.output} />}
                    </div>
                  )}
                </li>
              );
            })}
          </ol>
        </section>
      </div>

      <footer className="rv2-foot">
        {!running && !waiting && details?.can_retry && (
          <button type="button" className="btn primary" onClick={() => void runAgain()}>↻ Run again</button>
        )}
        <Link className="btn" href={`/graphs/${graphId}/runs/${runId}`}>Full history &amp; cost</Link>
        <button type="button" className="btn" onClick={onClose}>Close</button>
      </footer>
    </aside>,
    document.body,
  );
}
