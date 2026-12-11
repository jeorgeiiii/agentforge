"use client";
/**
 * Agents inside apps (slice 2): the agent form, the agent chat, and the panel a table row action opens.
 * Every run uses the agent's published version and is started as the person using the app.
 */
import { Bot, CircleAlert, Lock, Send, X } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError, getBlockAgent, readBlockRun, startBlockRun, type BlockAgent, type BlockRun } from "@/lib/api";
import { RUN_STATUS } from "@/lib/format";

type Version = "live" | "draft";
const DONE = new Set(["success", "failed", "cancelled"]);
const label = (key: string) => key.replace(/_/g, " ").replace(/^./, (c) => c.toUpperCase());

/**
 * Polls a run until it finishes: every 1.5 s, at most 10 minutes. Stops for good when the component goes away,
 * when the server answers with a lasting error (no access, not found), or at the time limit, and always calls
 * onEnd so the form or chat never stays stuck on "Working…".
 */
function usePolledRun(appId: number | string, blockId: string, version: Version) {
  const [run, setRun] = useState<BlockRun | null>(null);
  const [problem, setProblem] = useState("");
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const generation = useRef(0); // bumped on unmount and on every new follow(): older loops stop
  useEffect(() => () => { generation.current += 1; if (timer.current) clearTimeout(timer.current); }, []);
  const follow = useCallback((runId: number, onEnd?: (r: BlockRun | null) => void) => {
    if (timer.current) clearTimeout(timer.current);
    const mine = ++generation.current;
    const started = Date.now();
    setProblem("");
    const tick = async () => {
      let next = 1500;
      try {
        const r = await readBlockRun(appId, blockId, runId, version);
        if (mine !== generation.current) return;
        setRun(r);
        if (DONE.has(r.status)) { onEnd?.(r); return; }
        if (r.status === "paused") next = 5000; // waiting for a person: no need to ask often
      } catch (e) {
        if (mine !== generation.current) return;
        if (e instanceof ApiError && e.status >= 400 && e.status < 500 && e.status !== 429) {
          setProblem(e.message); onEnd?.(null); return;
        }
      }
      if (Date.now() - started >= 600_000) {
        setProblem("It is still running. Check back later, or look for the result in Runs.");
        onEnd?.(null); return;
      }
      timer.current = setTimeout(() => void tick(), next);
    };
    void tick();
  }, [appId, blockId, version]);
  return { run, setRun, problem, follow };
}

/** The agent's answer: text when it is text (or has a message/reply/text field), otherwise a short key-value list. */
export function AgentOutput({ output }: { output: unknown }) {
  if (output === null || output === undefined) return null;
  if (typeof output === "string") return <p className="ab-answer">{output}</p>;
  if (typeof output === "object" && !Array.isArray(output)) {
    const o = output as Record<string, unknown>;
    for (const key of ["message", "reply", "text", "answer", "output"]) if (typeof o[key] === "string") return <p className="ab-answer">{o[key] as string}</p>;
    return (
      <dl className="ab-kv">
        {Object.entries(o).slice(0, 30).map(([k, v]) => (
          <div key={k}><dt>{label(k)}</dt><dd>{typeof v === "object" ? JSON.stringify(v) : String(v)}</dd></div>
        ))}
      </dl>
    );
  }
  return <pre className="ab-pre">{JSON.stringify(output, null, 2)}</pre>;
}

function RunStatus({ run, problem }: { run: BlockRun | null; problem?: string }) {
  if (problem) return <p className="ab-run failed" role="alert"><CircleAlert size={16} aria-hidden /> {problem}</p>;
  if (!run) return null;
  if (run.status === "failed") return <p className="ab-run failed" role="alert"><CircleAlert size={16} aria-hidden /> It didn&apos;t work: {run.error || "the agent stopped with an error."}</p>;
  if (run.status === "paused") return <p className="ab-run" role="status">Waiting for approval. Someone who can approve it will see it in the Inbox.</p>;
  if (!DONE.has(run.status)) return <p className="ab-run" role="status"><span className="ab-dot" aria-hidden /> {RUN_STATUS[run.status] ?? "Working"}…</p>;
  return null;
}

