"use client";
/**
 * Operate > Fleet - /operate/fleet (PRD R-18 fleet view, R-12 kill switch)
 * Every agent with its status, last run, runs and error rate over 7 days, and cost.
 * Pause stops one agent at once (new runs refused, running ones stopped); owners can pause the whole workspace.
 */
import { Boxes, CirclePause, CirclePlay, OctagonPause } from "lucide-react";
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { EmptyState, ListSkeleton } from "@/components/feedback";
import StatusChip, { runTone } from "@/components/status-chip";
import { getFleet, pauseAgent, pauseWorkspaceAgents, resumeAgent, resumeWorkspaceAgents, type Fleet, type FleetAgent } from "@/lib/api";
import { RUN_STATUS, money, timeAgo } from "@/lib/format";
import { usePermissions } from "@/lib/permissions";
import { useSession } from "@/lib/session";

export default function FleetPage() {
  const { workspace } = useSession();
  const ws = workspace!.id;
  const { can } = usePermissions();
  const isOwner = can("operate.fleet.pause");
  const canAct = (a: FleetAgent) => isOwner || a.my_access === "edit" || a.my_access === "manage";
  const [fleet, setFleet] = useState<Fleet | null>(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState<string>("");

  const load = useCallback(() => getFleet(ws).then(setFleet).catch((r) => setError(r instanceof Error ? r.message : "Could not load the fleet.")), [ws]);
  useEffect(() => { void load(); }, [load]);

  async function act(key: string, run: () => Promise<{ stopped_runs?: number } | object>, done: string) {
    setBusy(key); setError(""); setNotice("");
    try {
      const result = (await run()) as { stopped_runs?: number };
      setNotice(result.stopped_runs ? `${done} ${result.stopped_runs} running ${result.stopped_runs === 1 ? "run was" : "runs were"} stopped.` : done);
      await load();
    } catch (r) {
      setError(r instanceof Error ? r.message : "That did not work.");
    } finally {
      setBusy("");
    }
  }

  function pauseAll() {
    if (!window.confirm("Pause every agent in this workspace? New runs are refused and running ones stop at their next step.")) return;
    void act("all", () => pauseWorkspaceAgents(ws), "All agents are paused.");
  }

  if (!fleet && !error) return <ListSkeleton rows={4} />;
  return (
    <>
      {error && <p className="form-error" role="alert">{error}</p>}
      {notice && <p className="banner info" role="status">{notice}</p>}
      {fleet && (
        <>
          <div className={`kill-switch${fleet.workspace_paused ? " on" : ""}`}>
            <OctagonPause size={22} aria-hidden />
            <div>
              <strong>{fleet.workspace_paused ? "Every agent in this workspace is paused" : "Stop everything"}</strong>
              <span>{fleet.workspace_paused
                ? "No agent can start a run until an owner resumes them."
                : "Pause every agent at once, for example if something looks wrong. Owners only."}</span>
            </div>
            {isOwner && (fleet.workspace_paused
              ? <button className="btn primary" disabled={busy === "all"} onClick={() => void act("all", () => resumeWorkspaceAgents(ws), "Agents can run again.")}>Resume all</button>
              : <button className="btn danger" disabled={busy === "all"} onClick={pauseAll}>Pause all agents</button>)}
          </div>

          {fleet.agents.length === 0 ? (
            <EmptyState icon={Boxes} title="No agents yet" action={<Link className="btn primary" href="/build">Go to Build</Link>}>
              Agents you build appear here with their health, runs and cost.
            </EmptyState>
          ) : (
            <div className="table-card">
              <table className="data-table">
                <thead>
                  <tr>
                    <th scope="col">Agent</th><th scope="col">Owner</th><th scope="col">Status</th><th scope="col">Last run</th>
                    <th scope="col" className="num">Runs ({fleet.window_days} days)</th><th scope="col" className="num">Error rate</th>
                    <th scope="col" className="num">Cost</th><th scope="col"><span className="sr-only">Actions</span></th>
                  </tr>
                </thead>
                <tbody>
                  {fleet.agents.map((a) => (
                    <tr key={a.id}>
                      <th scope="row">{a.my_access === "view" ? a.name : <Link href={`/editor/${a.id}`}>{a.name}</Link>}
                        {a.visibility === "private" && <span className="muted"> · Private</span>}</th>
                      <td>{a.owner ? <span title={a.owner.email}>{a.owner.name}</span>
                                   : <span className="muted">No owner</span>}</td>
                      <td><StatusChip tone={a.status === "live" ? "good" : a.status === "paused" ? "warn" : "neutral"}>
                        {a.status === "live" ? `Live · v${a.published_version}` : a.status === "paused" ? "Paused" : "Draft"}</StatusChip></td>
                      <td>{a.last_run
                        ? <Link href={`/graphs/${a.id}/runs/${a.last_run.id}`} className="cell-link">
                            <StatusChip tone={runTone(a.last_run.status)}>{RUN_STATUS[a.last_run.status] ?? a.last_run.status}</StatusChip>
                            <span className="muted">{timeAgo(a.last_run.at)}</span></Link>
                        : <span className="muted nowrap">Never run</span>}</td>
                      <td className="num">{a.runs_7d}</td>
                      <td className={`num${a.error_rate && a.error_rate >= 0.2 ? " bad-text" : ""}`}>{a.error_rate === null ? "-" : `${Math.round(a.error_rate * 100)}%`}</td>
                      <td className="num">{money(a.cost_7d_usd)}</td>
                      <td className="actions">
                        {canAct(a) && (a.paused
                          ? <button className="btn small" disabled={busy === `g${a.id}`} onClick={() => void act(`g${a.id}`, () => resumeAgent(a.id), `${a.name} can run again.`)}>
                              <CirclePlay size={16} aria-hidden /> Resume</button>
                          : <button className="btn small" disabled={busy === `g${a.id}` || fleet.workspace_paused}
                                    onClick={() => void act(`g${a.id}`, () => pauseAgent(a.id), `${a.name} is paused.`)}>
                              <CirclePause size={16} aria-hidden /> Pause</button>)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}
    </>
  );
}
