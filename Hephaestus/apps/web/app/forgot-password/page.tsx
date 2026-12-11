"use client";
/**
 * Forgot password - /forgot-password (PRD I-21)
 *
 * Asks for an email and always shows the same message, whether or not an account exists, so the page cannot be
 * used to find out who has an account. The API sends the one-time link in the background.
 */
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import { forgotPassword } from "@/lib/api";
import AuthShell from "@/components/auth-shell";

function ForgotPasswordForm() {
  const params = useSearchParams();
  const [email, setEmail] = useState(params.get("email") ?? "");
  const [sent, setSent] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      setSent((await forgotPassword(email)).detail);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Something went wrong. Please try again.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <AuthShell>
      <form className="auth-card" onSubmit={submit}>
        <h1>Reset your password</h1>
        {sent ? (
          <>
            <p role="status">{sent}</p>
            <p className="muted">The link works once and for a short time. Check your spam folder if it does not arrive.</p>
          </>
        ) : (
          <>
            <p className="muted">Enter the email you sign in with. We will send you a link to choose a new password.</p>
            <div className="field">
              <label htmlFor="email">Email</label>
              <input id="email" className="input-field" type="email" value={email} required maxLength={320}
                     autoComplete="email" autoFocus onChange={(e) => setEmail(e.target.value)} />
            </div>
            {error && <p className="form-error" role="alert">{error}</p>}
            <button className="btn primary wide" disabled={busy}>{busy ? "Please wait…" : "Send reset link"}</button>
          </>
        )}
        <p className="muted switch-mode"><Link href="/login">Back to sign in</Link></p>
      </form>
    </AuthShell>
  );
}

export default function ForgotPasswordPage() {
  return (
    <Suspense fallback={<AuthShell><p className="muted">Loading…</p></AuthShell>}>
      <ForgotPasswordForm />
    </Suspense>
  );
}
