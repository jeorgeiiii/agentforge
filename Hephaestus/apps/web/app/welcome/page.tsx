import Link from "next/link";
import BodyScroll from "./sections/body-scroll";
import HowItWorks from "./sections/how-it-works";
import Hero from "./sections/hero";
import Hosting from "./sections/hosting";
import Industries from "./sections/industries";
import IndustryStrip from "./sections/industry-strip";
import Nav from "./sections/nav";
import Products from "./sections/products";
import Trust from "./sections/trust";
import styles from "./welcome.module.css";

export const metadata = {
  title: "Hephaestus by Aavya: AI agents that do real work, with people in charge",
  description: "Build, test and run AI agents on your own data, in your own environment, with approvals and a full audit trail.",
};

export default function Welcome() {
  return (
    <div className={styles.page}>
      <BodyScroll />
      <Nav />
      <main>
        <Hero />
        <IndustryStrip />
        <Products />
        <HowItWorks />
        <Industries />
        <Trust />
        <Hosting />
        <section className={styles.closing}>
          <div className={styles.closingGlow} aria-hidden="true" />
          <h2>See Hephaestus on your own work</h2>
          <p>Bring one process your team repeats every day. We will build it with you as a draft and run it on test data.</p>
          <div className={styles.ctas}>
            <a href="https://aavya.com" className={`${styles.primary} md-interactive`}>Talk to Aavya</a>
            <Link href="/login" className={`${styles.secondary} md-interactive`}>Sign in</Link>
          </div>
        </section>
      </main>
      <footer className={styles.footer}>
        <span className={styles.footBrand}>
          <span className={styles.logo}><img src="/brand/aavya-logo-primary-light.svg" alt="Aavya" /></span>
          Hephaestus is a product of Aavya.
        </span>
        <span>&copy; 2026 Aavya</span>
      </footer>
    </div>
  );
}
