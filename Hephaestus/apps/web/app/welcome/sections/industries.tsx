"use client";

import { Check, Plug, ShieldCheck } from "lucide-react";
import { AnimatePresence, motion, useReducedMotion } from "motion/react";
import { useEffect, useRef, useState } from "react";
import { INDUSTRIES } from "../content";
import styles from "../welcome.module.css";

const EASE = [0.22, 1, 0.36, 1] as const;

/** Industries as tabs. The strip under the hero links to #industries-<id>, which opens that tab. */
export default function Industries() {
  const [active, setActive] = useState(INDUSTRIES[0].id);
  const reduce = useReducedMotion();
  const tabs = useRef<(HTMLButtonElement | null)[]>([]);

  useEffect(() => {
    function fromHash() {
      const id = window.location.hash.replace("#industries-", "");
      if (INDUSTRIES.some((i) => i.id === id)) {
        setActive(id);
        document.getElementById("industries")?.scrollIntoView({ behavior: reduce ? "auto" : "smooth" });
      }
    }
    fromHash();
    window.addEventListener("hashchange", fromHash);
    return () => window.removeEventListener("hashchange", fromHash);
  }, [reduce]);

  function onKey(event: React.KeyboardEvent, index: number) {
    const move = event.key === "ArrowRight" ? 1 : event.key === "ArrowLeft" ? -1 : 0;
    if (!move) return;
    const next = (index + move + INDUSTRIES.length) % INDUSTRIES.length;
    setActive(INDUSTRIES[next].id);
    tabs.current[next]?.focus();
  }

  const ind = INDUSTRIES.find((i) => i.id === active)!;
  return (
    <section id="industries" className={styles.section}>
      <header className={styles.sectionHead}>
        <h2>Built for work where mistakes are expensive</h2>
        <p>The platform is the same everywhere. What changes is the work agents take on and the rules they follow.</p>
      </header>
      <div className={styles.tabs} role="tablist" aria-label="Industries">
        {INDUSTRIES.map((i, n) => (
          <button key={i.id} ref={(el) => { tabs.current[n] = el; }} role="tab" id={`tab-${i.id}`}
            aria-selected={i.id === active} aria-controls="industry-panel" tabIndex={i.id === active ? 0 : -1}
            className={`${styles.tab} md-interactive`} onClick={() => setActive(i.id)} onKeyDown={(e) => onKey(e, n)}>
            {i.id === active && <motion.span layoutId="industry-pill" className={styles.tabPill}
              transition={{ duration: reduce ? 0 : 0.45, ease: EASE }} />}
            <span className={styles.tabLabel}>{i.name}</span>
          </button>
        ))}
      </div>
      <div id="industry-panel" role="tabpanel" aria-labelledby={`tab-${ind.id}`} className={styles.panelWrap}>
        <AnimatePresence mode="wait">
          <motion.div key={ind.id} className={styles.industry}
            initial={reduce ? { opacity: 0 } : { opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }}
            exit={reduce ? { opacity: 0 } : { opacity: 0, y: -8 }} transition={{ duration: 0.3, ease: EASE }}>
            <div>
              <h3>{ind.headline}</h3>
              <p className={styles.industryText}>{ind.text}</p>
              <h4>What agents do</h4>
              <ul className={styles.workList}>
                {ind.work.map((w) => <li key={w}><Check size={16} aria-hidden />{w}</li>)}
              </ul>
            </div>
            <aside className={styles.guard}>
              <h4><ShieldCheck size={18} aria-hidden /> The rules they follow</h4>
              <ul>{ind.guardrails.map((g) => <li key={g}>{g}</li>)}</ul>
              <p className={styles.connects}><Plug size={16} aria-hidden /><span>Connects to {ind.connects}</span></p>
            </aside>
          </motion.div>
        </AnimatePresence>
      </div>
    </section>
  );
}
