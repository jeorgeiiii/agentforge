"use client";

import { useEffect } from "react";

/** The app keeps <body> fixed (the editor needs it). The landing page scrolls the whole window instead,
 *  so sticky sections and scroll-linked motion work. Restored when you leave the page. */
export default function BodyScroll() {
  useEffect(() => {
    const { style } = document.body;
    const root = document.documentElement.style;
    const before = { overflow: style.overflow, height: style.height, behavior: root.scrollBehavior };
    style.overflow = "auto";
    style.height = "auto";
    if (!window.matchMedia("(prefers-reduced-motion: reduce)").matches) root.scrollBehavior = "smooth";
    return () => { style.overflow = before.overflow; style.height = before.height; root.scrollBehavior = before.behavior; };
  }, []);
  return null;
}
