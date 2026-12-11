"use client";
/**
 * Light / dark theme. The choice is stored in localStorage; with no choice the system setting decides.
 * THEME_SCRIPT (lib/theme-script.ts) runs before the first paint (see app/layout.tsx), so the page never flashes the wrong theme.
 */
import { useSyncExternalStore } from "react";

export type Theme = "light" | "dark";
import { THEME_KEY as KEY } from "./theme-script";
const EVENT = "hephaestus-theme-change";


function read(): Theme {
  return document.documentElement.dataset.theme === "light" ? "light" : "dark";
}

function subscribe(onChange: () => void) {
  window.addEventListener(EVENT, onChange);
  return () => window.removeEventListener(EVENT, onChange);
}

export function setTheme(theme: Theme) {
  document.documentElement.dataset.theme = theme;
  try { localStorage.setItem(KEY, theme); } catch { /* private mode: the choice lasts for this page only */ }
  window.dispatchEvent(new Event(EVENT));
}

/** The current theme; components re-render when it changes. On the server it is "dark" (the default). */
export function useTheme(): Theme {
  return useSyncExternalStore(subscribe, read, () => "dark");
}
