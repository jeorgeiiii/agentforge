"use client";

import { usePathname } from "next/navigation";
import { ModuleGate } from "@/lib/modules";

/** Wraps every page: pages of a module that is off render as "not found". */
export default function PageGate({ children }: { children: React.ReactNode }) {
  const pathname = usePathname() || "/";
  return <ModuleGate pathname={pathname}>{children}</ModuleGate>;
}
