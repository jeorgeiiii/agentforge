"use client";

import { motion, useReducedMotion } from "motion/react";
import styles from "./auth-shell.module.css";

/*
 * The sign-in illustration: a tiny workflow that runs on a loop.
 * A message arrives, the AI agent works on it, a person approves, and the work is done.
 * The pulse travels along the lines; the approval waits (ring) and then gets its tick.
 */
const CYCLE = 7;   // seconds per loop
const N = {
  trigger: { x: 44, y: 150, label: "New message" },
  agent: { x: 176, y: 66, label: "AI agent" },
  person: { x: 308, y: 150, label: "You approve" },
  done: { x: 436, y: 66, label: "Done" },
};
// share of the loop (0..1) at which the pulse reaches each block
const T = { start: 0.04, agent: 0.18, leave: 0.26, person: 0.40, approved: 0.58, done: 0.72, end: 0.96 };

export default function AuthArt() {
  const reduce = useReducedMotion();
  const loop = { duration: CYCLE, repeat: Infinity, ease: "easeInOut" as const };
  const links = [[N.trigger, N.agent], [N.agent, N.person], [N.person, N.done]] as const;

  return (
    <svg className={styles.art} viewBox="0 0 480 210" role="img"
         aria-label="A workflow: a new message arrives, an AI agent works on it, a person approves, and the work is done.">
      <defs>
        <linearGradient id="aa-line" x1="0" x2="1">
          <stop offset="0" stopColor="#6366F1" /><stop offset="1" stopColor="#3AADDD" />
        </linearGradient>
        <filter id="aa-glow" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="4" /></filter>
      </defs>

      {links.map(([a, b], i) => (
        <g key={i}>
          <path d={`M${a.x} ${a.y} C ${(a.x + b.x) / 2} ${a.y}, ${(a.x + b.x) / 2} ${b.y}, ${b.x} ${b.y}`}
                fill="none" stroke="rgba(199,197,250,0.22)" strokeWidth="2" />
          <motion.path d={`M${a.x} ${a.y} C ${(a.x + b.x) / 2} ${a.y}, ${(a.x + b.x) / 2} ${b.y}, ${b.x} ${b.y}`}
                fill="none" stroke="url(#aa-line)" strokeWidth="2.5" strokeLinecap="round"
                initial={{ pathLength: reduce ? 1 : 0 }}
                animate={reduce ? undefined : { pathLength: [0, 0, 1, 1, 0] }}
                transition={reduce ? undefined : { ...loop, times: segmentTimes(i) }} />
        </g>
      ))}

      {/* the travelling pulse */}
      {!reduce && (
        <motion.circle r="6" fill="#3AADDD" filter="url(#aa-glow)" cx={N.trigger.x} cy={N.trigger.y}
          initial={{ cx: N.trigger.x, cy: N.trigger.y, opacity: 0 }}
          animate={{
            cx: [N.trigger.x, N.trigger.x, N.agent.x, N.agent.x, N.person.x, N.person.x, N.done.x, N.done.x],
            cy: [N.trigger.y, N.trigger.y, N.agent.y, N.agent.y, N.person.y, N.person.y, N.done.y, N.done.y],
            opacity: [0, 1, 1, 1, 1, 1, 1, 0],
          }}
          transition={{ ...loop, ease: "easeInOut", times: [0, T.start, T.agent, T.leave, T.person, T.approved, T.done, T.end] }} />
      )}

      <Block x={N.trigger.x} y={N.trigger.y} label={N.trigger.label} color="#3AADDD" reduce={!!reduce} at={T.start} loop={loop}>
        <path d="M-7 -4h14v9h-8l-4 3v-3h-2z" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinejoin="round" />
      </Block>
      <Block x={N.agent.x} y={N.agent.y} label={N.agent.label} color="#6366F1" reduce={!!reduce} at={T.agent} loop={loop}>
        <path d="M0 -8l2.2 5.8L8 0l-5.8 2.2L0 8l-2.2-5.8L-8 0l5.8-2.2z" fill="currentColor" />
      </Block>
      <Block x={N.person.x} y={N.person.y} label={N.person.label} color="#FBBF24" reduce={!!reduce} at={T.person} loop={loop}>
        <circle cx="0" cy="-3" r="3.2" fill="none" stroke="currentColor" strokeWidth="1.6" />
        <path d="M-6 7c1-4 3.5-5.5 6-5.5S5 3 6 7" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" />
      </Block>
      <Block x={N.done.x} y={N.done.y} label={N.done.label} color="#2CB67D" reduce={!!reduce} at={T.done} loop={loop}>
        <path d="M-6 0l4 4 8-8" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
      </Block>

      {/* the approval waits (ring), then shows its tick */}
      {!reduce && (
        <>
          <motion.circle cx={N.person.x} cy={N.person.y} r="26" fill="none" stroke="#FBBF24" strokeWidth="2"
            animate={{ opacity: [0, 0, 0.9, 0, 0.9, 0, 0], scale: [0.9, 0.9, 1.15, 1.25, 1.15, 1.3, 1.3] }}
            style={{ transformOrigin: `${N.person.x}px ${N.person.y}px`, transformBox: "view-box" }}
            transition={{ ...loop, times: [0, T.person, T.person + 0.05, T.person + 0.09, T.person + 0.13, T.approved - 0.01, 1] }} />
          <motion.g style={{ transformOrigin: `${N.person.x + 19}px ${N.person.y - 19}px`, transformBox: "view-box" }}
            animate={{ scale: [0, 0, 1, 1, 0], opacity: [0, 0, 1, 1, 0] }}
            transition={{ ...loop, times: [0, T.approved - 0.02, T.approved + 0.03, T.end - 0.04, T.end] }}>
            <circle cx={N.person.x + 19} cy={N.person.y - 19} r="9" fill="#2CB67D" />
            <path d={`M${N.person.x + 15} ${N.person.y - 19}l3 3 5-6`} fill="none" stroke="#fff" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
          </motion.g>
        </>
      )}
    </svg>
  );
}

function segmentTimes(i: number): number[] {
  const legs: [number, number][] = [[T.start, T.agent], [T.leave, T.person], [T.approved, T.done]];
  const [a, b] = legs[i];
  return [0, a, b, T.end - 0.02, T.end];
}

function Block({ x, y, label, color, reduce, at, loop, children }: {
  x: number; y: number; label: string; color: string; reduce: boolean; at: number;
  loop: { duration: number; repeat: number; ease: "easeInOut" }; children: React.ReactNode;
}) {
  return (
    <g>
      {!reduce && (
        <motion.circle cx={x} cy={y} r="22" fill={color} filter="url(#aa-glow)"
          animate={{ opacity: [0, 0, 0.55, 0.15, 0] }}
          transition={{ ...loop, times: [0, Math.max(at - 0.01, 0), at + 0.02, at + 0.12, Math.min(at + 0.2, 1)] }} />
      )}
      <rect x={x - 20} y={y - 20} width="40" height="40" rx="12" fill="#1E2338" stroke={color} strokeWidth="1.5" />
      <g transform={`translate(${x} ${y})`} style={{ color }}>{children}</g>
      <text x={x} y={y + 38} textAnchor="middle" className={styles.artLabel}>{label}</text>
    </g>
  );
}
