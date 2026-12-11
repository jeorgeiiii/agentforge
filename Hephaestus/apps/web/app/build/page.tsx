"use client";
/**
 * Build > Agents and workflows - /build
 * Every workflow in the workspace, with its state (draft, live, paused) and when it last changed.
 */
import { Lock, Workflow } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { EmptyState, ListSkeleton } from "@/components/feedback";
import StatusChip from "@/components/status-chip";
import { ApiError, createGraph, listGraphs, listMembers, type Graph } from "@/lib/api";
import { timeAgo } from "@/lib/format";
import { STUDIO, useModules } from "@/lib/modules";
import { usePermissions } from "@/lib/permissions";
import { useSession } from "@/lib/session";

const defaultGraphDefinition = {
  nodes: [
    { id: "start", type: "start", config: {} },
    { id: "end", type: "end", config: {} },
  ],
  // Start -> End only: every block added from the list is put in between, already connected
  edges: [{ source: "start", target: "end" }],
};

export default function BuildPage() {
  const router = useRouter();
  const { status, workspace, user } = useSession();
  const { can } = usePermissions();
  const [owners, setOwners] = useState<Map<number, string>>(new Map());
  const [graphs, setGraphs] = useState<Graph[] | null>(null);
  const [error, setError] = useState("");
  const [creating, setCreating] = useState(false);
  const { has } = useModules();
  const canEdit = has(...STUDIO) && can("build.agents.create");
  useEffect(() => {
    if (status !== "signed-in" || !workspace) return;
    listMembers(workspace.id).then((ms) => setOwners(new Map(ms.map((m) => [m.user_id, m.name || m.email])))).catch(() => undefined);
  }, [status, workspace]);
  const ownerName = (g: Graph) => !g.owner_id ? null : g.owner_id === user?.id ? "You" : owners.get(g.owner_id) ?? null;

  useEffect(() => {
    if (status === "loading") return;
    setGraphs(null);
    setError("");
    listGraphs(status === "signed-in" ? workspace?.id : undefined)
      .then(setGraphs)
      .catch((reason) => {
        if (reason instanceof ApiError && reason.status === 401) { router.replace("/login?next=/build"); return; }
        setError(reason instanceof Error ? reason.message : "Could not load the workflows.");
        setGraphs([]);
      });
  }, [status, workspace?.id, router]);

  async function create() {
    setCreating(true);
    setError("");
    try {
      const created = await createGraph({
        name: "New workflow",
        description: "",
        definition: defaultGraphDefinition,
        workspace_id: status === "signed-in" ? workspace?.id ?? null : null,
      });
      router.push(`/editor/${created.id}`);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not create the workflow.");
      setCreating(false);
    }
  }

  return (
    <main className="container">
      <div className="page-head-row">
        <header className="page-title">
          <h1>Agents and workflows</h1>
          <p>Build on the canvas, test as a draft, then publish.</p>
        </header>
        {canEdit && (
          <button className="btn primary" onClick={() => void create()} disabled={creating || status === "loading"}>
            {creating ? "Creating…" : "New workflow"}
          </button>
        )}
      </div>
      {error && <p className="form-error" role="alert">{error}</p>}

      {graphs === null && <ListSkeleton />}
      {graphs?.length === 0 && !error && (
        <EmptyState icon={Workflow} title="No workflows yet"
          action={canEdit ? <button className="btn primary" onClick={() => void create()} disabled={creating}>New workflow</button> : undefined}>
          A workflow is a set of blocks joined together: where it starts, what the agents do, and what comes out.
        </EmptyState>
      )}
      {graphs && graphs.length > 0 && (
        <div className="rows">
          {graphs.map((g) => {
            const state = g.paused_at ? { tone: "warn" as const, label: "Paused" }
              : g.published_version ? { tone: "good" as const, label: `Live · v${g.published_version}` }
              : { tone: "neutral" as const, label: "Draft" };
            return (
              <div key={g.id} className="row">
                <span className="row-icon" aria-hidden="true"><Workflow size={20} /></span>
                <Link href={can("build.agents.edit") ? `/editor/${g.id}` : `/use/${g.id}`} className="row-main">
                  <strong>{g.name}</strong>
                  <span className="row-sub">
                    <StatusChip tone={state.tone}>{state.label}</StatusChip>
                    {g.visibility === "private" && <StatusChip tone="info"><Lock size={12} aria-hidden /> Private</StatusChip>}
                    {ownerName(g) && <>Owner: {ownerName(g)} · </>}Updated {timeAgo(g.updated_at)}
                  </span>
                </Link>
                <div className="row-actions">
                  <Link href={`/use/${g.id}`} className="btn" title="A simple page to fill in the inputs and see the result">Try</Link>
                  {can("build.agents.edit") && <Link href={`/editor/${g.id}`} className="btn primary">Open</Link>}
                </div>
              </div>
            );
          })}
        </div>
      )}
    </main>
  );
}
