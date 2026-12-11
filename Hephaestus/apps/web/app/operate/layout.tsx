import SectionFrame from "@/components/section-frame";

/** Operate (Agentic OS): run and govern agents. */
const PAGES = {
  "/operate/fleet": { title: "Fleet", text: "Every agent in this workspace: status, recent runs, errors and cost. Pause one to stop it at once" },
  "/operate/registry": { title: "Agent registry", text: "What each agent is for, what it can do, and what data it touches" },
  "/operate/runs": { title: "Runs", text: "Every run across all agents, newest first" },
  "/operate/usage": { title: "Usage and cost", text: "Runs, AI calls and cost, and the limits that stop surprise bills" },
  "/operate/audit": { title: "Audit log", text: "Every sign-in, change, run and approval, kept tamper-evident" },
  "/operate/policies": { title: "Policies", text: "How long run data, memory and audit records are kept" },
};

export default function OperateLayout({ children }: { children: React.ReactNode }) {
  return <SectionFrame pages={PAGES}>{children}</SectionFrame>;
}
