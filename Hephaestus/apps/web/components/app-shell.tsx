"use client";
/**
 * The app frame: a Material 3 navigation drawer grouped by product (PRD: Agentic AI platform = Build,
 * Agentic OS = Operate, App builder = Apps, plus Admin) and a one-row top app bar.
 * A product that this deployment does not include, or that the super admin switched off, disappears from the menu.
 * Pages with their own frame (landing, sign-in, password pages, the editor) render without it.
 */
import {
  AppWindow, BookOpenText, BookUser, Boxes, ChartColumn, Database, FileText, House, Inbox, KeyRound, LogOut, Menu, Network, PanelLeftClose,
  PanelLeftOpen, Plug, Play, ScrollText, ShieldCheck, SlidersHorizontal, Sparkles, ToggleRight, Users, Workflow,
  type LucideIcon,
} from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { createWorkspace, type ModuleKey } from "@/lib/api";
import { APPS, OS, RUNTIME, STUDIO, useModules } from "@/lib/modules";
import { usePermissions } from "@/lib/permissions";
import { useSession } from "@/lib/session";
import ThemeToggle from "./theme-toggle";

type Item = { href: string; label: string; icon: LucideIcon; modules?: ModuleKey[]; signedIn?: boolean; superadmin?: boolean;
              match?: RegExp; perm?: string };
type Section = { title?: string; items: Item[] };

const SECTIONS: Section[] = [
  { items: [{ href: "/", label: "Home", icon: House, match: /^\/$/ }] },
  { title: "Build", items: [
    { href: "/build", label: "Agents and workflows", icon: Workflow, modules: RUNTIME, perm: "build.agents.view", match: /^\/(build|graphs|use)(\/|$)/ },
    { href: "/data", label: "Company data", icon: Database, modules: STUDIO, signedIn: true, perm: "build.data.view" },
    { href: "/knowledge", label: "Knowledge", icon: BookOpenText, modules: STUDIO, signedIn: true, perm: "build.knowledge.view" },
    { href: "/skills", label: "Skills", icon: Sparkles, signedIn: true, perm: "build.agents.view" },
    { href: "/ontology", label: "Ontology", icon: Network, modules: STUDIO, signedIn: true, perm: "build.ontology.view" },
    { href: "/integrations", label: "Connectors", icon: Plug, modules: STUDIO, perm: "build.agents.edit" },
    { href: "/credentials", label: "Saved keys", icon: KeyRound, perm: "build.credentials.view" },
    { href: "/files", label: "Files", icon: FileText, perm: "build.files.view" },
  ] },
  { title: "Operate", items: [
    { href: "/tasks", label: "Inbox", icon: Inbox, modules: RUNTIME, signedIn: true, perm: "operate.tasks.view" },
    { href: "/operate/runs", label: "Runs", icon: Play, modules: OS, signedIn: true, perm: "operate.runs.view" },
    { href: "/operate/fleet", label: "Fleet", icon: Boxes, modules: OS, signedIn: true, perm: "operate.fleet.view" },
    { href: "/operate/registry", label: "Agent registry", icon: BookUser, modules: OS, signedIn: true, perm: "operate.registry.view" },
    { href: "/operate/usage", label: "Usage and cost", icon: ChartColumn, modules: OS, signedIn: true, perm: "operate.usage.view" },
    { href: "/operate/audit", label: "Audit log", icon: ScrollText, signedIn: true, perm: "operate.audit.view" },
    { href: "/operate/policies", label: "Policies", icon: SlidersHorizontal, modules: OS, signedIn: true, perm: "operate.policies.view" },
  ] },
  { title: "Apps", items: [{ href: "/apps", label: "Apps", icon: AppWindow, modules: APPS, signedIn: true, perm: "apps.apps.view" }] },
  { title: "Admin", items: [
    { href: "/admin/members", label: "Members", icon: Users, signedIn: true },
    { href: "/admin/roles", label: "Roles and permissions", icon: ShieldCheck, signedIn: true },
    { href: "/admin/products", label: "Products", icon: ToggleRight, signedIn: true, superadmin: true },
  ] },
];

const OWN_FRAME = /^\/(welcome|login|forgot-password|reset-password|verify-email|invite|a|oauth)(\/|$)|^\/editor\/|^\/apps\/[^/]+\/edit/;
const NEW_WORKSPACE = "__new__";
const RAIL_KEY = "hephaestus-rail";

export default function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname() || "/";
  if (OWN_FRAME.test(pathname)) return <>{children}</>;
  return <Frame pathname={pathname}>{children}</Frame>;
}

