"use client";
/** Confirm email - /verify-email?token=… (PRD I-18). Opening the emailed link finishes a self sign-up. */
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import { verifyEmail } from "@/lib/api";
import AuthShell from "@/components/auth-shell";

function VerifyEmailView() {
  const token = useSearchParams().get("token") ?? "";
  const [state, setState] = useState<"checking" | "done" | "failed">("checking");
  const [error, setError] = useState("");

  useEffect(() => {
    if (!token) {
      setState("failed");
      setError("This link is incomplete.");
      return;
    }
    verifyEmail(token)
      .then(() => setState("done"))
      .catch((reason) => {
        setState("failed");
        setError(reason instanceof Error ? reason.message : "This link is invalid or has expired.");
      });
  }, [token]);

  return (
    <AuthShell>
      <div className="auth-card">
        <h1>Confirm your email</h1>
        {state === "checking" && <p className="muted">Checking your link…</p>}
        {state === "done" && (
          <>
            <p role="status">Your email is confirmed. You can sign in now.</p>
            <Link className="btn primary wide" href="/login">Sign in</Link>
          </>
        )}
        {state === "failed" && <p className="form-error" role="alert">{error}</p>}
      </div>
    </AuthShell>
  );
}

export default function VerifyEmailPage() {
  return (
    <Suspense fallback={<AuthShell><p className="muted">Loading…</p></AuthShell>}>
      <VerifyEmailView />
    </Suspense>
  );
}
