"use client";
/**
 * What the signed-in person may do in the current workspace (PRD I-01, I-02).
 * The API is the real check; this only hides buttons and menu items that would answer 403.
 * Until the answer arrives `can()` falls back to the workspace role, so nothing flickers away and back.
 */
import { useEffect, useSyncExternalStore } from "react";
import { getPermissions } from "./api";
import { useSession } from "./session";

const cache = new Map<number, string[]>();
const pending = new Set<number>();
const listeners = new Set<() => void>();
let version = 0;

function emit() { version += 1; listeners.forEach((l) => l()); }
function subscribe(l: () => void) { listeners.add(l); return () => { listeners.delete(l); }; }

function load(ws: number, force = false) {
  if (!force && (cache.has(ws) || pending.has(ws))) return;
  pending.add(ws);
  getPermissions(ws)
    .then((p) => { cache.set(ws, p.my_permissions); })
    .catch(() => { cache.set(ws, []); })
    .finally(() => { pending.delete(ws); emit(); });
}

/** Call after the matrix or someone's role changes. */
export function refreshPermissions(ws: number) { load(ws, true); }

const FALLBACK: Record<string, (key: string) => boolean> = {
  owner: () => true,
  editor: (k) => !k.startsWith("admin.") && !["operate.audit.view", "operate.fleet.pause", "operate.policies.manage", "build.data.manage"].includes(k),
  viewer: (k) => k.endsWith(".view") && !k.startsWith("admin.") && k !== "operate.audit.view",
  executive: (k) => k === "admin.dashboard.view",
};

export function usePermissions() {
  const { status, workspace } = useSession();
  useSyncExternalStore(subscribe, () => version, () => version);
  const ws = status === "signed-in" ? workspace?.id : undefined;
  useEffect(() => { if (ws) load(ws); }, [ws]);
  const keys = ws ? cache.get(ws) : undefined;
  return {
    ready: keys !== undefined,
    can: (key: string) => {
      if (!ws) return true; // single-user mode, or signed out: the page handles it
      if (keys) return keys.includes(key);
      return (FALLBACK[workspace?.role ?? "viewer"] ?? FALLBACK.viewer)(key);
    },
  };
}
