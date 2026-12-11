"use client";
/**
 * A published app - /a/<app>/<page> (PRD A-01, A-07)
 * Signed-in people with access see the live version in its own frame: app name, page tabs, account.
 * Every block fetches its data as the person looking at it.
 */
import { AppWindow, LogOut } from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { use, useEffect, useState } from "react";
import BlockRenderer from "@/components/app-blocks/block-renderer";
import { EmptyState, ListSkeleton } from "@/components/feedback";
import ThemeToggle from "@/components/theme-toggle";
import { ApiError, appLogoUrl, getLiveApp, type LiveApp } from "@/lib/api";
import { ThemedRoot, forcesMode, type AppTheme } from "@/lib/app-theme";
import { useSession } from "@/lib/session";

export default function PublishedApp({ params }: { params: Promise<{ slug: string; page: string }> }) {
  const { slug, page: path } = use(params);
  const router = useRouter();
  const pathname = usePathname() || "";
  const { status, workspace, user, logout } = useSession();
  const [live, setLive] = useState<LiveApp | null>(null);
  const [error, setError] = useState<{ status: number; message: string } | null>(null);
  const [logoBroken, setLogoBroken] = useState(false);

  useEffect(() => {
    if (status === "signed-out") { router.replace(`/login?next=${encodeURIComponent(pathname)}`); return; }
    if (!workspace) return;
    setLive(null); setError(null);
    getLiveApp(workspace.id, slug).then(setLive).catch((e) =>
      setError({ status: e instanceof ApiError ? e.status : 0, message: e instanceof Error ? e.message : "Could not open the app." }));
  }, [status, workspace, slug, router, pathname]);

  const pages = live?.definition.pages ?? [];
  const current = pages.find((p) => p.path === path) ?? (path === "_" ? pages[0] : undefined);
  useEffect(() => {
    if (live && path === "_" && pages[0]) router.replace(`/a/${slug}/${pages[0].path}`);
  }, [live, path, pages, slug, router]);

  const theme = (live?.theme as AppTheme | null) ?? null;
  return (
    <ThemedRoot theme={theme} className="ar-root">
      <header className="ar-top">
        {theme?.logo_file_id && live && !logoBroken
          ? <span className="ar-name ar-logo"><img src={appLogoUrl(live.app.id, "live", `${live.version}`)} alt={live.app.name} onError={() => setLogoBroken(true)} /></span>
          : <span className="ar-name"><AppWindow size={20} aria-hidden /> {live?.app.name ?? "App"}</span>}
        {pages.length > 1 && (
          <nav className="ar-tabs" aria-label="Pages">
            {pages.map((p) => (
              <Link key={p.id} href={`/a/${slug}/${p.path}`} className={`ar-tab${p.id === current?.id ? " active" : ""}`}
                    aria-current={p.id === current?.id ? "page" : undefined}>{p.title}</Link>
            ))}
          </nav>
        )}
        <span className="ar-spacer" />
        {!forcesMode(theme) && <ThemeToggle />}
        {user && <span className="ar-user">{user.name || user.email}</span>}
        <button type="button" className="btn small" onClick={() => void logout()} aria-label="Sign out"><LogOut size={16} aria-hidden /></button>
      </header>
      <main className="ar-main">
        {error ? (
          <EmptyState icon={AppWindow} title={error.status === 404 ? error.message : "This app could not be opened"}
                      action={<Link className="btn" href="/apps">Go to Apps</Link>}>
            {error.status === 404 && error.message === "This app is not published yet."
              ? "Its builder has not published it. Ask them to publish, or open it from Apps if you build it."
              : error.status === 404 ? "It may have been removed, or it was not shared with you." : error.message}
          </EmptyState>
        ) : !live ? <ListSkeleton /> : !current ? (
          path === "_" ? <ListSkeleton /> :
          <EmptyState icon={AppWindow} title="That page is not in this app" action={<Link className="btn" href={`/a/${slug}`}>Open the first page</Link>}>
            The app may have changed since the link was made.</EmptyState>
        ) : (
          <>
            <h1 className="ar-title">{current.title}</h1>
            {current.rows.length === 0 && <p className="muted">This page has no blocks yet.</p>}
            {current.rows.map((row) => (
              <div key={row.id} className="ar-row">
                {row.blocks.map((b) => (
                  <div key={b.id} className="ar-cell" style={{ gridColumn: `span ${b.width}` }}>
                    <div className="ar-card"><BlockRenderer appId={live.app.id} block={b} version="live" /></div>
                  </div>
                ))}
              </div>
            ))}
          </>
        )}
      </main>
    </ThemedRoot>
  );
}
