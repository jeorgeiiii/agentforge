/** "3 minutes ago", "yesterday", "12 Nov" - short, readable times for lists. */
export function timeAgo(value: string | Date | null | undefined): string {
  if (!value) return "";
  const date = typeof value === "string" ? new Date(value) : value;
  const seconds = Math.round((Date.now() - date.getTime()) / 1000);
  if (seconds < 45) return "just now";
  const minutes = Math.round(seconds / 60);
  if (minutes < 60) return `${minutes} minute${minutes === 1 ? "" : "s"} ago`;
  const hours = Math.round(minutes / 60);
  if (hours < 24) return `${hours} hour${hours === 1 ? "" : "s"} ago`;
  const days = Math.round(hours / 24);
  if (days === 1) return "yesterday";
  if (days < 7) return `${days} days ago`;
  return date.toLocaleDateString(undefined, { day: "numeric", month: "short", year: date.getFullYear() === new Date().getFullYear() ? undefined : "numeric" });
}

export function money(usd: number): string {
  return usd === 0 ? "$0" : usd < 0.01 ? "< $0.01" : `$${usd.toFixed(2)}`;
}

/** Run status in plain words. */
export const RUN_STATUS: Record<string, string> = {
  queued: "Queued", running: "Running", paused: "Waiting for approval", waiting: "Waiting", success: "Done",
  failed: "Failed", cancelled: "Stopped", cancelling: "Stopping",
};

/** Status chip for an agent card: live with its version, paused, or a draft. */
export const cardStatus = (c: { status: string; version: number; published_version: number | null }) =>
  c.status === "live" ? { tone: "good" as const, label: `Live · v${c.published_version}` }
  : c.status === "paused" ? { tone: "warn" as const, label: "Paused" }
  : { tone: "neutral" as const, label: `Draft · v${c.version}` };
