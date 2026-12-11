"use client";

import { Blocks, LayoutGrid, Workflow } from "lucide-react";
import { PRODUCTS } from "../content";
import styles from "../welcome.module.css";

const ICONS = [Workflow, Blocks, LayoutGrid];

/** Three products. A soft light follows the pointer across each card. */
export default function Products() {
  function track(event: React.PointerEvent<HTMLElement>) {
    const box = event.currentTarget.getBoundingClientRect();
    event.currentTarget.style.setProperty("--x", `${event.clientX - box.left}px`);
    event.currentTarget.style.setProperty("--y", `${event.clientY - box.top}px`);
  }
  return (
    <section id="products" className={styles.section}>
      <header className={styles.sectionHead}>
        <h2>One platform, three ways to use it</h2>
        <p>Take the whole platform or only the part you need. They share one set of users, permissions and audit log.</p>
      </header>
      <div className={styles.products}>
        {PRODUCTS.map((p, i) => {
          const Icon = ICONS[i];
          return (
            <article key={p.name} className={styles.product} onPointerMove={track}>
              <span className={styles.productIcon}><Icon size={20} aria-hidden /></span>
              <h3>{p.name}</h3>
              <p className={styles.productLine}>{p.line}</p>
              <p className={styles.productText}>{p.text}</p>
            </article>
          );
        })}
      </div>
    </section>
  );
}
