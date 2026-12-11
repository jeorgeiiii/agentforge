"use client";
/**
 * Tasks inbox - /tasks
 * Follow-ups created by workflows (the "Create task" block or an agent's tool) or added by hand.
 * Most urgent first, then earliest due. Editors can start, finish, reassign or cancel; viewers can look.
 */
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { createTask, listTasks, updateTask, type TaskPriority, type WorkTask } from "@/lib/api";
import { usePermissions } from "@/lib/permissions";
import { useSession } from "@/lib/session";
import { EmptyState, ListSkeleton, SignInPrompt } from "@/components/feedback";
import { CircleCheckBig } from "lucide-react";

const VIEWS: { id: string; label: string }[] = [
  { id: "active", label: "To do" }, { id: "done", label: "Done" }, { id: "cancelled", label: "Cancelled" },
];
const PRIORITY_COLORS: Record<TaskPriority, string> = { urgent: "#c62828", high: "#ef6c00", normal: "#546e7a", low: "#78909c" };

function dueText(due: string | null): { text: string; late: boolean } | null {
  if (!due) return null;
  const at = new Date(due);
  const days = Math.floor((at.getTime() - Date.now()) / 86_400_000);
  const text = at.toLocaleDateString(undefined, { day: "numeric", month: "short" });
  return { text: days < 0 ? `overdue (${text})` : days === 0 ? "due today" : `due ${text}`, late: days < 0 };
}

