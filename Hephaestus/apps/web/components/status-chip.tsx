/** A small Material 3 chip for a status. Tone picks the colour role. */
export type Tone = "neutral" | "good" | "bad" | "warn" | "info";

export default function StatusChip({ tone = "neutral", children }: { tone?: Tone; children: React.ReactNode }) {
  return <span className={`status-chip ${tone}`}>{children}</span>;
}

export function runTone(status: string): Tone {
  if (status === "success") return "good";
  if (status === "failed") return "bad";
  if (status === "paused" || status === "waiting") return "warn";
  if (status === "running" || status === "queued") return "info";
  return "neutral";
}
