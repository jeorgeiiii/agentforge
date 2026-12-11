"use client";
/**
 * One action waiting for approval - /approvals/[id] (ontology slice 3b). Opened from its Inbox task.
 * Shows what will change (before -> after, masked as it is stored), then Approve or Reject.
 */
import { ArrowLeft, Check, X } from "lucide-react";
import Link from "next/link";
import { use, useEffect, useState } from "react";
import { ListSkeleton } from "@/components/feedback";
import StatusChip from "@/components/status-chip";
import { ApiError, approveActionRequest, getActionRequest, rejectActionRequest, type ActionRequest } from "@/lib/api";

const show = (v: unknown) => (v === null || v === undefined || v === "" ? "—" : String(v));
const TONE = { pending: "warn", applied: "good", rejected: "neutral", failed: "bad" } as const;

export default function ApprovalPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const [request, setRequest] = useState<ActionRequest | null>(null);
  const [error, setError] = useState("");
  const [denied, setDenied] = useState(false);
  const [busy, setBusy] = useState(false);
  const [reason, setReason] = useState("");
  useEffect(() => {
    getActionRequest(id).then(setRequest).catch((e) => {
      setDenied(e instanceof ApiError && (e.status === 403 || e.status === 404));
      setError(e instanceof Error ? e.message : "Could not load the request.");
    });
  }, [id]);
  async function decide(approve: boolean) {
    setBusy(true); setError("");
    try { setRequest(approve ? await approveActionRequest(id) : await rejectActionRequest(id, reason)); }
    catch (e) {
      setError(e instanceof Error ? e.message : "That didn't work.");
      getActionRequest(id).then(setRequest).catch(() => undefined);
    }
    finally { setBusy(false); }
  }
  if (!request) return <main className="container">{error ? <p className={denied ? "muted" : "form-error"} role="alert">
    {denied ? "Only approvers can see this request." : error}</p> : <ListSkeleton />}</main>;
  const changes = request.preview?.changes ?? [];
  return (
    <main className="container">
      <Link href="/tasks" className="reg-back"><ArrowLeft size={16} aria-hidden /> Inbox</Link>
      <header className="page-title">
        <h1>{request.label}</h1>
        <p>{request.object_type.replace(/_/g, " ")}{request.key ? ` ${request.key}` : ""} · asked {new Date(request.created_at).toLocaleString()}{" "}
          <StatusChip tone={TONE[request.status]}>{request.status}</StatusChip></p>
      </header>
      {error && <p className="form-error" role="alert">{error}</p>}
      {request.error && <p className="form-error">{request.error}</p>}
      {request.reason && <p className="muted">Reason: {request.reason}</p>}
      <h2 className="cd-h2">What will change</h2>
      <div className="table-card"><table className="data-table">
        <thead><tr><th scope="col">Record</th><th scope="col">Field</th><th scope="col">Now</th><th scope="col">After</th></tr></thead>
        <tbody>{changes.flatMap((c) => Object.keys(c.after).map((field) => (
          <tr key={`${c.record_key}-${field}`}><th scope="row">{c.record_key || "new"}</th><td><code>{field}</code></td>
            <td>{show(c.before?.[field])}</td><td><strong>{show(c.after[field])}</strong></td></tr>)))}</tbody>
      </table></div>
      {request.status === "pending" && (
        <div className="stack ap-decide">
          <p className="muted help-small">On approve, the record is checked again: if someone changed it since this request, nothing is written.</p>
          <div className="row-actions">
            <button type="button" className="btn primary" disabled={busy} onClick={() => void decide(true)}><Check size={16} aria-hidden /> Approve</button>
            <input className="input-field" value={reason} placeholder="Reason (optional)" aria-label="Reason for rejecting" onChange={(e) => setReason(e.target.value)} />
            <button type="button" className="btn" disabled={busy} onClick={() => void decide(false)}><X size={16} aria-hidden /> Reject</button>
          </div>
        </div>
      )}
    </main>
  );
}
