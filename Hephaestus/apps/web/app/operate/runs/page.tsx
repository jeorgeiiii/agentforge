"use client";
/**
 * Operate > Runs - /operate/runs
 * Every run across all agents, newest first, with a status filter. A row opens the run inspector.
 */
import { Play } from "lucide-react";
import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { EmptyState, ListSkeleton } from "@/components/feedback";
import StatusChip, { runTone } from "@/components/status-chip";
import { listWorkspaceRuns, type WorkspaceRun } from "@/lib/api";
import { RUN_STATUS, timeAgo } from "@/lib/format";
import { useSession } from "@/lib/session";

const FILTERS = [
  { id: "all", label: "All" },
  { id: "paused", label: "Waiting for approval" },
  { id: "failed", label: "Failed" },
  { id: "running", label: "Running" },
  { id: "success", label: "Done" },
];

export default function RunsPage() {
  const { workspace } = useSession();
  const [runs, setRuns] = useState<WorkspaceRun[] | null>(null);
  const [error, setError] = useState("");
  const [filter, setFilter] = useState("all");

  useEffect(() => {
    listWorkspaceRuns(workspace!.id, 300).then(setRuns).catch((r) => setError(r instanceof Error ? r.message : "Could not load runs."));
  }, [workspace]);

  const shown = useMemo(() => (runs ?? []).filter((r) => filter === "all" || r.status === filter
    || (filter === "running" && (r.status === "queued" || r.status === "waiting"))), [runs, filter]);

  return (
    <>
      <div className="chip-row" role="group" aria-label="Show runs">
        {FILTERS.map((f) => (
          <button key={f.id} type="button" className={`chip${filter === f.id ? " active" : ""}`} aria-pressed={filter === f.id}
                  onClick={() => setFilter(f.id)}>
            {f.label}{runs ? ` (${f.id === "all" ? runs.length : runs.filter((r) => r.status === f.id || (f.id === "running" && (r.status === "queued" || r.status === "waiting"))).length})` : ""}
          </button>
        ))}
      </div>
      {error && <p className="form-error" role="alert">{error}</p>}
      {runs === null && !error && <ListSkeleton rows={5} />}
      {runs && shown.length === 0 && (
        <EmptyState icon={Play} title={filter === "all" ? "No runs yet" : "No runs here"}>
          {filter === "all" ? "Runs appear here when agents are started by a person, a schedule, a webhook or a chat." : "Nothing matches this filter."}
        </EmptyState>
      )}
      {shown.length > 0 && (
        <div className="table-card">
          <table className="data-table">
            <thead>
              <tr><th scope="col">Agent</th><th scope="col">Status</th><th scope="col">Started by</th><th scope="col">Started</th><th scope="col">Took</th></tr>
            </thead>
            <tbody>
              {shown.map((r) => (
                <tr key={r.id}>
                  <th scope="row"><Link href={`/graphs/${r.graph_id}/runs/${r.id}`}>{r.graph_name}</Link>
                    {r.error && <div className="muted cell-note">{r.error.slice(0, 120)}</div>}</th>
                  <td><StatusChip tone={runTone(r.status)}>{RUN_STATUS[r.status] ?? r.status}</StatusChip></td>
                  <td className="muted">{r.trigger_kind === "manual" ? "A person" : r.trigger_kind[0].toUpperCase() + r.trigger_kind.slice(1)}</td>
                  <td className="muted">{timeAgo(r.created_at)}</td>
                  <td className="muted">{r.finished_at ? duration(r.created_at, r.finished_at) : "-"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}

function duration(start: string, end: string) {
  const s = Math.max(0, Math.round((new Date(end).getTime() - new Date(start).getTime()) / 1000));
  return s < 60 ? `${s}s` : s < 3600 ? `${Math.round(s / 60)} min` : `${(s / 3600).toFixed(1)} h`;
}
