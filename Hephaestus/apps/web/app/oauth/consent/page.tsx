"use client";
/**
 * OAuth consent (/oauth/consent?request=...): an MCP app (Claude Desktop, claude.ai, Claude Code ...) asks to use a
 * Hephaestus workspace. The person - signed in to Hephaestus - chooses the workspace and allows or denies; the browser
 * then goes back to the app (with a one-time code, or "access_denied"). The request comes from the API's
 * /oauth/authorize, which already checked the app and its return address. Own frame: no side menu.
 */
import { ShieldCheck } from "lucide-react";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { decideOAuthConsent, getOAuthConsent, type OAuthConsentInfo } from "@/lib/api";
import { useSession } from "@/lib/session";

const SCOPE_NAMES: Record<string, string> = { "mcp:run": "run workflows", "mcp:read": "read only" };

export default function ConsentPage() {
  const router = useRouter();
  const { status } = useSession();
  const [blob, setBlob] = useState<string | null>(null);
  const [info, setInfo] = useState<OAuthConsentInfo | null>(null);
  const [workspaceId, setWorkspaceId] = useState<number | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => { setBlob(new URLSearchParams(window.location.search).get("request")); }, []);

  useEffect(() => {
    if (blob === null || status === "loading") return;
    if (!blob) { setError("This page needs a sign-in request from an app. Start the connection again from the app."); return; }
    if (status === "signed-out") {
      router.replace(`/login?next=${encodeURIComponent(`/oauth/consent?request=${encodeURIComponent(blob)}`)}`);
      return;
    }
    getOAuthConsent(blob).then((data) => {
      setInfo(data);
      setWorkspaceId(data.fixed_workspace ?? data.workspaces[0]?.id ?? null);
    }).catch((e) => setError(e instanceof Error ? e.message : "This sign-in request is not valid."));
  }, [blob, status, router]);

  async function answer(approve: boolean) {
    if (!blob) return;
    setBusy(true);
    setError("");
    try {
      const { redirect_to } = await decideOAuthConsent(blob, workspaceId, approve);
      window.location.assign(redirect_to);   // back to the app
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not send your answer.");
      setBusy(false);
    }
  }

  return (
    <main className="consent-page">
      <section className="consent-card" aria-labelledby="consent-title">
        <span className="consent-icon" aria-hidden="true"><ShieldCheck size={28} /></span>
        {!info && !error && <p className="muted">Loading…</p>}
        {error && (
          <>
            <h1 id="consent-title">Can&apos;t connect this app</h1>
            <p className="form-error" role="alert">{error}</p>
          </>
        )}
        {info && (
          <>
            <h1 id="consent-title"><strong>{info.client_name}</strong> wants to use Hephaestus</h1>
            <p className="muted">It will act as you, with your role in the workspace you choose. After you answer, you
              go back to <strong>{info.redirect_host}</strong>.</p>
            {info.workspaces.length === 0 ? (
              <p className="form-error">You are not a member of the workspace this app asked for.</p>
            ) : (
              <div className="field">
                <label htmlFor="consent-ws">Workspace</label>
                <select id="consent-ws" className="input-field" value={workspaceId ?? ""} disabled={info.fixed_workspace !== null || busy}
                        onChange={(e) => setWorkspaceId(Number(e.target.value))}>
                  {info.workspaces.map((w) => <option key={w.id} value={w.id}>{w.name}</option>)}
                </select>
                {info.fixed_workspace !== null && <small className="muted">The app asked for this workspace.</small>}
              </div>
            )}
            <div className="consent-access">
              <strong>It will be able to:</strong>
              <ul>{info.access.map((a) => <li key={a}>{a}</li>)}</ul>
              {info.scope && (
                <p className="consent-scopes">Permissions asked for:{" "}
                  {info.scope.split(" ").filter(Boolean).map((s) => (
                    <span key={s} className="mcp-scope-tag">{SCOPE_NAMES[s] ?? s}</span>
                  ))}
                </p>
              )}
              {info.scope && !info.scope.split(" ").includes("mcp:run") && (
                <p className="muted">Read only: it cannot start any workflow.</p>
              )}
              <p className="muted">Runs keep every rule: approvals, limits and the audit log. You can disconnect it any
                time in a workflow&apos;s Actions › Use in Claude (MCP).</p>
            </div>
            <div className="row-actions consent-actions">
              <button type="button" className="btn" disabled={busy} onClick={() => void answer(false)}>Deny</button>
              <button type="button" className="btn primary" disabled={busy || workspaceId === null || info.workspaces.length === 0}
                      onClick={() => void answer(true)}>{busy ? "Connecting…" : "Allow"}</button>
            </div>
          </>
        )}
      </section>
    </main>
  );
}
