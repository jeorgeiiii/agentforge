import { Building2, Cloud, Network } from "lucide-react";
import { HOSTING } from "../content";
import styles from "../welcome.module.css";

const ICONS = [Building2, Cloud, Network];

export default function Hosting() {
  return (
    <section id="hosting" className={styles.section}>
      <header className={styles.sectionHead}>
        <h2>Runs where your data is allowed to be</h2>
        <p>Every customer gets their own Hephaestus. Nothing is shared with other organisations.</p>
      </header>
      <div className={styles.hosting}>
        {HOSTING.map((h, i) => {
          const Icon = ICONS[i];
          return (
            <article key={h.where} className={styles.host}>
              <Icon size={22} aria-hidden className={styles.tileIcon} />
              <h3>{h.where}</h3>
              <dl>
                <div><dt>Operated by</dt><dd>{h.who}</dd></div>
                <div><dt>Your data</dt><dd>{h.data}</dd></div>
              </dl>
            </article>
          );
        })}
      </div>
    </section>
  );
}