function useAgent(appId: number | string, blockId: string, version: Version, refreshKey: number) {
  const [info, setInfo] = useState<BlockAgent | null>(null);
  const [error, setError] = useState<{ denied: boolean; message: string } | null>(null);
  useEffect(() => {
    setInfo(null); setError(null);
    getBlockAgent(appId, blockId, version).then(setInfo).catch((e) =>
      setError({ denied: e instanceof ApiError && e.status === 403, message: e instanceof Error ? e.message : "Could not load the agent." }));
  }, [appId, blockId, version, refreshKey]);
  return { info, error };
}

function AgentProblem({ info, error }: { info: BlockAgent | null; error: { denied: boolean; message: string } | null }) {
  if (error) return error.denied
    ? <div className="ab-state"><Lock size={18} aria-hidden /><span>You don&apos;t have access to this.</span></div>
    : <div className="ab-state error" role="alert"><CircleAlert size={18} aria-hidden /><span>{error.message}</span></div>;
  if (info && info.agent.published_version === null)
    return <div className="ab-state"><span>The agent “{info.agent.name}” is not published, so it can&apos;t run here.</span></div>;
  if (info?.agent.paused) return <div className="ab-state"><span>The agent “{info.agent.name}” is paused.</span></div>;
  return null;
}

export function AgentForm({ appId, blockId, version, config, refreshKey }: {
  appId: number | string; blockId: string; version: Version; config: Record<string, unknown>; refreshKey: number;
}) {
  const { info, error } = useAgent(appId, blockId, version, refreshKey);
  const [values, setValues] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const [startError, setStartError] = useState("");
  const { run, setRun, problem: pollProblem, follow } = usePolledRun(appId, blockId, version);
  if (error || (info && (info.agent.published_version === null || info.agent.paused))) return <AgentProblem info={info} error={error} />;
  if (!info) return <div className="ab-skeleton" aria-busy="true" aria-label="Loading" />;

  async function submit(e: React.FormEvent) {
    e.preventDefault(); setBusy(true); setStartError(""); setRun(null);
    try {
      const started = await startBlockRun(appId, blockId, version, { input: values });
      follow(started.run_id, () => setBusy(false));
    } catch (err) { setStartError(err instanceof Error ? err.message : "Could not start the agent."); setBusy(false); }
  }
  return (
    <form className="ab-agent-form" onSubmit={(e) => void submit(e)}>
      {info.inputs.length === 0 && <p className="muted">This agent needs no input.</p>}
      {info.inputs.map((name) => (
        <div key={name} className="ab-field">
          <label htmlFor={`${blockId}-${name}`}>{label(name)}</label>
          <input id={`${blockId}-${name}`} className="input-field" value={values[name] ?? ""} maxLength={2000}
                 onChange={(e) => setValues((v) => ({ ...v, [name]: e.target.value }))} />
        </div>
      ))}
      <div><button type="submit" className="btn primary" disabled={busy}>
        <Bot size={16} aria-hidden /> {busy ? "Working…" : String(config.submit_label || `Ask ${info.agent.name}`)}</button></div>
      {startError && <p className="form-error" role="alert">{startError}</p>}
      <RunStatus run={run} problem={pollProblem} />
      {run?.status === "success" && config.show_output !== false && <AgentOutput output={run.output} />}
    </form>
  );
}

type Message = { from: "me" | "agent"; text: string; failed?: boolean };

