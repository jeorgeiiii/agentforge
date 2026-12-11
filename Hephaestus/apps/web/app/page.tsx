"use client";
/**
 * Home - /
 * What needs the person now: runs waiting for an approval, failed runs, open tasks, and the agents they use most.
 * Signed-out visitors go to the landing page (or to Build in single-user mode, when sign-in is off).
 */
import { CircleAlert, CircleCheckBig, Hourglass, Inbox, Rocket, Workflow } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { EmptyState, ListSkeleton } from "@/components/feedback";
import StatusChip, { runTone } from "@/components/status-chip";
import { ApiError, getFleet, listGraphs, listTasks, listWorkspaceRuns, type Fleet, type Graph, type WorkspaceRun } from "@/lib/api";
import { RUN_STATUS, timeAgo } from "@/lib/format";
import { OS, RUNTIME, useModules } from "@/lib/modules";
import { useSession } from "@/lib/session";

type Data = { runs: WorkspaceRun[] | null; fleet: Fleet | null; tasks: number | null; graphs: Graph[] };

function greeting() {
  const h = new Date().getHours();
  return h < 12 ? "Good morning" : h < 17 ? "Good afternoon" : "Good evening";
}

export default function Home() {
  const router = useRouter();
  const { status, user, workspace } = useSession();
  const { has, status: modulesStatus } = useModules();
  const [data, setData] = useState<Data | null>(null);

  useEffect(() => {
    if (status === "signed-out") {
      // sign-in required -> landing page; sign-in off (single-user mode) -> the workflow list
      listGraphs().then(() => router.replace("/build"))
        .catch((r) => router.replace(r instanceof ApiError && r.status === 401 ? "/welcome" : "/build"));
      return;
    }
    if (status !== "signed-in" || !workspace || modulesStatus === "loading") return;
    const os = has(...OS), runtime = has(...RUNTIME);
    Promise.all([
      os ? listWorkspaceRuns(workspace.id, 200).catch(() => null) : Promise.resolve(null),
      os ? getFleet(workspace.id).catch(() => null) : Promise.resolve(null),
      runtime ? listTasks(workspace.id).then((t) => t.length).catch(() => null) : Promise.resolve(null),
      runtime ? listGraphs(workspace.id).catch(() => []) : Promise.resolve([]),
    ]).then(([runs, fleet, tasks, graphs]) => setData({ runs, fleet, tasks, graphs }));
  }, [status, workspace, has, modulesStatus, router]);

  if (status !== "signed-in") return <main className="container"><ListSkeleton /></main>;

  const day = Date.now() - 24 * 3600 * 1000;
  const waiting = data?.runs?.filter((r) => r.status === "paused") ?? [];
  const failed = data?.runs?.filter((r) => r.status === "failed" && new Date(r.created_at).getTime() > day) ?? [];
  const attention = [...waiting, ...failed].slice(0, 8);
  const live = data?.fleet?.agents.filter((a) => a.status === "live").length;
  const recent = [...(data?.graphs ?? [])].sort((a, b) => b.updated_at.localeCompare(a.updated_at)).slice(0, 5);
  const first = (user?.name || "").split(" ")[0];

  return (
    <main className="container">
      <header className="page-title">
        <h1>{greeting()}{first ? `, ${first}` : ""}</h1>
        <p>Here is what needs you in <strong>{workspace?.name}</strong>.</p>
      </header>

      {!data ? <ListSkeleton rows={2} /> : (
        <>
          {data.fleet?.workspace_paused && (
            <div className="banner warn" role="status">
              <CircleAlert size={18} aria-hidden /> All agents in this workspace are paused. <Link href="/operate/fleet">Open Fleet</Link>
            </div>
          )}
          <div className="tiles">
            {data.runs && <Tile href="/operate/runs" icon={Hourglass} label="Waiting for approval" value={waiting.length} tone={waiting.length ? "warn" : undefined} />}
            {data.tasks !== null && <Tile href="/tasks" icon={Inbox} label="Open tasks" value={data.tasks} />}
            {data.runs && <Tile href="/operate/runs" icon={CircleAlert} label="Failed in the last day" value={failed.length} tone={failed.length ? "bad" : undefined} />}
            {data.fleet && <Tile href="/operate/fleet" icon={Rocket} label="Live agents" value={live ?? 0} />}
          </div>

          {data.runs && (
            <section className="home-section">
              <h2>Needs you</h2>
              {attention.length === 0 ? (
                <EmptyState icon={CircleCheckBig} title="Nothing waiting">No approvals pending and no failed runs in the last day.</EmptyState>
              ) : (
                <div className="rows">
                  {attention.map((r) => (
                    <Link key={r.id} href={`/graphs/${r.graph_id}/runs/${r.id}`} className="row md-interactive">
                      <span className="row-main">
                        <strong>{r.graph_name}</strong>
                        <span className="row-sub">
                          <StatusChip tone={runTone(r.status)}>{RUN_STATUS[r.status] ?? r.status}</StatusChip>
                          Started {timeAgo(r.created_at)}{r.error ? ` · ${r.error.slice(0, 90)}` : ""}
                        </span>
                      </span>
                    </Link>
                  ))}
                </div>
              )}
            </section>
          )}

          {recent.length > 0 && (
            <section className="home-section">
              <div className="section-head"><h2>Recent agents</h2><Link href="/build">See all</Link></div>
              <div className="rows">
                {recent.map((g) => (
                  <Link key={g.id} href={`/editor/${g.id}`} className="row md-interactive">
                    <span className="row-icon" aria-hidden="true"><Workflow size={20} /></span>
                    <span className="row-main"><strong>{g.name}</strong><span className="row-sub">Updated {timeAgo(g.updated_at)}</span></span>
                  </Link>
                ))}
              </div>
            </section>
          )}
        </>
      )}
    </main>
  );
}

function Tile({ href, icon: Icon, label, value, tone }: {
  href: string; icon: typeof Inbox; label: string; value: number; tone?: "warn" | "bad";
}) {
  return (
    <Link href={href} className={`tile md-interactive${tone ? ` ${tone}` : ""}`}>
      <Icon size={20} aria-hidden />
      <strong>{value}</strong>
      <span>{label}</span>
    </Link>
  );
}
