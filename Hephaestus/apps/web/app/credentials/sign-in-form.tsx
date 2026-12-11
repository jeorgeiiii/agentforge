"use client";
/**
 * "Sign in to a service" (Saved keys page): connect an account with OAuth2 instead of pasting a key.
 *   Ready-made - YouTube, Microsoft, LinkedIn ... (provider + permissions fixed by the server; only services this
 *                server has app keys for can be clicked).
 *   Any service ("OAuth2 API") - the service's sign-in and token addresses (public https only), the app's client ID
 *                and secret, and the scopes. The server stores everything encrypted and refreshes the token itself.
 * The service's page opens in a popup; the popup tells this page when it is done (same flow as Connectors).
 */
import { Copy } from "lucide-react";
import { useEffect, useState } from "react";

import { getOAuthOptions, startOAuth, type CustomOAuth, type OAuthOptions } from "@/lib/api";

const EMPTY: CustomOAuth = { authorize_url: "", token_url: "", client_id: "", client_secret: "", scopes: "",
  pkce: true, client_auth: "body" };

export default function SignInForm({ workspaceId, onConnected, onError }: {
  workspaceId: number | null;
  onConnected: (name: string) => void;
  onError: (text: string) => void;
}) {
  const [options, setOptions] = useState<OAuthOptions | null>(null);
  const [tab, setTab] = useState<"preset" | "custom">("preset");
  const [name, setName] = useState("");
  const [custom, setCustom] = useState<CustomOAuth>(EMPTY);
  const [extra, setExtra] = useState("");
  const [busy, setBusy] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);

  useEffect(() => { getOAuthOptions().then(setOptions).catch(() => setOptions(null)); }, []);

  /** Opens the service's sign-in page in a popup; done when it reports back or is closed. */
  async function signIn(label: string, body: { preset?: string; custom?: CustomOAuth }) {
    onError("");
    const credentialName = name.trim() || label;
    setBusy(label);
    try {
      const { authorize_url } = await startOAuth({ credential_name: credentialName, workspace_id: workspaceId, ...body });
      const popup = window.open(authorize_url, "agentforge-signin", "width=520,height=680");
      if (!popup) { setBusy(null); return onError("Your browser blocked the sign-in window. Allow pop-ups for this site and try again."); }
      let succeeded = false;
      const finish = () => {
        setBusy(null);
        window.removeEventListener("message", onMessage);
        clearInterval(watch);
        if (succeeded) onConnected(credentialName); else onConnected("");
      };
      const onMessage = (event: MessageEvent) => {
        if (typeof event.data?.type === "string" && event.data.type.startsWith("agentforge-oauth-")) {
          succeeded = event.data.type === "agentforge-oauth-done";   // the popup page sends done / failed
          finish();
        }
      };
      window.addEventListener("message", onMessage);
      const watch = setInterval(() => { if (popup.closed) finish(); }, 800);
    } catch (e) {
      setBusy(null);
      onError(e instanceof Error ? e.message : "Could not start the sign-in.");
    }
  }

  function parseExtra(): Record<string, string> | undefined {
    const pairs = extra.split("\n").map((l) => l.trim()).filter(Boolean).map((l) => l.split("=", 2).map((p) => p.trim()));
    return pairs.length ? Object.fromEntries(pairs.filter((p) => p.length === 2 && p[0])) : undefined;
  }

  const set = (key: keyof CustomOAuth) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) =>
    setCustom({ ...custom, [key]: e.target.value });

  return (
    <section className="panel-box stack signin-box">
      <h2>Sign in to a service</h2>
      <p className="muted">Connect an account with “Sign in with …” (OAuth2) instead of pasting a key. Hephaestus keeps the
        tokens encrypted and renews them by itself.</p>
      <div className="signin-tabs" role="tablist">
        <button type="button" role="tab" aria-selected={tab === "preset"} className={`btn small${tab === "preset" ? " primary" : ""}`}
                onClick={() => setTab("preset")}>Ready-made</button>
        <button type="button" role="tab" aria-selected={tab === "custom"} className={`btn small${tab === "custom" ? " primary" : ""}`}
                onClick={() => setTab("custom")}>Any service (OAuth2 API)</button>
      </div>
      <div className="field">
        <label htmlFor="signin-name">Name (so you can recognise it)</label>
        <input id="signin-name" className="input-field" maxLength={200} value={name} placeholder="e.g. Marketing YouTube"
               onChange={(e) => setName(e.target.value)} />
      </div>

      {tab === "preset" && (
        <div className="signin-presets">
          {!options && <p className="muted">Loading…</p>}
          {options?.presets.map((p) => (
            <button key={p.id} type="button" className="btn" disabled={!p.available || busy !== null}
                    title={p.available ? `Permissions: ${p.scopes.join(", ")}`
                      : `Not set up on this server: add OAUTH_${p.provider.toUpperCase()}_CLIENT_ID and _SECRET to .env`}
                    onClick={() => void signIn(p.label, { preset: p.id })}>
              {busy === p.label ? "Waiting for the sign-in…" : p.label}
            </button>
          ))}
          {options && options.presets.every((p) => !p.available) && (
            <p className="muted">None is set up on this server yet: an admin adds the service&apos;s app keys to .env
              (see .env.example). Or use “Any service”, which needs no server setting.</p>
          )}
        </div>
      )}

      {tab === "custom" && (
        <form className="stack" autoComplete="off" onSubmit={(e) => {
          e.preventDefault();
          void signIn(name.trim() || "OAuth2 service", { custom: { ...custom, extra: parseExtra() } });
        }}>
          <p className="muted">Create an “app” in the service&apos;s developer settings and give it this redirect address:</p>
          <div className="mcp-copy">
            <code>{options?.redirect_uri ?? "…"}</code>
            {options && <button type="button" className="btn small" onClick={() => {
              void navigator.clipboard.writeText(options.redirect_uri).then(() => { setCopied(true); window.setTimeout(() => setCopied(false), 1500); });
            }}><Copy size={14} aria-hidden /> {copied ? "Copied" : "Copy"}</button>}
          </div>
          <div className="field"><label htmlFor="o-auth">Authorization URL</label>
            <input id="o-auth" className="input-field" required placeholder="https://service.com/oauth/authorize"
                   value={custom.authorize_url} onChange={set("authorize_url")} /></div>
          <div className="field"><label htmlFor="o-token">Token URL</label>
            <input id="o-token" className="input-field" required placeholder="https://service.com/oauth/token"
                   value={custom.token_url} onChange={set("token_url")} /></div>
          <div className="field"><label htmlFor="o-id">Client ID</label>
            <input id="o-id" className="input-field" required value={custom.client_id} onChange={set("client_id")} /></div>
          <div className="field"><label htmlFor="o-secret">Client secret</label>
            <input id="o-secret" className="input-field" type="password" value={custom.client_secret}
                   onChange={set("client_secret")} placeholder="Leave empty if the app has none (PKCE)" /></div>
          <div className="field"><label htmlFor="o-scopes">Scopes (permissions)</label>
            <input id="o-scopes" className="input-field" value={custom.scopes} onChange={set("scopes")}
                   placeholder="e.g. read_user offline_access" />
            <small className="muted">Space-separated, as the service&apos;s documentation lists them. Ask only for what the workflows need.</small></div>
          <details>
            <summary>Advanced</summary>
            <div className="field"><label htmlFor="o-auth-method">How the app keys are sent</label>
              <select id="o-auth-method" className="input-field" value={custom.client_auth} onChange={set("client_auth")}>
                <option value="body">In the request body (most services)</option>
                <option value="basic">HTTP Basic authentication</option>
              </select></div>
            <label className="ab-check"><input type="checkbox" checked={custom.pkce !== false}
                   onChange={(e) => setCustom({ ...custom, pkce: e.target.checked })} /> Use PKCE (recommended)</label>
            <div className="field"><label htmlFor="o-extra">Extra sign-in fields</label>
              <textarea id="o-extra" className="input-field" rows={2} value={extra} placeholder={"audience=api\nprompt=consent"}
                        onChange={(e) => setExtra(e.target.value)} />
              <small className="muted">One name=value per line, only if the service&apos;s documentation asks for them.</small></div>
          </details>
          <div className="row-actions">
            <button type="submit" className="btn primary" disabled={busy !== null}>
              {busy ? "Waiting for the sign-in…" : "Sign in"}</button>
          </div>
          <p className="muted">Only https:// addresses on the public internet are accepted.</p>
        </form>
      )}
    </section>
  );
}
