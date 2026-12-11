"use client";

import { useEffect } from "react";

const TARGETS = ".btn, .ge-primary, .ge-secondary, .ge-danger, .cp-send, .cp-apply, .cp-chip, .ep-tab, .chip, .card, .nav-link, " +
  ".settings-tab, .ge-tabs button, .theme-toggle, .ge-palette-item, .md-interactive";

/** Material 3 ripple: one delegated listener for the whole app, so every button gets it without extra markup. */
export default function Ripple() {
  useEffect(() => {
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    function onDown(event: PointerEvent) {
      if (event.button !== 0) return;
      const host = (event.target as Element | null)?.closest?.(TARGETS) as HTMLElement | null;
      if (!host || (host as HTMLButtonElement).disabled) return;
      const box = host.getBoundingClientRect();
      const size = Math.max(box.width, box.height) * 2.2;
      const ripple = document.createElement("span");
      ripple.className = "md-ripple";
      ripple.style.width = ripple.style.height = `${size}px`;
      ripple.style.left = `${event.clientX - box.left - size / 2}px`;
      ripple.style.top = `${event.clientY - box.top - size / 2}px`;
      host.appendChild(ripple);
      ripple.addEventListener("animationend", () => ripple.remove(), { once: true });
    }
    document.addEventListener("pointerdown", onDown, { passive: true });
    return () => document.removeEventListener("pointerdown", onDown);
  }, []);
  return null;
}
