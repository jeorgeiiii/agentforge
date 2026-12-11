"use client";
/**
 * Loading and empty states, shared by the list pages.
 * - ListSkeleton: placeholder cards in the shape of the content, instead of a bare "Loading…".
 * - EmptyState: an icon, a sentence on what goes here, and the next step.
 * - SignInPrompt: the empty state for pages that need an account.
 */
import { LogIn, type LucideIcon } from "lucide-react";
import { motion, useReducedMotion } from "motion/react";
import Link from "next/link";
import { usePathname } from "next/navigation";

export function ListSkeleton({ rows = 3, label = "Loading" }: { rows?: number; label?: string }) {
  return (
    <div className="md-skeleton-list" role="status" aria-live="polite" aria-busy="true">
      <span className="sr-only">{label}…</span>
      {Array.from({ length: rows }, (_, i) => (
        <div key={i} className="md-skeleton-card" aria-hidden="true" style={{ animationDelay: `${i * 120}ms` }}>
          <span className="md-skeleton-line w60" />
          <span className="md-skeleton-line w35" />
        </div>
      ))}
    </div>
  );
}

export function EmptyState({ icon: Icon, title, children, action }: {
  icon: LucideIcon; title: string; children?: React.ReactNode; action?: React.ReactNode;
}) {
  const reduce = useReducedMotion();
  return (
    <motion.div className="md-empty" initial={reduce ? false : { opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.4, ease: [0.05, 0.7, 0.1, 1] }}>
      <span className="md-empty-icon" aria-hidden="true">
        <span className="md-empty-ring" /><span className="md-empty-ring two" />
        <Icon size={26} />
      </span>
      <h3>{title}</h3>
      {children && <p>{children}</p>}
      {action}
    </motion.div>
  );
}

export function SignInPrompt({ what }: { what: string }) {
  const pathname = usePathname() || "/";
  return (
    <main className="container">
      <EmptyState icon={LogIn} title="Sign in to continue"
        action={<Link className="btn primary" href={`/login?next=${encodeURIComponent(pathname)}`}>Sign in</Link>}>
        {what}
      </EmptyState>
    </main>
  );
}