export function AgentChat({ appId, blockId, version, config, refreshKey }: {
  appId: number | string; blockId: string; version: Version; config: Record<string, unknown>; refreshKey: number;
}) {
  const { info, error } = useAgent(appId, blockId, version, refreshKey);
  const [messages, setMessages] = useState<Message[]>([]);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  // Only a label for this conversation; the server ties the real session to the signed-in person.
  const session = useRef(`c${Date.now().toString(36)}${Math.random().toString(36).slice(2, 8)}`);
  const list = useRef<HTMLDivElement>(null);
  const { run, follow } = usePolledRun(appId, blockId, version);
  useEffect(() => { list.current?.scrollTo({ top: list.current.scrollHeight }); }, [messages, run]);
  if (error || (info && (info.agent.published_version === null || info.agent.paused))) return <AgentProblem info={info} error={error} />;
  if (!info) return <div className="ab-skeleton" aria-busy="true" aria-label="Loading" />;
  if (!info.chat) return <div className="ab-state"><span>The agent “{info.agent.name}” has no chat trigger.</span></div>;

  async function send(e: React.FormEvent) {
    e.preventDefault();
    const message = text.trim();
    if (!message || busy) return;
    setText(""); setBusy(true); setMessages((m) => [...m, { from: "me", text: message }]);
    try {
      const started = await startBlockRun(appId, blockId, version, { message, session_id: session.current });
      follow(started.run_id, (r) => {
        if (!r) {
          setMessages((m) => [...m, { from: "agent", text: "No answer yet. The agent may still be working, or it stopped.", failed: true }]);
          setBusy(false); return;
        }
        const out = r.output as Record<string, unknown> | string | null;
        const reply = typeof out === "string" ? out
          : out && typeof out === "object" ? String(out.reply ?? out.message ?? out.text ?? out.answer ?? JSON.stringify(out)) : "";
        setMessages((m) => [...m, r.status === "success" ? { from: "agent", text: reply || "(no answer)" }
          : { from: "agent", text: r.error || "The agent could not answer.", failed: true }]);
        setBusy(false);
      });
    } catch (err) {
      setMessages((m) => [...m, { from: "agent", text: err instanceof Error ? err.message : "Could not send.", failed: true }]);
      setBusy(false);
    }
  }
  return (
    <div className="ab-chat">
      <div className="ab-chat-list" ref={list} aria-live="polite">
        {messages.length === 0 && <p className="muted">Ask {info.agent.name} something.</p>}
        {messages.map((m, i) => <div key={i} className={`ab-msg ${m.from}${m.failed ? " failed" : ""}`}>{m.text}</div>)}
        {busy && run?.status === "paused" && <div className="ab-msg agent">Waiting for approval in the Inbox…</div>}
        {busy && run?.status !== "paused" && <div className="ab-msg agent typing" aria-label="The agent is answering"><span /><span /><span /></div>}
      </div>
      <form className="ab-chat-input" onSubmit={(e) => void send(e)}>
        <input className="input-field" value={text} maxLength={4000} placeholder={String(config.placeholder || "Type a message")}
               onChange={(e) => setText(e.target.value)} aria-label={`Message to ${info.agent.name}`} />
        <button type="submit" className="btn primary" disabled={busy || !text.trim()} aria-label="Send"><Send size={16} aria-hidden /></button>
      </form>
    </div>
  );
}

/** Side panel for a table row action: runs the agent with the row's values and shows the answer. */
export function RowActionPanel({ appId, blockId, version, row, actionLabel, onClose }: {
  appId: number | string; blockId: string; version: Version; row: Record<string, unknown>; actionLabel: string; onClose: () => void;
}) {
  const { run, problem, follow } = usePolledRun(appId, blockId, version);
  const [error, setError] = useState("");
  const startedRef = useRef(false);
  useEffect(() => {
    if (startedRef.current) return; // one run per panel; each row gets its own panel (keyed by the row)
    startedRef.current = true;
    startBlockRun(appId, blockId, version, { input: row }).then((s) => follow(s.run_id))
      .catch((e) => setError(e instanceof Error ? e.message : "Could not start the agent."));
  }, [appId, blockId, version, row, follow]);
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") onClose(); };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [onClose]);
  return (
    <aside className="ab-side" role="dialog" aria-modal="false" aria-label={actionLabel}>
      <div className="ab-side-head"><strong>{actionLabel}</strong>
        <button type="button" className="btn small" onClick={onClose} aria-label="Close"><X size={14} aria-hidden /></button></div>
      <dl className="ab-kv">{Object.entries(row).slice(0, 12).map(([k, v]) => <div key={k}><dt>{label(k)}</dt><dd>{String(v ?? "")}</dd></div>)}</dl>
      {error && <p className="form-error" role="alert">{error}</p>}
      {!error && !run && !problem && <p className="ab-run" role="status"><span className="ab-dot" aria-hidden /> Starting…</p>}
      <RunStatus run={run} problem={problem} />
      {run?.status === "success" && <AgentOutput output={run.output} />}
    </aside>
  );
}
