import { Cpu, KeyRound, Lock, Radar } from "lucide-react";
import styles from "../welcome.module.css";

const AUDIT = [
  "Front desk lead approved: move visit to Tue 10:30",
  "Scheduling agent read 14 slots (FHIR, read-only)",
  "Ops lead shared “Reschedule a visit” with Front desk (view)",
  "Draft test run passed, 5 of 5 steps",
  "Admin changed the model for Intake agent",
  "Intake agent sent a question to staff: unclear request",
];

/** Bento grid: two tiles with a small live element, four quiet ones. */
export default function Trust() {
  return (
    <section id="trust" className={styles.section}>
      <header className={styles.sectionHead}>
        <h2>Governed from the first draft</h2>
        <p>Agents act on real records, so control is part of the platform, not an add-on.</p>
      </header>
      <div className={styles.bento}>
        <article className={`${styles.tile} ${styles.tileWide}`}>
          <h3>A person approves what matters</h3>
          <p>You decide which actions need a human: sending a message, writing to a record, spending money.</p>
          <div className={styles.approvalCard} aria-hidden="true">
            <span className={styles.approvalDot} />
            <div><b>Approval needed</b><span>Send appointment confirmation to the patient</span></div>
            <span className={styles.approvalBtns}><i>Reject</i><i data-primary>Approve</i></span>
          </div>
        </article>
        <article className={`${styles.tile} ${styles.tileTall}`}>
          <h3>Every action is recorded</h3>
          <p>Runs, edits, sharing and approvals go to an audit log admins can search and export.</p>
          <div className={styles.ticker} aria-hidden="true">
            <ul>{[...AUDIT, ...AUDIT].map((a, i) => <li key={i}>{a}</li>)}</ul>
          </div>
        </article>
        <article className={styles.tile}>
          <Lock size={20} aria-hidden className={styles.tileIcon} />
          <h3>Each agent gets only what it needs</h3>
          <p>Tools and data are granted per agent and per workspace.</p>
        </article>
        <article className={styles.tile}>
          <Radar size={20} aria-hidden className={styles.tileIcon} />
          <h3>Your data stays where it is</h3>
          <p>APIs, a read-only data gateway, or a connector inside your network.</p>
        </article>
        <article className={styles.tile}>
          <Cpu size={20} aria-hidden className={styles.tileIcon} />
          <h3>Your choice of model</h3>
          <p>Use the provider your organisation approved, or one you host yourself.</p>
        </article>
        <article className={styles.tile}>
          <KeyRound size={20} aria-hidden className={styles.tileIcon} />
          <h3>Checked against current threats</h3>
          <p>Designed against the OWASP Top 10 for LLM and for agentic applications.</p>
        </article>
      </div>
    </section>
  );
}
