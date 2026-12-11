"use client";
/**
 * Sign-in page - /login
 *
 * Simple email + password sign in, and "Create an account" (name, email, password).
 * URL options: ?mode=signup opens "create account", ?email=… prefills, ?next=/path returns there after.
 *
 * Company login (SSO) is paused: its email-first form lives in ./sso-login-form.tsx and is shown
 * instead only when NEXT_PUBLIC_SSO_ENABLED=true (the API must also have SSO_ENABLED=true).
 */
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Eye, EyeOff } from "lucide-react";
import { AnimatePresence, motion, useReducedMotion } from "motion/react";
import { Suspense, useState } from "react";
import TextField from "@/components/text-field";
import AuthShell from "@/components/auth-shell";
import styles from "@/components/auth-shell.module.css";
import { login, loginMfa, signup } from "@/lib/api";
import { safeNext } from "@/lib/redirect";
import { useSession } from "@/lib/session";
import SsoLoginForm from "./sso-login-form";

/** Read at build time; "true" switches the page back to the company-login (SSO) flow. */
const SSO_ENABLED = process.env.NEXT_PUBLIC_SSO_ENABLED === "true";

function PasswordLoginForm() {
  const params = useSearchParams();
  const router = useRouter();
  const { refresh } = useSession();
  const [mode, setMode] = useState<"signin" | "signup">(params.get("mode") === "signup" ? "signup" : "signin");
  const [email, setEmail] = useState(params.get("email") ?? "");
  const [password, setPassword] = useState("");
  const [name, setName] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [mfaToken, setMfaToken] = useState<string | null>(null);   // password OK, waiting for the app code
  const [mfaCode, setMfaCode] = useState("");
  const signingUp = mode === "signup";

  /** Signs in (or creates the account), reloads the session, then goes to ?next= or home. */
  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      if (signingUp) {
        const created = await signup(email, password, name);
        if (!created.user) {  // email verification is on: the account works after the emailed link is opened
          setNotice(created.detail ?? "Check your email to finish creating your account.");
          setBusy(false);
          return;
        }
      } else if (mfaToken) {
        await loginMfa(mfaToken, mfaCode);
      } else {
        const first = await login(email, password);
        if (first.mfa_required && first.mfa_token) {   // two-step sign-in: ask for the authenticator code
          setMfaToken(first.mfa_token);
          setBusy(false);
          return;
        }
      }
      await refresh();
      router.replace(safeNext(params.get("next")));
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Something went wrong.");
      if (reason instanceof Error && /sign in again/i.test(reason.message)) { setMfaToken(null); setMfaCode(""); }
      setBusy(false);
    }
  }

  /** Flips between "Sign in" and "Create an account". */
  function switchMode() {
    setMode(signingUp ? "signin" : "signup");
    setError("");
    setNotice("");
  }

  const reduce = useReducedMotion();
  const swap = reduce
    ? { initial: { opacity: 0 }, animate: { opacity: 1 }, exit: { opacity: 0 } }
    : { initial: { opacity: 0, y: 6 }, animate: { opacity: 1, y: 0 }, exit: { opacity: 0, y: -6 } };
  const fold = reduce
    ? { initial: { opacity: 0 }, animate: { opacity: 1 }, exit: { opacity: 0 } }
    : { initial: { opacity: 0, height: 0 }, animate: { opacity: 1, height: "auto" }, exit: { opacity: 0, height: 0 } };
  const t = { duration: 0.28, ease: EASE };

  return (
    <AuthShell>
      <motion.form className={styles.card} onSubmit={submit} layout={!reduce} transition={t} aria-describedby="auth-help">
        <AnimatePresence mode="wait" initial={false}>
          <motion.div key={mode} {...swap} transition={t}>
            <h1 className={styles.title}>{signingUp ? "Create your account" : "Sign in to Hephaestus"}</h1>
            <p id="auth-help" className={styles.subtitle}>
              {signingUp ? "Use your work email address." : "Welcome back. Use your work email and password."}
            </p>
          </motion.div>
        </AnimatePresence>

        <AnimatePresence initial={false}>
          {signingUp && (
            <motion.div key="name" className={styles.fold} {...fold} transition={t}>
              <TextField id="name" label="Name" value={name} onChange={(e) => setName(e.target.value)}
                         autoComplete="name" maxLength={200} />
            </motion.div>
          )}
        </AnimatePresence>
        <TextField id="email" label="Work email" type="email" value={email} onChange={(e) => setEmail(e.target.value)}
                   autoComplete="email" required maxLength={320} autoFocus inputMode="email" />
        <TextField id="password" label="Password" type={showPassword ? "text" : "password"} value={password}
                   onChange={(e) => setPassword(e.target.value)} required maxLength={256}
                   autoComplete={signingUp ? "new-password" : "current-password"}
                   supporting={signingUp ? "Use a long passphrase: a few unrelated words with spaces work well." : undefined}
                   trailing={
                     <button type="button" className={`theme-toggle ${styles.reveal}`} onClick={() => setShowPassword((v) => !v)}
                             aria-label={showPassword ? "Hide password" : "Show password"} aria-pressed={showPassword}>
                       {showPassword ? <EyeOff size={20} aria-hidden /> : <Eye size={20} aria-hidden />}
                     </button>
                   } />
        {mfaToken && (
          <TextField id="mfa-code" label="Code from your authenticator app" value={mfaCode} autoFocus required
                     onChange={(e) => setMfaCode(e.target.value)} autoComplete="one-time-code" inputMode="numeric"
                     maxLength={20} supporting="Two-step sign-in is on. Lost your phone? Type one of your recovery codes." />
        )}
        {!signingUp && (
          <Link className={`${styles.forgot} md-interactive`}
                href={`/forgot-password${email ? `?email=${encodeURIComponent(email)}` : ""}`}>
            Forgot password?
          </Link>
        )}

        <AnimatePresence initial={false}>
          {error && (
            <motion.p key={error} className={`form-error ${styles.message}`} role="alert" {...fold} transition={t}>{error}</motion.p>
          )}
          {notice && (
            <motion.p key={notice} className={`muted ${styles.message}`} role="status" {...fold} transition={t}>{notice}</motion.p>
          )}
        </AnimatePresence>

        <motion.button className={`btn primary wide ${styles.submit}`} disabled={busy}
                       whileTap={reduce || busy ? undefined : { scale: 0.98 }}>
          {busy && <span className={styles.spinner} aria-hidden="true" />}
          {busy ? "Please wait" : signingUp ? "Create account" : "Sign in"}
        </motion.button>
        <p className={`muted ${styles.switch}`}>
          {signingUp ? "Already have an account?" : "New to Hephaestus?"}{" "}
          <button type="button" className={`btn text ${styles.switchBtn}`} onClick={switchMode}>
            {signingUp ? "Sign in" : "Create an account"}
          </button>
        </p>
      </motion.form>
    </AuthShell>
  );
}

const EASE = [0.22, 1, 0.36, 1] as const;


export default function LoginPage() {
  return (
    <Suspense fallback={<main className={styles.shell} />}>
      {SSO_ENABLED ? <AuthShell><SsoLoginForm /></AuthShell> : <PasswordLoginForm />}
    </Suspense>
  );
}
