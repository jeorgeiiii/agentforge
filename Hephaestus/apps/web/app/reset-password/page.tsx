"use client";
/**
 * Choose a new password - /reset-password?token=… (PRD I-21)
 *
 * The token is read once and removed from the address bar. The new password is typed twice; the API checks the
 * password rules, ends every session, and the person then signs in again (no automatic login).
 */
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import { resetPassword } from "@/lib/api";
import AuthShell from "@/components/auth-shell";

function ResetPasswordForm() {
  const params = useSearchParams();
  const [token] = useState(params.get("token") ?? "");
  const [password, setPassword] = useState("");
  const [again, setAgain] = useState("");
  const [done, setDone] = useState(false);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (token) window.history.replaceState(null, "", "/reset-password");  // keep the token out of history
  }, [token]);

  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (password !== again) {
      setError("The two passwords are not the same.");
      return;
    }
    setBusy(true);
    setError("");
    try {
      await resetPassword(token, password);
      setDone(true);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Something went wrong. Please try again.");
    } finally {
      setBusy(false);
    }
  }

  if (!token) {
    return (
      <AuthShell><div className="auth-card">
        <h1>Link incomplete</h1>
        <p className="form-error">Open the link from the email again, or <Link href="/forgot-password">ask for a new one</Link>.</p>
      </div></AuthShell>
    );
  }

  return (
    <AuthShell>
      <form className="auth-card" onSubmit={submit}>
        <h1>Choose a new password</h1>
        {done ? (
          <>
            <p role="status">Your password was changed and every device was signed out.</p>
            <Link className="btn primary wide" href="/login">Sign in</Link>
          </>
        ) : (
          <>
            <div className="field">
              <label htmlFor="password">New password</label>
              <input id="password" className="input-field" type="password" value={password} required maxLength={256}
                     autoComplete="new-password" autoFocus onChange={(e) => setPassword(e.target.value)} />
              <small className="muted">Use a long passphrase: a few unrelated words with spaces work well.</small>
            </div>
            <div className="field">
              <label htmlFor="again">Type it again</label>
              <input id="again" className="input-field" type="password" value={again} required maxLength={256}
                     autoComplete="new-password" onChange={(e) => setAgain(e.target.value)} />
            </div>
            {error && <p className="form-error" role="alert">{error}</p>}
            <button className="btn primary wide" disabled={busy}>{busy ? "Please wait…" : "Save new password"}</button>
            <p className="muted switch-mode"><Link href="/forgot-password">Ask for a new link</Link></p>
          </>
        )}
      </form>
    </AuthShell>
  );
}

export default function ResetPasswordPage() {
  return (
    <Suspense fallback={<AuthShell><p className="muted">Loading…</p></AuthShell>}>
      <ResetPasswordForm />
    </Suspense>
  );
}
