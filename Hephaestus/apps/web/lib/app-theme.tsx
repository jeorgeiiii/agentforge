"use client";
/**
 * App themes (App builder slice 3, A-06). A theme is a few settings the API has validated; this turns them into
 * Material 3 colour variables for the app's own area only. Nothing is written into CSS as text: colours are set as
 * custom properties through React's style object, and only after the hex check below.
 */
import { useEffect, useState } from "react";

export type AppTheme = {
  primary?: string; mode?: "light" | "dark" | "system" | null; corners?: "sharp" | "default" | "round";
  density?: "comfortable" | "compact"; logo_file_id?: string | null;
};

export const AAVYA_PRIMARY = "#4F46E5";
export const PRESETS = ["#4F46E5", "#0F766E", "#1D4ED8", "#B91C1C", "#7C3AED", "#C2410C"];
const HEX = /^#[0-9a-f]{6}$/i;

type RGB = [number, number, number];
const toRgb = (hex: string): RGB => [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16)) as RGB;
const toHex = (rgb: RGB) => `#${rgb.map((c) => Math.round(Math.max(0, Math.min(255, c))).toString(16).padStart(2, "0")).join("")}`;
const mix = (a: RGB, b: RGB, amount: number): RGB => a.map((c, i) => c + (b[i] - c) * amount) as RGB;
const WHITE: RGB = [255, 255, 255], BLACK: RGB = [0, 0, 0];

function luminance(rgb: RGB): number {
  const [r, g, b] = rgb.map((c) => { const s = c / 255; return s <= 0.03928 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4; });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

/** WCAG contrast ratio of two hex colours (1 to 21). */
export function contrast(a: string, b: string): number {
  if (!HEX.test(a) || !HEX.test(b)) return 21;
  const [x, y] = [luminance(toRgb(a)), luminance(toRgb(b))];
  return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05);
}

const onColour = (hex: string) => (contrast(hex, "#FFFFFF") >= contrast(hex, "#000000") ? "#FFFFFF" : "#000000");

/** The colour variables for the app area, or {} for the Aavya defaults. */
export function themeVars(theme: AppTheme | null, dark: boolean): Record<string, string> {
  const base = theme?.primary;
  if (!base || !HEX.test(base) || base.toUpperCase() === AAVYA_PRIMARY) return {};
  const p = toRgb(base);
  const primary = dark ? toHex(mix(p, WHITE, 0.25)) : base;
  const container = toHex(dark ? mix(p, BLACK, 0.45) : mix(p, WHITE, 0.82));
  return {
    "--md-primary": primary,
    "--md-on-primary": onColour(primary),
    "--md-primary-container": container,
    "--md-on-primary-container": toHex(dark ? mix(p, WHITE, 0.85) : mix(p, BLACK, 0.55)),
    "--md-focus-ring": primary,
  };
}

/** The light/dark mode in effect for an app: forced by the theme, the device, or the Hephaestus toggle. */
function useDark(mode: AppTheme["mode"]): boolean {
  const read = () => {
    if (typeof window === "undefined") return true;
    if (mode === "light") return false;
    if (mode === "dark") return true;
    if (mode === "system") return !window.matchMedia("(prefers-color-scheme: light)").matches;
    return document.documentElement.dataset.theme !== "light";
  };
  const [dark, setDark] = useState(true);
  useEffect(() => {
    setDark(read());
    const query = window.matchMedia("(prefers-color-scheme: light)");
    const update = () => setDark(read());
    query.addEventListener("change", update);
    const observer = new MutationObserver(update);
    observer.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
    return () => { query.removeEventListener("change", update); observer.disconnect(); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [mode]);
  return dark;
}

/** Wraps an app's area (builder canvas, Compare columns, published app) in its theme. */
export function ThemedRoot({ theme, className, children }: { theme: AppTheme | null; className?: string; children: React.ReactNode }) {
  const dark = useDark(theme?.mode ?? null);
  const forced = theme?.mode === "light" || theme?.mode === "dark" || theme?.mode === "system";
  return (
    <div className={`app-theme corners-${theme?.corners ?? "default"} density-${theme?.density ?? "comfortable"}${className ? ` ${className}` : ""}`}
         data-theme={forced ? (dark ? "dark" : "light") : undefined}
         style={themeVars(theme, dark) as React.CSSProperties}>
      {children}
    </div>
  );
}

/** Whether the app forces its own light/dark mode (then the Hephaestus toggle is hidden in it). */
export const forcesMode = (theme: AppTheme | null) => theme?.mode === "light" || theme?.mode === "dark" || theme?.mode === "system";
