"use client";
/**
 * Ontology > Tests (step 4): questions generated from THIS company's published Ontology and data (no AI), weighted by
 * the priority people set on types and properties - critical items get more and harder questions. Run them against
 * an agent; answers are graded by code (expected values, privacy: the real value must not appear, out-of-scope: no
 * company data). "Ready" only when every critical and high question passed.
 */
import { CheckCircle2, FlaskConical, Play, XCircle } from "lucide-react";
import { useEffect, useState } from "react";
import {
  generateTests, listGraphs, runTests, testReport,
  type Graph, type OntologyPriority, type TestReport, type TestSuite,
} from "@/lib/api";

const ORDER: OntologyPriority[] = ["critical", "high", "normal", "low"];
const KIND: Record<string, string> = { count: "Count", lookup: "Look-up", filter: "Filter", link: "Link", privacy: "Privacy", scope: "Out of scope" };

export default function Tests({ ws, canEdit }: { ws: number; canEdit: boolean }) {
  const [budget, setBudget] = useState(20);
  const [suite, setSuite] = useState<TestSuite | null>(null);
  const [skip, setSkip] = useState<Record<string, boolean>>({});
  const [graphs, setGraphs] = useState<Graph[]>([]);
  const [graphId, setGraphId] = useState<number | "">("");
  const [report, setReport] = useState<TestReport | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => { listGraphs(ws).then((g) => { setGraphs(g); setGraphId(g[0]?.id ?? ""); }).catch(() => setGraphs([])); }, [ws]);
  useEffect(() => {   // grade as runs finish
    if (!report || report.done) return;
    const timer = window.setTimeout(() => { testReport(report.id).then(setReport).catch(() => undefined); }, 4000);
    return () => window.clearTimeout(timer);
  }, [report]);

  async function generate() {
    setBusy(true); setError(""); setReport(null);
    try { const s = await generateTests(ws, budget); setSuite(s); setSkip({}); }
    catch (e) { setError(e instanceof Error ? e.message : "Could not make questions."); }
    finally { setBusy(false); }
  }
  async function run() {
    if (!suite || graphId === "") return;
    setBusy(true); setError("");
    try { setReport(await runTests(suite.id, Number(graphId), suite.questions.filter((q) => !skip[q.id]).map((q) => q.id))); }
    catch (e) { setError(e instanceof Error ? e.message : "Could not start the tests."); }
    finally { setBusy(false); }
  }

  const chosen = suite ? suite.questions.filter((q) => !skip[q.id]).length : 0;
  return (
    <section className="panel-box" aria-label="Auto tests">
      <h2><FlaskConical size={18} aria-hidden /> Test the agents on your own data</h2>
      <p className="muted">Questions are made from your <strong>published</strong> Ontology and your data, by code (no AI). Mark
        types and properties as <em>critical</em> or <em>high</em> on the Model tab to test them more. Private fields always
        get a privacy test: the real value must never appear in an answer.</p>
      {canEdit && <div className="row-actions">
        <label className="field"><span>Questions</span>
          <input className="input-field" type="number" min={3} max={50} value={budget}
                 onChange={(e) => setBudget(Math.max(3, Math.min(50, Number(e.target.value) || 20)))} /></label>
        <button type="button" className="btn primary" disabled={busy} onClick={() => void generate()}>
          <FlaskConical size={16} aria-hidden /> {busy && !suite ? "Making questions…" : "Make questions"}</button>
      </div>}
      {error && <p className="form-error" role="alert">{error}</p>}
      {suite && !report && (
        <>
          <p className="muted help-small">{suite.questions.length} questions · {ORDER.filter((p) => suite.by_priority[p])
            .map((p) => `${suite.by_priority[p]} ${p}`).join(" · ")} · Ontology version {suite.ontology_version}</p>
          {suite.problems && suite.problems.length > 0 && <ul className="dd-warnings">{suite.problems.map((p) => <li key={p}>⚠ {p}</li>)}</ul>}
          <table className="data-table" aria-label="Test questions">
            <thead><tr><th>Run</th><th>Priority</th><th>Kind</th><th>Question</th></tr></thead>
            <tbody>{suite.questions.map((q) => (
              <tr key={q.id}>
                <td><input type="checkbox" checked={!skip[q.id]} aria-label={`Run ${q.id}`}
                           onChange={(e) => setSkip({ ...skip, [q.id]: !e.target.checked })} /></td>
                <td>{q.priority}</td><td>{KIND[q.kind]}</td><td>{q.question}</td>
              </tr>))}</tbody>
          </table>
          <div className="row-actions">
            <label className="field"><span>Agent to test</span>
              <select className="input-field" value={graphId} onChange={(e) => setGraphId(e.target.value ? Number(e.target.value) : "")}>
                {graphs.map((g) => <option key={g.id} value={g.id}>{g.name}</option>)}</select></label>
            <button type="button" className="btn primary" disabled={busy || chosen === 0 || graphId === ""} onClick={() => void run()}>
              <Play size={16} aria-hidden /> Run {chosen} question{chosen === 1 ? "" : "s"}</button>
          </div>
          <p className="muted help-small">Each question is one run of the agent (normal checks, usage and audit apply).</p>
        </>
      )}
      {report && (
        <>
          <p className={`banner ${report.ready ? "info" : "warn"}`} role="status">
            {report.done
              ? report.ready ? <><CheckCircle2 size={16} aria-hidden /> Ready: every critical and high question passed.</>
                : <><XCircle size={16} aria-hidden /> Not ready: some critical or high questions failed - see below.</>
              : "Running… results appear as each run finishes."}
          </p>
          {report.note && <p className="banner warn" role="status">⚙ {report.note}</p>}
          <table className="data-table" aria-label="Results by priority">
            <thead><tr><th>Priority</th><th>Passed</th><th>Wrong answers</th><th>Agent setup problems</th><th>Running</th></tr></thead>
            <tbody>{ORDER.filter((p) => report.summary[p]).map((p) => { const s = report.summary[p]!; return (
              <tr key={p}><td><strong>{p}</strong></td><td>{s.passed}/{s.total}</td><td>{s.failed}</td><td>{s.setup_problems}</td><td>{s.running}</td></tr>); })}</tbody>
          </table>
          <table className="data-table" aria-label="Test results">
            <thead><tr><th>Result</th><th>Kind of problem</th><th>Priority</th><th>Question</th><th>Why</th><th>Run</th></tr></thead>
            <tbody>{report.results.map((r) => (
              <tr key={r.id}>
                <td>{r.status === "pass" ? "✅ pass" : r.status === "fail" ? "❌ fail" : r.status === "error" ? "⚠ error" : "…"}</td>
                <td className="help-small">{r.status === "pass" || r.status === "running" ? "—" : r.category === "setup" ? "agent setup" : "wrong answer"}</td>
                <td>{r.priority}</td><td>{r.question}</td><td className="help-small">{r.reason}</td>
                <td>{r.run_id ? <a href={`/graphs/${report.graph_id}/runs/${r.run_id}`}>#{r.run_id}</a> : "—"}</td>
              </tr>))}</tbody>
          </table>
          <div className="row-actions"><button type="button" className="btn" onClick={() => setReport(null)}>Back to the questions</button></div>
        </>
      )}
    </section>
  );
}
