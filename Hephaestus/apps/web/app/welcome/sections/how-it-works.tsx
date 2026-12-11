"use client";

import { AnimatePresence, motion, useReducedMotion } from "motion/react";
import { useEffect, useState } from "react";
import { STEPS } from "../content";
import styles from "../welcome.module.css";

const EASE = [0.22, 1, 0.36, 1] as const;

/** Scroll story: the picture on the left stays put and changes as each step on the right comes into view. */
export default function HowItWorks() {
  const [active, setActive] = useState(0);
  const reduce = useReducedMotion();
  return (
    <section id="how" className={styles.section}>
      <header className={styles.sectionHead}>
        <h2>From idea to a workflow your team trusts</h2>
        <p>Every workflow goes through the same four stages, so nothing reaches real people or records untested.</p>
      </header>
      <div className={styles.story}>
        <div className={styles.storyStage}>
          <div className={styles.storyFrame}>
            <div className={styles.storyProgress} aria-hidden="true">
              {STEPS.map((s, i) => <span key={s.title} data-on={i <= active || undefined} />)}
            </div>
            <AnimatePresence mode="wait">
              <motion.div key={active} className={styles.storyVisual}
                initial={reduce ? { opacity: 0 } : { opacity: 0, y: 14, scale: 0.98 }}
                animate={{ opacity: 1, y: 0, scale: 1 }}
                exit={reduce ? { opacity: 0 } : { opacity: 0, y: -14, scale: 0.98 }}
                transition={{ duration: 0.35, ease: EASE }}>
                <StepVisual step={active} />
              </motion.div>
            </AnimatePresence>
          </div>
        </div>
        <ol className={styles.storySteps}>
          {STEPS.map((s, i) => (
            <motion.li key={s.title} data-active={i === active || undefined}
              onViewportEnter={() => setActive(i)} viewport={{ amount: 0.6, margin: "-15% 0px -15% 0px" }}>
              <span className={styles.storyNo}>{i + 1}</span>
              <h3>{s.title}</h3>
              <p>{s.text}</p>
              <div className={styles.storyInline}><StepVisual step={i} /></div>
            </motion.li>
          ))}
        </ol>
      </div>
    </section>
  );
}

/** Small illustrative screens, one per stage. Values are examples. */
function StepVisual({ step }: { step: number }) {
  if (step === 0) {
    return (
      <div className={styles.vBuild}>
        <div className={styles.vBubble}>Add a step that checks the patient&rsquo;s insurance before booking</div>
        <div className={styles.vNodes}>
          {["Patient message", "Intake agent", "Insurance check", "Scheduling agent"].map((n, i) => (
            <motion.span key={n} data-new={i === 2 || undefined}
              initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.1 + i * 0.12, duration: 0.4 }}>
              {n}
            </motion.span>
          ))}
        </div>
      </div>
    );
  }
  if (step === 1) {
    return (
      <div className={styles.vDraft}>
        <div className={styles.vRow}><strong>Reschedule a visit</strong><span className={styles.vBadge}>Draft, only you can see it</span></div>
        {["Intake agent understood the request", "Insurance check passed (test data)", "Scheduling agent found 3 slots"].map((t, i) => (
          <motion.div key={t} className={styles.vCheck} initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: 0.2 + i * 0.35 }}>
            <svg viewBox="0 0 16 16" aria-hidden="true"><motion.path d="M3 8.5l3.2 3L13 4.5" fill="none" stroke="currentColor"
              strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" initial={{ pathLength: 0 }} animate={{ pathLength: 1 }}
              transition={{ delay: 0.3 + i * 0.35, duration: 0.3 }} /></svg>
            {t}
          </motion.div>
        ))}
        <div className={styles.vBar}><motion.span initial={{ width: "0%" }} animate={{ width: "100%" }} transition={{ duration: 1.3, ease: EASE }} /></div>
      </div>
    );
  }
  if (step === 2) {
    return (
      <div className={styles.vShare}>
        <strong>Share &ldquo;Reschedule a visit&rdquo;</strong>
        <Segment />
        {[["Front desk team", "Can view"], ["Clinic operations lead", "Can edit"]].map(([who, can], i) => (
          <motion.div key={who} className={styles.vPerson} initial={{ opacity: 0, x: -8 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: 0.2 + i * 0.15 }}>
            <span className={styles.vAvatar}>{who[0]}</span>{who}<em>{can}</em>
          </motion.div>
        ))}
        <p className={styles.vNote}>Only the owner can delete it. Every change is in the audit log.</p>
      </div>
    );
  }
  return (
    <div className={styles.vReview}>
      <div className={styles.vStats}>
        {[["Runs today", "128"], ["Waiting for approval", "4"], ["Model cost this week", "$37"]].map(([k, v], i) => (
          <motion.div key={k} initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: i * 0.1 }}>
            <b>{v}</b><span>{k}</span>
          </motion.div>
        ))}
      </div>
      <ul className={styles.vAudit}>
        {[["09:14", "Front desk lead approved a reschedule"], ["09:02", "Clinic ops lead shared a workflow with the front desk team"], ["08:47", "Draft test run passed"]].map(([t, e]) => (
          <li key={t}><time>{t}</time>{e}</li>
        ))}
      </ul>
      <p className={styles.vNote}>Example figures.</p>
    </div>
  );
}

/** Visibility switch that slides from Private to Shared, as the owner would. */
function Segment() {
  const [on, setOn] = useState("Private");
  useEffect(() => { const t = window.setTimeout(() => setOn("Shared"), 450); return () => window.clearTimeout(t); }, []);
  return (
    <div className={styles.vSegment} role="presentation">
      {["Private", "Shared", "Public"].map((v) => (
        <span key={v} data-on={v === on || undefined}>
          {v === on && <motion.i layoutId="visibility-pill" className={styles.vSegPill} transition={{ duration: 0.4, ease: EASE }} />}
          <b>{v === on && <svg viewBox="0 0 16 16" className={styles.vSegCheck} aria-hidden="true"><path d="M3 8.5l3.2 3L13 4.5" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" /></svg>}{v}</b>
        </span>
      ))}
    </div>
  );
}
