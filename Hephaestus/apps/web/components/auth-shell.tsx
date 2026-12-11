"use client";

import { ScrollText, Server, ShieldCheck } from "lucide-react";
import { motion, useReducedMotion } from "motion/react";
import Link from "next/link";
import AuthArt from "./auth-art";
import ThemeToggle from "./theme-toggle";
import styles from "./auth-shell.module.css";

const EASE = [0.22, 1, 0.36, 1] as const;

const POINTS = [
  { icon: ShieldCheck, text: "A person approves what matters before anything changes" },
  { icon: ScrollText, text: "Every run, edit and approval is kept in the audit log" },
  { icon: Server, text: "Runs in your environment, on your own data" },
];

/** Two-column frame for the sign-in page: brand panel on the left, the form on the right. */
export default function AuthShell({ children }: { children: React.ReactNode }) {
  const reduce = useReducedMotion();
  return (
    <main className={styles.shell}>
      <motion.aside className={styles.panel}
        initial={reduce ? { opacity: 0 } : { opacity: 0, x: -16 }} animate={{ opacity: 1, x: 0 }}
        transition={{ duration: 0.7, ease: EASE }}>
        <Link href="/welcome" className={styles.brand} aria-label="About Hephaestus">
          <span className={styles.logo}><img src="/brand/aavya-logo-primary-light.svg" alt="Aavya" /></span>
          <span className={styles.wordmark}>Hephaestus</span>
        </Link>
        <div className={styles.panelBody}>
          <AuthArt />
          <h2 className={styles.panelTitle}>Build, test and run AI agents your team can trust.</h2>
          <ul className={styles.points}>
            {POINTS.map(({ icon: Icon, text }, i) => (
              <motion.li key={text}
                initial={reduce ? { opacity: 0 } : { opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.5, ease: EASE, delay: reduce ? 0 : 0.35 + i * 0.1 }}>
                <span className={styles.pointIcon}><Icon size={18} aria-hidden /></span>
                {text}
              </motion.li>
            ))}
          </ul>
        </div>
        <Link href="/welcome" className={`${styles.about} md-interactive`}>About Hephaestus</Link>
      </motion.aside>
      <section className={styles.formSide}>
        <div className={styles.topRight}><ThemeToggle /></div>
        <motion.div className={styles.formWrap}
          initial={reduce ? { opacity: 0 } : { opacity: 0, y: 14 }} animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.6, ease: EASE, delay: reduce ? 0 : 0.12 }}>
          {children}
        </motion.div>
      </section>
    </main>
  );
}