function Frame({ pathname, children }: { pathname: string; children: React.ReactNode }) {
  const { status, user, workspaces, workspace, selectWorkspace, refresh, logout } = useSession();
  const { has, isSuperadmin } = useModules();
  const { can } = usePermissions();
  const router = useRouter();
  const [collapsed, setCollapsed] = useState(false);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [menuOpen, setMenuOpen] = useState(false);
  const [error, setError] = useState("");
  const menuRef = useRef<HTMLDivElement>(null);

  useEffect(() => { try { setCollapsed(localStorage.getItem(RAIL_KEY) === "1"); } catch { /* ignore */ } }, []);
  useEffect(() => { setDrawerOpen(false); setMenuOpen(false); }, [pathname]);
  useEffect(() => {
    if (!menuOpen) return;
    const close = (e: MouseEvent | KeyboardEvent) => {
      if (e instanceof KeyboardEvent ? e.key === "Escape" : !menuRef.current?.contains(e.target as Node)) setMenuOpen(false);
    };
    document.addEventListener("mousedown", close);
    document.addEventListener("keydown", close);
    return () => { document.removeEventListener("mousedown", close); document.removeEventListener("keydown", close); };
  }, [menuOpen]);

  function toggleRail() {
    setCollapsed((v) => { try { localStorage.setItem(RAIL_KEY, v ? "0" : "1"); } catch { /* ignore */ } return !v; });
  }

  async function onWorkspaceChange(value: string) {
    setError("");
    if (value !== NEW_WORKSPACE) { selectWorkspace(Number(value)); return; }
    const name = window.prompt("Name of the new workspace");
    if (!name?.trim()) return;
    try {
      const created = await createWorkspace(name.trim());
      await refresh();
      selectWorkspace(created.id);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not create the workspace.");
    }
  }

  const signedIn = status === "signed-in";
  const visible = (i: Item) => (!i.modules || has(...i.modules)) && (!i.signedIn || signedIn) && (!i.superadmin || isSuperadmin)
    && (!i.perm || !signedIn || can(i.perm));
  const isActive = (i: Item) => (i.match ? i.match.test(pathname) : pathname === i.href || pathname.startsWith(`${i.href}/`));
  const initial = (user?.name || user?.email || "?").trim().charAt(0).toUpperCase();

  return (
    <div className={`app-shell${collapsed ? " rail" : ""}${drawerOpen ? " drawer-open" : ""}`}>
      <nav className="nav-drawer" aria-label="Main">
        <Link href="/" className="nav-brand" aria-label="Hephaestus home">
          <span className="nav-logo"><img src="/brand/aavya-logo-primary-light.svg" alt="Aavya" /></span>
          <span className="nav-brand-name">Hephaestus</span>
        </Link>
        <div className="nav-scroll">
          {SECTIONS.map((section, si) => {
            const items = section.items.filter(visible);
            if (!items.length) return null;
            return (
              <div key={si} className="nav-section">
                {section.title && <div className="nav-section-title">{section.title}</div>}
                {items.map((item) => {
                  const Icon = item.icon;
                  const active = isActive(item);
                  return (
                    <Link key={item.href} href={item.href} className={`nav-item md-interactive${active ? " active" : ""}`}
                          aria-current={active ? "page" : undefined} title={collapsed ? item.label : undefined}>
                      <Icon size={20} aria-hidden /><span>{item.label}</span>
                    </Link>
                  );
                })}
              </div>
            );
          })}
        </div>
        <button type="button" className="nav-collapse md-interactive" onClick={toggleRail}
                aria-label={collapsed ? "Expand the menu" : "Collapse the menu"}>
          {collapsed ? <PanelLeftOpen size={20} aria-hidden /> : <PanelLeftClose size={20} aria-hidden />}
          <span>Collapse</span>
        </button>
      </nav>
      {drawerOpen && <div className="nav-scrim" onClick={() => setDrawerOpen(false)} aria-hidden="true" />}

      <div className="app-body">
        <header className="top-bar">
          <button type="button" className="theme-toggle top-menu" onClick={() => setDrawerOpen(true)} aria-label="Open the menu">
            <Menu size={20} aria-hidden />
          </button>
          <div className="top-spacer" />
          {signedIn && workspaces.length > 0 && (
            <>
              <label className="sr-only" htmlFor="workspace-switcher">Workspace</label>
              <select id="workspace-switcher" className="workspace-switcher" value={workspace?.id ?? ""}
                      onChange={(e) => void onWorkspaceChange(e.target.value)} title="Workspace">
                {workspaces.map((w) => <option key={w.id} value={w.id}>{w.name}</option>)}
                <option value={NEW_WORKSPACE}>+ New workspace…</option>
              </select>
            </>
          )}
          <ThemeToggle />
          {signedIn && user ? (
            <div className="account" ref={menuRef}>
              <button type="button" className="avatar md-interactive" aria-haspopup="menu" aria-expanded={menuOpen}
                      onClick={() => setMenuOpen((v) => !v)} aria-label="Account menu">{initial}</button>
              {menuOpen && (
                <div className="account-menu" role="menu">
                  <div className="account-who">
                    <strong>{user.name || "Signed in"}</strong>
                    <span>{user.email}</span>
                    {workspace && <span>{workspace.role === "owner" ? "Owner" : workspace.role[0].toUpperCase() + workspace.role.slice(1)} of {workspace.name}</span>}
                  </div>
                  <Link role="menuitem" href="/account/security" className="account-item md-interactive">
                    <ShieldCheck size={18} aria-hidden /> Password and security
                  </Link>
                  <button role="menuitem" type="button" className="account-item md-interactive"
                          onClick={async () => { await logout(); router.push("/login"); }}>
                    <LogOut size={18} aria-hidden /> Sign out
                  </button>
                </div>
              )}
            </div>
          ) : status === "signed-out" ? (
            <Link className="btn primary small" href={`/login?next=${encodeURIComponent(pathname)}`}>Sign in</Link>
          ) : null}
          {error && <span className="form-error" role="alert">{error}</span>}
        </header>
        <div className="app-main">
          {workspace?.require_mfa && user && !user.mfa_enabled_at && !pathname.startsWith("/account") ? (
            <div className="banner warn" role="alert">
              <strong>{workspace.name}</strong> requires two-step sign-in. Turn it on in{" "}
              <a href="/account/security">Account &gt; Security</a> to use this workspace.
            </div>
          ) : children}
        </div>
      </div>
    </div>
  );
}
