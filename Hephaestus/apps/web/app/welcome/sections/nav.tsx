"use client";

import Link from "next/link";
import { motion, useMotionValueEvent, useScroll } from "motion/react";
import { useState } from "react";
import ThemeToggle from "@/components/theme-toggle";
import styles from "../welcome.module.css";

const LINKS = [
  { href: "#products", label: "Products" },
  { href: "#how", label: "How it works" },
  { href: "#industries", label: "Industries" },
  { href: "#trust", label: "Trust" },
  { href: "#hosting", label: "Where it runs" },
];

/** Floating glass bar. Transparent over the hero; gains a surface once you scroll. */
export default function Nav() {
  const { scrollY } = useScroll();
  const [raised, setRaised] = useState(false);
  useMotionValueEvent(scrollY, "change", (y) => setRaised(y > 24));

  return (
    <header className={styles.navWrap} data-raised={raised || undefined}>
      <motion.nav className={styles.nav} aria-label="Main"
        initial={{ y: -16, opacity: 0 }} animate={{ y: 0, opacity: 1 }} transition={{ duration: 0.6, ease: [0.22, 1, 0.36, 1] }}>
        <Link href="/welcome" className={styles.brand} aria-label="Hephaestus by Aavya, top of page">
          <span className={styles.logo}><img src="/brand/aavya-logo-primary-light.svg" alt="Aavya" /></span>
          <span className={styles.wordmark}>Hephaestus</span>
        </Link>
        <div className={styles.links}>
          {LINKS.map((l) => <a key={l.href} href={l.href} className="md-interactive">{l.label}</a>)}
        </div>
        <div className={styles.navRight}>
          <ThemeToggle />
          <Link href="/login" className={`${styles.signIn} md-interactive`}>Sign in</Link>
        </div>
      </motion.nav>
    </header>
  );
}
