"use client";
/**
 * The AI Agent block's Skills: choose the workspace's SKILL.md files this agent uses, each
 *   "Always follow" - the instructions are part of every run (a repetitive task, done the same way each time), or
 *   "When needed"   - the agent sees the name + when-to-use line and reads the instructions only when a task matches.
 * Saved in the block's settings as skills: [{id, mode}]; the run copies the text when it starts.
 */
import Link from "next/link";
import { useEffect, useState } from "react";

import { listSkills, type Skill, type SkillChoice } from "@/lib/api";

export default function SkillsPicker({ workspaceId, value, onChange, disabled }: {
  workspaceId: number | null;
  value: SkillChoice[];
  onChange: (next: SkillChoice[]) => void;
  disabled: boolean;
}) {
  const [skills, setSkills] = useState<Skill[] | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    if (workspaceId === null) return;
    listSkills(workspaceId).then(setSkills).catch((e) => { setError((e as Error).message); setSkills([]); });
  }, [workspaceId]);

  const byId = new Map((skills ?? []).map((s) => [s.id, s]));
  const unused = (skills ?? []).filter((s) => !value.some((c) => c.id === s.id));

  return (
    <div className="skills-picker">
      <div className="nf-label" style={{ textTransform: "none" }}>Skills (SKILL.md)</div>
      {error && <p className="form-error">{error}</p>}
      {value.length === 0 && <p className="ge-help">No skills yet. Add written instructions for a repetitive task.</p>}
      <ul className="skills-chosen">
        {value.map((choice) => {
          const skill = byId.get(choice.id);
          return (
            <li key={choice.id} className={skill ? "" : "missing"}>
              <span className="skills-name" title={skill?.description}>
                {skill ? skill.name : `Deleted skill #${choice.id} - remove it`}
              </span>
              <select className="nf-input" value={choice.mode ?? "when_needed"} disabled={disabled || !skill}
                      aria-label={`How the agent uses ${skill?.name ?? "this skill"}`}
                      onChange={(e) => onChange(value.map((c) => (c.id === choice.id
                        ? { ...c, mode: e.target.value as SkillChoice["mode"] } : c)))}>
                <option value="always">Always follow</option>
                <option value="when_needed">When needed</option>
              </select>
              <button type="button" className="btn small" disabled={disabled} aria-label="Remove skill"
                      onClick={() => onChange(value.filter((c) => c.id !== choice.id))}>×</button>
            </li>
          );
        })}
      </ul>
      {!disabled && unused.length > 0 && value.length < 20 && (
        <select className="nf-input" value="" aria-label="Add a skill"
                onChange={(e) => e.target.value && onChange([...value, { id: Number(e.target.value), mode: "always" }])}>
          <option value="">+ Add a skill…</option>
          {unused.map((s) => <option key={s.id} value={s.id}>{s.name} - {s.description.slice(0, 60)}</option>)}
        </select>
      )}
      <small className="ge-help">
        <strong>Always follow</strong>: in every run (repetitive tasks). <strong>When needed</strong>: the agent reads it
        when a task matches its “when to use” line. <Link href="/skills" target="_blank">Write or upload skills</Link>
      </small>
    </div>
  );
}
