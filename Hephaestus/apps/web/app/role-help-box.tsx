"use client";
/**
 * "About this page": a one-line, closed-by-default help panel. Opening it shows a plain explanation and one
 * example for the job the person picked (the choice is remembered). It replaces the always-open help box and
 * the role chips that used to sit at the top of every page.
 */
import { CircleHelp } from "lucide-react";
import type { PageHelp } from "@/lib/page-help";
import { ROLES, useRole } from "@/lib/roles";

export default function RoleHelpBox({ help, extra }: { help: PageHelp; extra?: React.ReactNode }) {
  const [role, setRole] = useRole();
  return (
    <details className="help-hint">
      <summary className="md-interactive"><CircleHelp size={18} aria-hidden /> About this page</summary>
      <div className="help-hint-body">
        <p>{help.what}</p>
        <p className="help-example">
          <label>
            <span>Example for </span>
            <select className="help-role" value={role} onChange={(e) => setRole(e.target.value as typeof role)} aria-label="Show an example for this job">
              {ROLES.map((r) => <option key={r.id} value={r.id}>{r.id === "general" ? "anyone" : r.label.toLowerCase()}</option>)}
            </select>
            <span>:</span>
          </label>{" "}
          {help.examples[role]}
        </p>
        {extra}
      </div>
    </details>
  );
}
