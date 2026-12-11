import { HeartPulse, Landmark, RadioTower, Shield } from "lucide-react";
import { INDUSTRIES } from "../content";
import styles from "../welcome.module.css";

const ICONS = { healthcare: HeartPulse, defense: Shield, finance: Landmark, telecom: RadioTower } as const;

/** Under the hero: the industries, each a shortcut to its tab in the Industries section. */
export default function IndustryStrip() {
  return (
    <nav className={styles.strip} aria-label="Industries">
      {INDUSTRIES.map((ind) => {
        const Icon = ICONS[ind.id as keyof typeof ICONS];
        return (
          <a key={ind.id} href={`#industries-${ind.id}`} className={`${styles.stripItem} md-interactive`}>
            <Icon size={18} aria-hidden />
            {ind.name}
          </a>
        );
      })}
    </nav>
  );
}
