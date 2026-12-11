"use client";
/**
 * "Use in Claude (MCP)": expose this workflow as a tool for Claude Desktop / Claude Code / any MCP client, and get
 * what the client needs to connect (the workspace's MCP address + a personal API key, shown once).
 * The switch is saved with the workflow and takes effect when a version is PUBLISHED (the server reads the published
 * version only). Styles: the share dialog's (.share-*) plus .mcp-* in app/material.css.
 */
import { Copy, KeyRound, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";

import { createApiKey, disconnectMcpApp, listApiKeys, listMcpConnections, revokeApiKey, type ApiKey, type ApiKeyScope,
  type McpConnection, type McpSettings } from "@/lib/api";

// least privilege first: a key for Claude only needs to run the exposed workflows
const KEY_SCOPES: { value: ApiKeyScope; label: string; help: string }[] = [
  { value: "run", label: "Run workflows", help: "Run the workflows exposed here and check those runs. MCP only." },
  { value: "read", label: "Read only", help: "Look up business objects (if your role allows it) and check runs. MCP only." },
  { value: "full", label: "Full access", help: "Everything you can do, on the MCP address and the whole Hephaestus API." },
];
const SCOPE_NAMES: Record<string, string> = { full: "full access", run: "run", read: "read only",
  "mcp:run": "run", "mcp:read": "read only" };
const scopeText = (scope?: string) => (scope ?? "").split(" ").filter(Boolean).map((s) => SCOPE_NAMES[s] ?? s).join(" + ");

export default function McpPanel({ settings, onChange, workspaceId, graphId, canEdit, published, onClose }: {
  settings: McpSettings | null;
  onChange: (next: McpSettings | null) => void;
  workspaceId: number | null;
  graphId: string;
  canEdit: boolean;
  published: boolean;                 // the saved switch matches the published version
  onClose: () => void;
}) {
  const [keys, setKeys] = useState<ApiKey[] | null>(null);
  const [newKey, setNewKey] = useState<string | null>(null);
  const [error, setError] = useState("");
  const [copied, setCopied] = useState("");
  const [keyScope, setKeyScope] = useState<ApiKeyScope>("run");
  const [keyThisWorkspace, setKeyThisWorkspace] = useState(true);
  const [mcpBase, setMcpBase] = useState<string | null>(null);
  const [apps, setApps] = useState<McpConnection[] | null>(null);
  const dialog = useRef<HTMLDivElement>(null);
  const enabled = settings?.enabled === true;
  // the API's own address: OAuth apps check that it matches the address Hephaestus's sign-in describes
  const url = workspaceId === null ? "" : mcpBase ? `${mcpBase}/${workspaceId}`
    : typeof window !== "undefined" ? `${window.location.origin}/api/mcp/${workspaceId}` : "";
  const loadApps = () => listMcpConnections().then((r) => { setMcpBase(r.mcp_base); setApps(r.connections); })
    .catch(() => setApps([]));

  useEffect(() => { dialog.current?.focus(); }, []);
  useEffect(() => {
    listApiKeys().then((k) => setKeys(k.filter((x) => !x.revoked_at))).catch(() => setKeys([]));
    void loadApps();
    const close = (e: KeyboardEvent) => { if (e.key === "Escape") onClose(); };
    window.addEventListener("keydown", close);
    return () => window.removeEventListener("keydown", close);
  }, [onClose]);

  function patch(change: McpSettings) {
    const next = { ...(settings ?? {}), ...change };
    const empty = !next.enabled && !next.tool_name && !next.description;
    onChange(empty ? null : next);
  }

  async function copy(text: string, what: string) {
    try {
      await navigator.clipboard.writeText(text);
      setCopied(what);
      window.setTimeout(() => setCopied(""), 1500);
    } catch { /* the text stays selectable */ }
  }

  async function makeKey() {
    setError("");
    try {
      const limitTo = keyThisWorkspace ? workspaceId : null;
      const created = await createApiKey(`Claude MCP (workflow #${graphId})`, keyScope, limitTo);
      setNewKey(created.key);
      setKeys((current) => [created, ...(current ?? [])]);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not create a key.");
    }
  }

  async function revoke(id: number) {
    setError("");
    try {
      await revokeApiKey(id);
      setKeys((current) => (current ?? []).filter((k) => k.id !== id));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not revoke the key.");
    }
  }

  /** Disconnect: ends the app's tokens for this workspace at once; it must ask again to reconnect. */
  async function disconnect(app: McpConnection) {
    setError("");
    try {
      await disconnectMcpApp(app.client_id, app.workspace_id);
      await loadApps();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not disconnect the app.");
    }
  }

  const key = newKey ?? "<your API key>";
  const desktop = JSON.stringify({ mcpServers: { hephaestus: { url, headers: { Authorization: `Bearer ${key}` } } } }, null, 2);
  const code = `claude mcp add --transport http hephaestus ${url} --header "Authorization: Bearer ${key}"`;

  return (
    <div className="share-scrim" onMouseDown={(e) => { if (e.target === e.currentTarget) onClose(); }}>
      <div className="share-dialog mcp-dialog" role="dialog" aria-modal="true" aria-labelledby="mcp-title" tabIndex={-1} ref={dialog}>
        <div className="page-head-row" style={{ margin: 0 }}>
          <h2 id="mcp-title">Use in Claude (MCP)</h2>
          <button type="button" className="btn small" onClick={onClose} aria-label="Close"><X size={16} aria-hidden /></button>
        </div>
        <p className="share-sub">Let Claude Desktop, claude.ai, Claude Code or any MCP app run this workflow as a tool. It runs like
          any other run: approvals, limits and the audit log apply, and it shows as “mcp” in run history.</p>
        {error && <p className="form-error" role="alert">{error}</p>}

        <label className="mcp-switch">
          <input type="checkbox" checked={enabled} disabled={!canEdit} onChange={(e) => patch({ enabled: e.target.checked })} />
          <span><strong>Expose as MCP tool</strong> · takes effect when you <strong>publish</strong> a version
            (Actions › Publish version){enabled && !published ? " - not published yet" : ""}</span>
        </label>
        {enabled && (
          <div className="mcp-fields">
            <label className="nf-label" htmlFor="mcp-tool">tool name (optional)</label>
            <input id="mcp-tool" className="nf-input" maxLength={56} disabled={!canEdit} placeholder="e.g. overdue_invoices"
                   value={settings?.tool_name ?? ""} onChange={(e) => patch({ tool_name: e.target.value })} />
            <label className="nf-label" htmlFor="mcp-about">what it does, for Claude (optional)</label>
            <textarea id="mcp-about" className="nf-input" rows={2} maxLength={500} disabled={!canEdit}
                      placeholder="e.g. Finds unpaid invoices older than N days and drafts reminders."
                      value={settings?.description ?? ""} onChange={(e) => patch({ description: e.target.value })} />
          </div>
        )}

        <h3 className="mcp-h">Connect Claude</h3>
        <p className="muted">One address per workspace: Claude sees every published workflow with the switch on, plus
          read-only business-object look-ups if your role allows them.</p>
        <div className="mcp-copy">
          <code>{url || "Save the workflow in a workspace first."}</code>
          {url && <button type="button" className="btn small" onClick={() => void copy(url, "url")}>
            <Copy size={14} aria-hidden /> {copied === "url" ? "Copied" : "Copy"}</button>}
        </div>

        <div className="mcp-keys">
          <strong><KeyRound size={14} aria-hidden /> API key</strong> - Claude signs in as you, with your role.
          {newKey ? (
            <div className="mcp-copy">
              <code>{newKey}</code>
              <button type="button" className="btn small" onClick={() => void copy(newKey, "key")}>
                <Copy size={14} aria-hidden /> {copied === "key" ? "Copied" : "Copy"}</button>
            </div>
          ) : (
            <div className="mcp-key-new">
              <fieldset className="mcp-scope">
                <legend>What the key may do</legend>
                {KEY_SCOPES.map((s) => (
                  <label key={s.value} className="mcp-scope-option">
                    <input type="radio" name="mcp-key-scope" value={s.value} checked={keyScope === s.value}
                           onChange={() => setKeyScope(s.value)} />
                    <span><strong>{s.label}</strong>{s.value === "run" ? " (recommended)" : ""}
                      <small className="muted"> - {s.help}</small></span>
                  </label>
                ))}
              </fieldset>
              <label className="mcp-scope-option">
                <input type="checkbox" checked={keyThisWorkspace && workspaceId !== null} disabled={workspaceId === null}
                       onChange={(e) => setKeyThisWorkspace(e.target.checked)} />
                <span>Only this workspace<small className="muted"> - the key is refused on any other workspace</small></span>
              </label>
              <div><button type="button" className="btn small" onClick={() => void makeKey()}>Create a key for Claude</button></div>
            </div>
          )}
          {newKey && <p className="form-error">Copy it now - it is shown only once.</p>}
          {keys && keys.length > 0 && (
            <ul className="mcp-key-list">
              {keys.map((k) => (
                <li key={k.id}>
                  <span>{k.label || "API key"} · <code>{k.prefix}…</code>
                    {" "}<span className={`mcp-scope-tag${(k.scope ?? "full") === "full" ? " wide" : ""}`}>{scopeText(k.scope ?? "full")}</span>
                    {k.workspace_id === null ? " · all workspaces" : k.workspace_id === workspaceId ? " · this workspace" : ` · workspace #${k.workspace_id}`}
                    {k.last_used_at ? ` · used ${new Date(k.last_used_at).toLocaleDateString()}` : " · never used"}</span>
                  <button type="button" className="btn small" onClick={() => void revoke(k.id)}>Revoke</button>
                </li>
              ))}
            </ul>
          )}
        </div>

        {url && (
          <details className="mcp-how" open>
            <summary>Claude Desktop and claude.ai (sign in - no key needed)</summary>
            <ol className="mcp-steps">
              <li>Settings › Connectors › <strong>Add custom connector</strong>.</li>
              <li>Paste the address above and connect.</li>
              <li>A Hephaestus page asks you to <strong>Allow</strong> it for this workspace.</li>
            </ol>
            <p className="muted">The address must be reachable by the app - for claude.ai that means a public https
              address, not localhost.</p>
          </details>
        )}

        <div className="mcp-keys">
          <strong>Connected apps</strong> - apps you allowed with “Sign in” for this workspace.
          {apps === null && <p className="muted">Loading…</p>}
          {apps !== null && apps.filter((a) => a.workspace_id === workspaceId).length === 0 && (
            <p className="muted">None yet.</p>
          )}
          {apps && apps.filter((a) => a.workspace_id === workspaceId).length > 0 && (
            <ul className="mcp-key-list">
              {apps.filter((a) => a.workspace_id === workspaceId).map((a) => (
                <li key={`${a.client_id}-${a.workspace_id}`}>
                  <span>{a.client_name}{a.scope ? <> · <span className="mcp-scope-tag">{scopeText(a.scope)}</span></> : null}
                    {" "}· connected {new Date(a.connected_at).toLocaleString()}</span>
                  <button type="button" className="btn small" onClick={() => void disconnect(a)}>Disconnect</button>
                </li>
              ))}
            </ul>
          )}
        </div>

        {url && (
          <details className="mcp-how">
            <summary>Claude Code (one command)</summary>
            <div className="mcp-copy"><code>{code}</code>
              <button type="button" className="btn small" onClick={() => void copy(code, "code")}>
                <Copy size={14} aria-hidden /> {copied === "code" ? "Copied" : "Copy"}</button></div>
          </details>
        )}
        {url && (
          <details className="mcp-how">
            <summary>Cursor and other MCP apps that take a URL + headers (settings JSON)</summary>
            <div className="mcp-copy"><pre>{desktop}</pre>
              <button type="button" className="btn small" onClick={() => void copy(desktop, "json")}>
                <Copy size={14} aria-hidden /> {copied === "json" ? "Copied" : "Copy"}</button></div>
          </details>
        )}
      </div>
    </div>
  );
}
