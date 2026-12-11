// Copy for the landing page. Kept apart from layout so wording can change without touching components.

export const PRODUCTS = [
  { name: "Studio", line: "Build agents and workflows",
    text: "Draw the workflow on a canvas or describe it to the Hephaestus assistant. Connect your data, pick a model, and test every change as a private draft." },
  { name: "Agentic OS", line: "Run them as part of daily work",
    text: "Agents pick up tasks, hand off to each other, and ask a person when a decision is theirs to make. Your team works the queue; managers see what is happening." },
  { name: "App builder", line: "Give people a simple screen",
    text: "Turn a workflow into a small app your staff or customers can use, or place it inside a website or system you already have." },
];

export const STEPS = [
  { title: "Build", text: "Start from a template, draw on the canvas, or ask the Hephaestus assistant in plain language. Agents, tools and your data sources are blocks you connect." },
  { title: "Test as a draft", text: "Drafts are private. Run them on test data and inspect every step, input and output before anyone else sees them." },
  { title: "Share and publish", text: "Keep it private, share it with named people to view or edit, or publish it for everyone. Only the owner can delete it." },
  { title: "Run and review", text: "Approvals, the audit log and the executive dashboard show what ran, who decided, and what it cost." },
];

export type Industry = {
  id: string; name: string; headline: string; text: string;
  work: string[]; guardrails: string[]; connects: string;
};

export const INDUSTRIES: Industry[] = [
  {
    id: "healthcare", name: "Healthcare",
    headline: "An AI virtual medical office",
    text: "Agents take on front-office work for clinics so staff can spend their time with patients.",
    work: ["Answer and route patient messages", "Intake, scheduling and reminders", "Prepare insurance eligibility checks"],
    guardrails: ["Agents do not diagnose or prescribe", "Clinical or unclear requests go to staff", "Record changes wait for staff approval"],
    connects: "eClinicalWorks through its standard FHIR interface",
  },
  {
    id: "defense", name: "Defense and public sector",
    headline: "Agents that stay inside your network",
    text: "For teams whose data cannot leave the building, Hephaestus runs entirely in your own environment.",
    work: ["Search and summarise controlled documents", "Prepare maintenance and logistics requests", "Draft reports from structured records"],
    guardrails: ["Runs on your infrastructure with a model you host", "Access follows each person's role and workspace", "Every query and action is in the audit log"],
    connects: "your document stores, databases and internal APIs",
  },
  {
    id: "finance", name: "Financial services",
    headline: "Back-office work with a second pair of eyes",
    text: "Agents do the checking and the paperwork; a person signs off before anything is final.",
    work: ["Check onboarding documents for gaps", "Investigate reconciliation exceptions", "Answer policy questions with sources"],
    guardrails: ["Maker-checker approval on every decision", "Read-only access to core systems by default", "Full trail for audit and regulators"],
    connects: "core banking and CRM systems through APIs or a read-only gateway",
  },
  {
    id: "telecom", name: "Telecom and IT operations",
    headline: "Fewer tickets that bounce between teams",
    text: "Agents read incoming tickets and alerts, gather context, and prepare the next step for an engineer.",
    work: ["Triage and route incoming tickets", "Summarise incidents from logs and alerts", "Prepare change requests for review"],
    guardrails: ["No change runs without an approval", "Agents see only the systems you grant", "Every step is linked to the ticket"],
    connects: "ITSM, monitoring and inventory systems",
  },
];

export const HOSTING = [
  { where: "In your cloud or data centre", who: "Your IT team, with Aavya support", data: "Never leaves your environment" },
  { where: "Aavya-managed, dedicated to you", who: "Aavya", data: "Read only through the paths you approve" },
  { where: "Hybrid", who: "Aavya runs the platform; a connector runs on your side", data: "Stays behind your firewall; agents get answers, not copies" },
];
