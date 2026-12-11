"use client";

import Link from "next/link";
import { motion, useReducedMotion, useScroll, useTransform } from "motion/react";
import { useRef } from "react";
import RunLog from "../run-log";
import styles from "../welcome.module.css";

const EASE = [0.22, 1, 0.36, 1] as const;
const HEADLINE = ["AI agents that do real work,", "with your people in charge."];

/** Hero: one orchestrated entrance, then the product window tilts up into place as you scroll. */
export default function Hero() {
  const reduce = useReducedMotion();
  const windowRef = useRef<HTMLDivElement>(null);
  const { scrollYProgress } = useScroll({ target: windowRef, offset: ["start end", "start 0.25"] });
  const rotateX = useTransform(scrollYProgress, [0, 1], [reduce ? 0 : 18, 0]);
  const scale = useTransform(scrollYProgress, [0, 1], [reduce ? 1 : 0.9, 1]);
  const rise = (delay: number) => (reduce
    ? { initial: { opacity: 0 }, animate: { opacity: 1 }, transition: { duration: 0.2 } }
    : { initial: { opacity: 0, y: 16 }, animate: { opacity: 1, y: 0 }, transition: { duration: 0.7, ease: EASE, delay } });

  return (
    <section className={styles.hero}>
      <div className={styles.aurora} aria-hidden="true"><span /><span /><span /></div>
      <AgentNetwork />
      <div className={styles.heroInner}>
        <motion.a href="#industries" className={`${styles.announce} md-interactive`} {...rise(0)}>
          <span className={styles.announceTag}>New</span>
          Healthcare pack: an AI virtual medical office for clinics
        </motion.a>
        <h1 className={styles.heroTitle} aria-label={HEADLINE.join(" ")}>
          {HEADLINE.map((line, i) => (
            <span key={line} className={styles.lineMask} aria-hidden="true">
              <motion.span className={styles.line}
                initial={reduce ? { opacity: 0 } : { y: "110%" }} animate={reduce ? { opacity: 1 } : { y: "0%" }}
                transition={{ duration: reduce ? 0.2 : 0.9, ease: EASE, delay: 0.15 + i * 0.12 }}>
                {line}
              </motion.span>
            </span>
          ))}
        </h1>
        <motion.p className={styles.heroLede} {...rise(0.5)}>
          Hephaestus is Aavya&rsquo;s platform for building and running AI agents on your own systems and data.
          Agents handle the routine steps, a person approves the ones that matter, and every step is on record.
        </motion.p>
        <motion.div className={styles.ctas} {...rise(0.6)}>
          <Link href="/login" className={`${styles.primary} md-interactive`}>Sign in</Link>
          <a href="#how" className={`${styles.secondary} md-interactive`}>See how it works</a>
        </motion.div>
      </div>

      <div className={styles.windowStage} ref={windowRef}>
        <motion.div className={styles.window} style={{ rotateX, scale }}
          initial={reduce ? { opacity: 0 } : { opacity: 0, y: 60 }} animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 1, ease: EASE, delay: reduce ? 0 : 0.7 }}>
          <div className={styles.chrome} aria-hidden="true">
            <span /><span /><span />
            <span className={styles.address}>hephaestus.your-company.com/workflows/reschedule-a-visit</span>
          </div>
          <div className={styles.windowBody}>
            <MiniCanvas />
            <RunLog startDelay={reduce ? 0 : 1600} />
          </div>
        </motion.div>
      </div>
    </section>
  );
}

/** Faint network of agents behind the headline; small pulses travel along the links. */
function AgentNetwork() {
  const nodes = [[80, 120], [260, 60], [420, 170], [610, 80], [790, 150], [960, 70], [1120, 160], [170, 300], [520, 330], [870, 310], [1060, 300]];
  const links = [[0, 1], [1, 2], [2, 3], [3, 4], [4, 5], [5, 6], [0, 7], [2, 8], [4, 9], [6, 10], [7, 8], [8, 9], [9, 10]];
  return (
    <svg className={styles.network} viewBox="0 0 1200 400" preserveAspectRatio="xMidYMid slice" aria-hidden="true">
      {links.map(([a, b], i) => {
        const [x1, y1] = nodes[a]; const [x2, y2] = nodes[b];
        const d = `M${x1} ${y1} L${x2} ${y2}`;
        return (
          <g key={i}>
            <path d={d} className={styles.netLink} />
            <path d={d} className={styles.netPulse} style={{ animationDelay: `${(i * 0.7) % 5}s` }} pathLength={100} />
          </g>
        );
      })}
      {nodes.map(([x, y], i) => <circle key={i} cx={x} cy={y} r={i % 3 === 0 ? 4 : 3} className={styles.netNode} />)}
    </svg>
  );
}

/** A small, illustrative version of the workflow canvas. */
function MiniCanvas() {
  const steps = [
    { label: "Patient message", kind: "trigger" },
    { label: "Intake agent", kind: "agent" },
    { label: "Scheduling agent", kind: "agent" },
    { label: "Front desk approval", kind: "human" },
    { label: "Send confirmation", kind: "action" },
  ];
  return (
    <div className={styles.canvas} aria-hidden="true">
      <div className={styles.canvasHead}>Workflow</div>
      <ol className={styles.canvasNodes}>
        {steps.map((s, i) => (
          <motion.li key={s.label} data-kind={s.kind}
            initial={{ opacity: 0, x: -10 }} animate={{ opacity: 1, x: 0 }}
            transition={{ duration: 0.5, ease: EASE, delay: 1.1 + i * 0.1 }}>
            <span className={styles.nodeDot} />
            {s.label}
          </motion.li>
        ))}
      </ol>
    </div>
  );
}
