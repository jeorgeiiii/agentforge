"use client";
/**
 * Password and security - /account/security (PRD I-22)
 * Change your password. The current password is needed; every other device is signed out and an email confirms
 * the change. This device stays signed in.
 */
import { useState } from "react";
import { changePassword, mfaDisable, mfaEnable, mfaSetup } from "@/lib/api";
import { useSession } from "@/lib/session";

export default function SecurityPage() {
  const { user } = useSession();
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [again, setAgain] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setNotice("");
    if (next !== again) {
      setError("The two new passwords are not the same.");
      return;
    }
    setBusy(true);
    try {
      await changePassword(current, next);
      setCurrent("");
      setNext("");
      setAgain("");
      setNotice("Password changed. Other devices were signed out, and we emailed you a confirmation.");
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not change the password.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="panel-box stack">
      <h2>Change password</h2>
      <p className="muted">Signed in as {user?.email}.</p>
      <form className="stack" onSubmit={submit} style={{ maxWidth: 420 }}>
        <div className="field">
          <label htmlFor="current">Current password</label>
          <input id="current" className="input-field" type="password" value={current} required maxLength={256}
                 autoComplete="current-password" onChange={(e) => setCurrent(e.target.value)} />
        </div>
        <div className="field">
          <label htmlFor="next">New password</label>
          <input id="next" className="input-field" type="password" value={next} required maxLength={256}
                 autoComplete="new-password" onChange={(e) => setNext(e.target.value)} />
          <small className="muted">Use a long passphrase: a few unrelated words with spaces work well.</small>
        </div>
        <div className="field">
          <label htmlFor="again">Type the new password again</label>
          <input id="again" className="input-field" type="password" value={again} required maxLength={256}
                 autoComplete="new-password" onChange={(e) => setAgain(e.target.value)} />
        </div>
        {error && <p className="form-error" role="alert">{error}</p>}
        {notice && <p className="muted" role="status">{notice}</p>}
        <button className="btn primary" disabled={busy}>{busy ? "Saving…" : "Change password"}</button>
      </form>
      <TwoStep />
    </section>
  );
}

/** Two-step sign-in (platform gap 7): an authenticator app code after the password. */
function TwoStep() {
  const { user, refresh } = useSession();
  const on = Boolean(user?.mfa_enabled_at);
  const [setup, setSetup] = useState<{ secret: string; otpauth_uri: string } | null>(null);
  const [code, setCode] = useState("");
  const [password, setPassword] = useState("");
  const [codes, setCodes] = useState<string[] | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function act(fn: () => Promise<void>) {
    setBusy(true); setError("");
    try { await fn(); } catch (e) { setError(e instanceof Error ? e.message : "Something went wrong."); }
    finally { setBusy(false); }
  }

  return (
    <div className="panel-box stack">
      <h2>Two-step sign-in</h2>
      {codes ? (
        <>
          <p className="banner warn" role="status">Two-step sign-in is on. Save these recovery codes somewhere safe NOW -
            each works once if you lose your phone, and they are not shown again.</p>
          <pre className="rv-json">{codes.join(String.fromCharCode(10))}</pre>
          <button className="btn" type="button" onClick={() => { setCodes(null); void refresh(); }}>I saved them</button>
        </>
      ) : on ? (
        <>
          <p className="muted">On: signing in asks for a code from your authenticator app after the password.</p>
          <div className="field"><label htmlFor="mfa-off-password">Password</label>
            <input id="mfa-off-password" className="input-field" type="password" value={password} autoComplete="current-password"
                   onChange={(e) => setPassword(e.target.value)} /></div>
          <div className="field"><label htmlFor="mfa-off-code">Code from the app (or a recovery code)</label>
            <input id="mfa-off-code" className="input-field" value={code} autoComplete="one-time-code" onChange={(e) => setCode(e.target.value)} /></div>
          <button className="btn danger" type="button" disabled={busy || !password || !code}
                  onClick={() => void act(async () => { await mfaDisable(password, code); setPassword(""); setCode(""); await refresh(); })}>
            Turn off two-step sign-in</button>
        </>
      ) : setup ? (
        <>
          <p>1. In your authenticator app (Google Authenticator, Microsoft Authenticator, 1Password …) add an account
            with this key - or open the link on your phone:</p>
          <pre className="rv-json">{setup.secret}</pre>
          <p className="help-small"><a href={setup.otpauth_uri}>Open in authenticator app</a></p>
          <div className="field"><label htmlFor="mfa-on-code">2. Type the 6-digit code the app shows</label>
            <input id="mfa-on-code" className="input-field" value={code} inputMode="numeric" autoComplete="one-time-code"
                   onChange={(e) => setCode(e.target.value)} /></div>
          <button className="btn primary" type="button" disabled={busy || code.length < 6}
                  onClick={() => void act(async () => { const r = await mfaEnable(code); setCodes(r.recovery_codes); setSetup(null); setCode(""); })}>
            Turn on</button>
        </>
      ) : (
        <>
          <p className="muted">Off. Turn it on so a stolen password alone can&apos;t open your account.</p>
          <button className="btn primary" type="button" disabled={busy}
                  onClick={() => void act(async () => setSetup(await mfaSetup()))}>Set up two-step sign-in</button>
        </>
      )}
      {error && <p className="form-error" role="alert">{error}</p>}
    </div>
  );
}
