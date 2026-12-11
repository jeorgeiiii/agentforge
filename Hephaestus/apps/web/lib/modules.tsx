"use client";
/**
 * Product modules in the web app. The API is the source of truth (services/editions.py): a module that this
 * deployment does not include, or that the super admin switched off, is never listed by /platform/modules and its
 * API routes answer 404. This file only keeps the UI in step: menus, buttons and pages of such a module disappear.
 */
import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { getPlatformModules, type ModuleKey } from "./api";
import { useSession } from "./session";

type ModulesState = {
  status: "loading" | "ready" | "unreachable";
  enabled: ModuleKey[];
  isSuperadmin: boolean;
  /** true when at least one of the given modules is on (no modules given = shared, always true) */
  has: (...modules: ModuleKey[]) => boolean;
  refresh: () => Promise<void>;
};

const ModulesContext = createContext<ModulesState | null>(null);

export const STUDIO: ModuleKey[] = ["agent_studio"];
export const OS: ModuleKey[] = ["agentic_os"];
export const RUNTIME: ModuleKey[] = ["agent_studio", "agentic_os"];
export const APPS: ModuleKey[] = ["app_builder"];

/** Which modules a page belongs to (same split as the API's ROUTE_RULES). null = shared page. */
export function modulesForPath(pathname: string): ModuleKey[] | null {
  if (/^\/(apps|a)(\/|$)/.test(pathname)) return APPS;
  if (/^\/operate\/(fleet|registry|runs|usage|policies)(\/|$)/.test(pathname)) return OS;
  if (/^\/(editor|integrations|data|knowledge|ontology)(\/|$)/.test(pathname)) return STUDIO;
  if (/^\/graphs\/[^/]+\/triggers(\/|$)/.test(pathname)) return STUDIO;
  if (/^\/(build|use|tasks|graphs)(\/|$)/.test(pathname)) return RUNTIME;
  return null;   // Home, Admin, Account, audit, keys and files are shared
}

export function ModulesProvider({ children }: { children: React.ReactNode }) {
  const { status: sessionStatus, user } = useSession();
  const [status, setStatus] = useState<ModulesState["status"]>("loading");
  const [enabled, setEnabled] = useState<ModuleKey[]>([]);
  const [isSuperadmin, setIsSuperadmin] = useState(false);

  const refresh = useCallback(async () => {
    try {
      const data = await getPlatformModules();
      setEnabled(data.enabled);
      setIsSuperadmin(data.is_superadmin);
      setStatus("ready");
    } catch (reason) {
      setEnabled([]);  // fail closed: if we cannot ask, show only shared pages
      setIsSuperadmin(false);
      // 401/403 = the API answered (signed out); anything else = the API could not be reached
      const code = (reason as { status?: number })?.status;
      setStatus(code === 401 || code === 403 ? "ready" : "unreachable");
    }
  }, []);

  useEffect(() => {
    if (sessionStatus === "loading") return;
    void refresh();
  }, [sessionStatus, user?.id, refresh]);

  const value = useMemo<ModulesState>(() => ({
    status,
    enabled,
    isSuperadmin,
    has: (...modules) => modules.length === 0 || modules.some((m) => enabled.includes(m)),
    refresh,
  }), [status, enabled, isSuperadmin, refresh]);

  return <ModulesContext.Provider value={value}>{children}</ModulesContext.Provider>;
}

export function useModules(): ModulesState {
  const value = useContext(ModulesContext);
  if (!value) throw new Error("useModules must be used inside <ModulesProvider>.");
  return value;
}

/** Renders the page only when its module is on; otherwise a plain "not found", like a page that does not exist. */
export function ModuleGate({ pathname, children }: { pathname: string; children: React.ReactNode }) {
  const { status, has } = useModules();
  const { status: sessionStatus } = useSession();
  const needed = modulesForPath(pathname);
  if (!needed) return <>{children}</>;
  // Signed out: let the page send the person to the login page (the API still guards every module).
  if (sessionStatus === "signed-out") return <>{children}</>;
  if (status === "loading" || sessionStatus === "loading") return <main className="container"><p className="muted">Loading…</p></main>;
  if (status === "unreachable") {
    return (
      <main className="container">
        <h1>Cannot reach the server</h1>
        <p className="muted">The Hephaestus API is not answering. Check that it is running, then reload this page.</p>
      </main>
    );
  }
  if (!has(...needed)) {
    return (
      <main className="container">
        <h1>Page not found</h1>
        <p className="muted">This page does not exist.</p>
      </main>
    );
  }
  return <>{children}</>;
}
