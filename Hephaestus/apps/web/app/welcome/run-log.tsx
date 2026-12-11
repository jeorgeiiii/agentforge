"use client";

import { AnimatePresence, motion, useReducedMotion } from "motion/react";
import { useEffect, useState } from "react";
import styles from "./welcome.module.css";

// An illustrative run of a front-desk workflow. It shows what Hephaestus records for every run:
// each step, what it touched, and the step that waits for a person.
const STEPS = [
  { time: "09:14:02", actor: "Patient portal", text: "Message received: “Can I move my Thursday visit to next week?”" },
  { time: "09:14:03", actor: "Intake agent", text: "Understood: reschedule request, existing patient" },
  { time: "09:14:04", actor: "Scheduling agent", text: "Read schedule from eClinicalWorks (FHIR, read-only)" },
  { time: "09:14:05", actor: "Scheduling agent", text: "Found 3 open slots with the same provider" },
];
const EASE = [0.22, 1, 0.36, 1] as const;

export default function RunLog({ startDelay = 0 }: { startDelay?: number }) {
  const reduce = useReducedMotion();
  const [shown, setShown] = useState(0);
  const [approved, setApproved] = useState(false);
  const waiting = shown > STEPS.length && !approved;

  useEffect(() => {
    if (reduce) { setShown(STEPS.length + 1); return; }
    let timer: number | undefined;
    const start = window.setTimeout(() => {
      timer = window.setInterval(() => {
        setShown((n) => {
          if (n > STEPS.length) { window.clearInterval(timer); return n; }
          return n + 1;
        });
      }, 620);
    }, startDelay);
    return () => { window.clearTimeout(start); window.clearInterval(timer); };
  }, [reduce, startDelay]);

  const enter = reduce
    ? { initial: { opacity: 0 }, animate: { opacity: 1 } }
    : { initial: { opacity: 0, y: 8, filter: "blur(2px)" }, animate: { opacity: 1, y: 0, filter: "blur(0px)" } };

  return (
    <figure className={styles.run} aria-label="Example of a workflow run in Hephaestus">
      <figcaption className={styles.runHead}>
        <span className={styles.runTitle}>Reschedule a visit</span>
        <AnimatePresence mode="popLayout" initial={false}>
          <motion.span
            key={approved ? "done" : waiting ? "waiting" : "running"}
            className={styles.runState}
            data-state={approved ? "done" : waiting ? "waiting" : "running"}
            initial={{ opacity: 0, y: -6 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: 6 }}
            transition={{ duration: 0.25, ease: EASE }}
          >
            {!approved && !waiting && <span className={styles.pulse} aria-hidden="true" />}
            {approved ? "Completed" : waiting ? "Waiting for you" : "Running"}
          </motion.span>
        </AnimatePresence>
      </figcaption>
      <ol className={styles.runSteps} aria-live="polite">
        {STEPS.slice(0, shown).map((step) => (
          <motion.li key={step.time + step.text} className={styles.runStep} {...enter} transition={{ duration: 0.45, ease: EASE }}>
            <time>{step.time}</time>
            <span className={styles.actor}>{step.actor}</span>
            <span>{step.text}</span>
          </motion.li>
        ))}
        {shown > STEPS.length && (
          <motion.li layout className={styles.runStep} data-approval={approved ? "done" : "open"} {...enter}
                     transition={{ duration: 0.45, ease: EASE }}>
            <time>09:14:05</time>
            <span className={styles.actor}>Front desk lead</span>
            <AnimatePresence mode="wait" initial={false}>
              {approved ? (
                <motion.span key="done" className={styles.approvedLine}
                  initial={{ opacity: 0, x: -6 }} animate={{ opacity: 1, x: 0 }} transition={{ duration: 0.3, ease: EASE }}>
                  <svg viewBox="0 0 16 16" className={styles.check} aria-hidden="true">
                    <motion.path d="M3 8.5l3.2 3L13 4.5" fill="none" stroke="currentColor" strokeWidth="2"
                      strokeLinecap="round" strokeLinejoin="round"
                      initial={{ pathLength: reduce ? 1 : 0 }} animate={{ pathLength: 1 }} transition={{ duration: 0.35, delay: 0.05 }} />
                  </svg>
                  Approved: moved to Tue 10:30. Confirmation sent to the patient.
                </motion.span>
              ) : (
                <motion.span key="ask" className={styles.approval} exit={{ opacity: 0, x: 6 }} transition={{ duration: 0.2 }}>
                  Move the visit to Tue 10:30 and text the patient?
                  <motion.button type="button" className={`${styles.approveBtn} md-interactive`} onClick={() => setApproved(true)}
                    whileTap={reduce ? undefined : { scale: 0.95 }}>
                    Approve
                  </motion.button>
                </motion.span>
              )}
            </AnimatePresence>
          </motion.li>
        )}
      </ol>
      <p className={styles.runFoot}>Every step above is kept in the audit log. Nothing changes in the EHR until a person approves.</p>
    </figure>
  );
}
