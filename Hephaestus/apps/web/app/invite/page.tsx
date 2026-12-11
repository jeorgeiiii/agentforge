"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import { acceptInvitation, acceptInvitationNewAccount, previewInvitation, type InvitePreview } from "@/lib/api";
import { useSession } from "@/lib/session";

function InviteView() {
  const token = useSearchParams().get("token") ?? "";
  const router = useRouter();
  const { status, user, refresh, selectWorkspace, logout } = useSession();
  const [invite, setInvite] = useState<InvitePreview | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [name, setName] = useState("");
  const [password, setPassword] = useState("");
  const [again, setAgain] = useState("");

  useEffect(() => {
    if (!token) {
      setError("This invitation link is incomplete.");
      return;
    }
    previewInvitation(token)
      .then(setInvite)
      .catch((reason) => setError(reason instanceof Error ? reason.message : "Invitation not found."));
  }, [token]);

  async function accept() {
    setBusy(true);
    setError("");
    try {
      const joined = await acceptInvitation(token);
      await refresh();
      selectWorkspace(joined.workspace_id);
      router.replace("/");
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not accept the invitation.");
      setBusy(false);
    }
  }

  /** No account yet: the invitation link proves the email, so the person only picks a name and a password. */
  async function createAndJoin(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (password !== again) {
      setError("The two passwords are not the same.");
      return;
    }
    setBusy(true);
    setError("");
    try {
      await acceptInvitationNewAccount(token, name, password);
      await refresh();
      router.replace("/");
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not create the account.");
      setBusy(false);
    }
  }

  const here = `/invite?token=${encodeURIComponent(token)}`;
  const emailMatches = !!(user && invite && user.email.toLowerCase() === invite.email.toLowerCase());
  return (
    <main className="auth-page">
      <div className="auth-card">
        <h1>Workspace invitation</h1>
        {!invite && !error && <p className="muted">Checking your invitation…</p>}
        {invite && (
          <p>
            {invite.invited_by ?? "Someone"} invited <strong>{invite.email}</strong> to join{" "}
            <strong>{invite.workspace ?? "a workspace"}</strong> as <strong>{invite.role}</strong>.
          </p>
        )}
        {error && <p className="form-error" role="alert">{error}</p>}

        {invite && invite.status !== "pending" && (
          <p className="form-error">This invitation is {invite.status}. Ask the workspace owner for a new one.</p>
        )}

        {invite?.status === "pending" && status === "signed-out" && (
          <div className="stack">
            <form className="stack" onSubmit={createAndJoin}>
              <p className="muted">New here? Choose your name and a password for <strong>{invite.email}</strong>.</p>
              <div className="field">
                <label htmlFor="name">Name</label>
                <input id="name" className="input-field" value={name} maxLength={200} autoComplete="name"
                       onChange={(e) => setName(e.target.value)} />
              </div>
              <div className="field">
                <label htmlFor="password">Password</label>
                <input id="password" className="input-field" type="password" value={password} required maxLength={256}
                       autoComplete="new-password" onChange={(e) => setPassword(e.target.value)} />
                <small className="muted">Use a long passphrase: a few unrelated words with spaces work well.</small>
              </div>
              <div className="field">
                <label htmlFor="again">Type it again</label>
                <input id="again" className="input-field" type="password" value={again} required maxLength={256}
                       autoComplete="new-password" onChange={(e) => setAgain(e.target.value)} />
              </div>
              <button className="btn primary wide" disabled={busy}>
                {busy ? "Please wait…" : `Create account and join ${invite.workspace ?? "workspace"}`}
              </button>
            </form>
            <p className="muted">
              Already have an account?{" "}
              <Link href={`/login?next=${encodeURIComponent(here)}&email=${encodeURIComponent(invite.email)}`}>Sign in</Link>
            </p>
          </div>
        )}

        {invite?.status === "pending" && status === "signed-in" && user && (
          emailMatches ? (
            <button className="btn primary wide" onClick={() => void accept()} disabled={busy}>
              {busy ? "Joining…" : `Join ${invite.workspace ?? "workspace"}`}
            </button>
          ) : (
            <div className="stack">
              <p className="form-error">
                You are signed in as {user.email}, but this invitation is for {invite.email}.
              </p>
              <button className="btn wide" onClick={() => void logout()}>Sign out and switch account</button>
            </div>
          )
        )}
      </div>
    </main>
  );
}

export default function InvitePage() {
  return (
    <Suspense fallback={<main className="auth-page"><p className="muted">Loading…</p></main>}>
      <InviteView />
    </Suspense>
  );
}