export default function TasksPage() {
  const { status, workspace } = useSession();
  const { can } = usePermissions();
  const ws = workspace?.id ?? null;
  const canEdit = can("operate.tasks.manage");
  const [view, setView] = useState("active");
  const [assignee, setAssignee] = useState("");
  const [tasks, setTasks] = useState<WorkTask[] | null>(null);
  const [open, setOpen] = useState<number | null>(null);
  const [editing, setEditing] = useState<{ id: number; kind: "done" | "assign"; value: string } | null>(null);
  const [error, setError] = useState("");
  const [newTitle, setNewTitle] = useState("");

  const load = useCallback(() => {
    if (ws === null) return;
    listTasks(ws, view, assignee.trim()).then(setTasks).catch((e) => setError(e instanceof Error ? e.message : "Could not load."));
  }, [ws, view, assignee]);
  useEffect(() => { if (status === "signed-in") load(); }, [status, load]);

  async function change(task: WorkTask, body: Parameters<typeof updateTask>[1]) {
    setError("");
    try { await updateTask(task.id, body); setEditing(null); load(); }
    catch (e) { setError(e instanceof Error ? e.message : "Could not save."); }
  }

  async function add(event: React.FormEvent) {
    event.preventDefault();
    if (ws === null || !newTitle.trim()) return;
    try { await createTask(ws, { title: newTitle.trim() }); setNewTitle(""); load(); }
    catch (e) { setError(e instanceof Error ? e.message : "Could not add."); }
  }

  if (status === "signed-out") return <SignInPrompt what="Tasks belong to a workspace, so sign in to see the ones waiting for you." />;
  const people = Array.from(new Set((tasks ?? []).map((t) => t.assignee).filter(Boolean))).sort();

  return (
    <main className="container">
      <h1>Tasks</h1>
      <div className="help-box">
        <p><strong>Follow-ups for your team.</strong> Workflows add them with the <strong>Create task</strong> block (or an
          agent&apos;s task tool) - e.g. one task per critical result nobody has reviewed. The same open problem is never
          added twice. Most urgent first.</p>
      </div>
      {error && <p className="form-error" role="alert">{error}</p>}

      <div className="row-actions" role="tablist" aria-label="Which tasks" style={{ flexWrap: "wrap" }}>
        {VIEWS.map((v) => (
          <button key={v.id} type="button" role="tab" aria-selected={view === v.id}
                  className={`btn${view === v.id ? " primary" : ""}`} onClick={() => setView(v.id)}>{v.label}</button>
        ))}
        <input className="input-field" list="task-people" value={assignee} placeholder="For whom (everyone)"
               aria-label="Show tasks for" onChange={(e) => setAssignee(e.target.value)} style={{ maxWidth: 220 }} />
        <datalist id="task-people">{people.map((p) => <option key={p} value={p} />)}</datalist>
      </div>

      {canEdit && view === "active" && (
        <form className="row-actions" onSubmit={add} style={{ marginTop: 8 }}>
          <input className="input-field" value={newTitle} onChange={(e) => setNewTitle(e.target.value)}
                 placeholder="Add a task by hand…" aria-label="New task" />
          <button className="btn" type="submit" disabled={!newTitle.trim()}>Add</button>
        </form>
      )}

      {tasks === null && <ListSkeleton />}
      {tasks?.length === 0 && (view === "active"
        ? <EmptyState icon={CircleCheckBig} title="Nothing to do">New tasks from people and workflows appear here.</EmptyState>
        : <p className="muted">No tasks here.</p>)}
      <ul style={{ listStyle: "none", padding: 0, marginTop: 12 }}>
        {tasks?.map((task) => {
          const due = dueText(task.due_at);
          const expanded = open === task.id;
          const active = task.status === "open" || task.status === "in_progress";
          return (
            <li key={task.id} className="card" style={{ borderLeft: `4px solid ${PRIORITY_COLORS[task.priority]}`, marginBottom: 8 }}>
              <div className="row-actions" style={{ justifyContent: "space-between", flexWrap: "wrap" }}>
                <button type="button" className="link-button" onClick={() => setOpen(expanded ? null : task.id)}
                        aria-expanded={expanded} style={{ textAlign: "left" }}>
                  <strong>{task.title}</strong>
                </button>
                <span className="row-actions">
                  <span className="badge" style={{ background: PRIORITY_COLORS[task.priority], color: "#fff" }}>{task.priority}</span>
                  {task.status === "in_progress" && <span className="badge">in progress</span>}
                </span>
              </div>
              <div className="muted help-small">
                {task.assignee || "unassigned"}
                {due && <> · <span style={due.late ? { color: "var(--danger)", fontWeight: 600 } : undefined}>{due.text}</span></>}
                {task.source && <> · from {task.graph_id ? <Link href={`/editor/${task.graph_id}`}>{task.source}</Link> : task.source}</>}
                {typeof task.data?.action_request_id === "number" && <> · <Link href={`/approvals/${task.data.action_request_id}`}>Review the change</Link></>}
              </div>
              {expanded && (
                <div style={{ marginTop: 8 }}>
                  {task.details && <p style={{ whiteSpace: "pre-wrap" }}>{task.details}</p>}
                  {Object.keys(task.data).length > 0 && (
                    <table className="cd-columns"><tbody>
                      {Object.entries(task.data).map(([k, v]) => <tr key={k}><th>{k}</th><td>{String(v ?? "")}</td></tr>)}
                    </tbody></table>
                  )}
                  {task.note && <p className="muted">Note: {task.note}</p>}
                </div>
              )}
              {canEdit && editing?.id === task.id ? (
                <form className="row-actions" style={{ marginTop: 6 }} onSubmit={(e) => {
                  e.preventDefault();
                  change(task, editing.kind === "done" ? { status: "done", note: editing.value } : { assignee: editing.value });
                }}>
                  <input className="input-field" autoFocus value={editing.value}
                         aria-label={editing.kind === "done" ? "What was done (optional)" : "Assign to"}
                         placeholder={editing.kind === "done" ? "What was done? (optional)" : "Person or role"}
                         onChange={(e) => setEditing({ ...editing, value: e.target.value })} />
                  <button className="btn primary" type="submit">{editing.kind === "done" ? "Mark done" : "Save"}</button>
                  <button className="link-button" type="button" onClick={() => setEditing(null)}>Back</button>
                </form>
              ) : canEdit && (
                <div className="row-actions" style={{ marginTop: 6, flexWrap: "wrap" }}>
                  {task.status === "open" && <button className="btn" onClick={() => change(task, { status: "in_progress" })}>Start</button>}
                  {active && (
                    <>
                      <button className="btn primary" onClick={() => setEditing({ id: task.id, kind: "done", value: "" })}>Done</button>
                      <button className="btn" onClick={() => setEditing({ id: task.id, kind: "assign", value: task.assignee })}>Reassign</button>
                      <button className="link-button" onClick={() => change(task, { status: "cancelled" })}>Cancel task</button>
                    </>
                  )}
                  {!active && <button className="btn" onClick={() => change(task, { status: "open" })}>Reopen</button>}
                </div>
              )}
            </li>
          );
        })}
      </ul>
    </main>
  );
}
