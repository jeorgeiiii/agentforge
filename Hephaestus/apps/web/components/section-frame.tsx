"use client";
/**
 * Frame for pages that work on the workspace picked in the top bar (Operate, Admin, Account):
 * the page title and one line on what it is for, a sign-in redirect, and nothing rendered until the workspace is known.
 */
import { usePathname, useRouter } from "next/navigation";
import { useEffect } from "react";
import { useSession } from "@/lib/session";
import { ListSkeleton } from "./feedback";

export type PageInfo = { title: string; text: string; workspace?: boolean };

export default function SectionFrame({ pages, children }: { pages: Record<string, PageInfo>; children: React.ReactNode }) {
  const pathname = usePathname() || "";
  const router = useRouter();
  const { status, workspace } = useSession();
  const info = Object.entries(pages).find(([path]) => pathname === path || pathname.startsWith(`${path}/`))?.[1];

  useEffect(() => {
    if (status === "signed-out") router.replace(`/login?next=${encodeURIComponent(pathname)}`);
  }, [status, pathname, router]);

  const ready = status === "signed-in" && (info?.workspace === false || workspace);
  return (
    <main className="container">
      {info && (
        <header className="page-title">
          <h1>{info.title}</h1>
          <p>{info.text}{info.workspace !== false && workspace ? <> · <strong>{workspace.name}</strong></> : null}</p>
        </header>
      )}
      {ready ? children : <ListSkeleton />}
    </main>
  );
}
