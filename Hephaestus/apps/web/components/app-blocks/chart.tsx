"use client";
/**
 * Chart block (App builder slice 3): bars or a line, one series, in the app's primary colour.
 * Values 1-4 arrive as "<5" (the server never sends them): they are drawn as a short hatched mark labelled "<5".
 * Thin marks, recessive grid, a hover/focus tooltip on every mark, and a table for screen readers.
 */
import { CircleAlert, Lock, RotateCw } from "lucide-react";
import { useCallback, useEffect, useId, useMemo, useRef, useState } from "react";
import { ApiError, getChartData, type AppBlock, type ChartData, type ChartPoint } from "@/lib/api";

const H = 240, PAD = { top: 12, right: 12, bottom: 36, left: 44 };

function niceMax(max: number): number {
  if (max <= 0) return 5;
  const step = 10 ** Math.floor(Math.log10(max));
  for (const m of [1, 2, 2.5, 5, 10]) if (m * step >= max) return m * step;
  return 10 * step;
}

const fmt = (n: number) => new Intl.NumberFormat(undefined, { maximumFractionDigits: 2 }).format(n);
function label(x: ChartPoint["x"], time: boolean): string {
  if (x === null || x === undefined || x === "") return "(blank)";
  if (time) {
    const d = new Date(String(x).length <= 10 ? `${x}T00:00:00Z` : String(x));
    if (!Number.isNaN(d.getTime())) return d.toLocaleDateString(undefined, { day: "numeric", month: "short", timeZone: "UTC" });
  }
  return String(x);
}

export default function ChartBlock({ appId, block, version, refreshKey = 0 }: {
  appId: number | string; block: AppBlock; version: "live" | "draft"; refreshKey?: number;
}) {
  const config = block.config as Record<string, unknown>;
  const ready = config.source === "objects" ? !!config.object_type && !!config.group_by : !!config.query_id && !!config.x && !!config.y;
  const [data, setData] = useState<ChartData | null>(null);
  const [error, setError] = useState<{ message: string; denied: boolean } | null>(null);
  const [hover, setHover] = useState<number | null>(null);
  const hatch = useId().replace(/:/g, "");
  // drawn at the real width, so text is never stretched
  const box = useRef<HTMLDivElement | null>(null);
  const [W, setW] = useState(640);
  useEffect(() => {
    const el = box.current;
    if (!el) return;
    const observer = new ResizeObserver(([entry]) => setW(Math.max(240, Math.round(entry.contentRect.width))));
    observer.observe(el);
    return () => observer.disconnect();
  }, [data]);

  const load = useCallback(() => {
    if (!ready) return;
    setData(null); setError(null);
    getChartData(appId, block.id, version).then(setData).catch((e) =>
      setError({ message: e instanceof Error ? e.message : "Could not load this chart.", denied: e instanceof ApiError && e.status === 403 }));
  }, [appId, block.id, version, ready]);
  useEffect(load, [load, refreshKey]);

  const title = typeof config.title === "string" && config.title ? config.title : null;
  const points = useMemo(() => data?.points ?? [], [data]);
  const time = data?.x_kind === "time";
  const top = niceMax(Math.max(0, ...points.map((p) => p.y ?? (p.small ? 4 : 0))));
  const ticks = [0, 0.25, 0.5, 0.75, 1].map((f) => f * top);
  const plotW = W - PAD.left - PAD.right, plotH = H - PAD.top - PAD.bottom;
  const band = points.length ? plotW / points.length : plotW;
  const yOf = (v: number) => PAD.top + plotH - (v / top) * plotH;
  const xOf = (i: number) => PAD.left + band * i + band / 2;
  const valueOf = (p: ChartPoint) => (p.small ? 2.5 : p.y ?? 0);
  const every = Math.max(1, Math.ceil(points.length / Math.max(2, Math.floor(W / 80))));  // labels ~80px apart

  if (!ready) return <div className="ab-state"><span>Choose the data for this chart in its settings.</span></div>;
  return (
    <section className="ab-block-body ab-chart" aria-label={title ?? "Chart"}>
      {title && <h3 className="ab-block-title">{title}</h3>}
      {error ? (
        <div className="ab-state" role="alert">{error.denied ? <Lock size={18} aria-hidden /> : <CircleAlert size={18} aria-hidden />}
          <span>{error.denied ? "You don't have access to this chart's data." : error.message}</span>
          {!error.denied && <button type="button" className="btn small" onClick={load}><RotateCw size={14} aria-hidden /> Try again</button>}</div>
      ) : !data ? (
        <div className="ab-chart-skeleton" aria-busy="true" />
      ) : points.length === 0 ? (
        <div className="ab-state"><span>No data yet.</span></div>
      ) : (
        <>
          <div className="ab-chart-plot" ref={box}>
            <svg viewBox={`0 0 ${W} ${H}`} width={W} height={H} role="img" aria-label={`${title ?? "Chart"}: ${points.length} values`}>
              <defs>
                <pattern id={hatch} width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
                  <rect width="6" height="6" className="ab-chart-small-bg" /><line x1="0" y1="0" x2="0" y2="6" className="ab-chart-small-line" />
                </pattern>
              </defs>
              {ticks.map((t) => (
                <g key={t}>
                  <line x1={PAD.left} x2={W - PAD.right} y1={yOf(t)} y2={yOf(t)} className={t === 0 ? "ab-chart-base" : "ab-chart-grid"} />
                  <text x={PAD.left - 6} y={yOf(t)} dy="0.32em" textAnchor="end" className="ab-chart-tick">{fmt(t)}</text>
                </g>
              ))}
              {block.config.kind === "line" ? (
                <>
                  <polyline fill="none" className="ab-chart-line"
                            points={points.map((p, i) => `${xOf(i)},${yOf(valueOf(p))}`).join(" ")} />
                  {points.map((p, i) => (
                    <circle key={i} cx={xOf(i)} cy={yOf(valueOf(p))} r={4} className={p.small ? "ab-chart-dot small" : "ab-chart-dot"}
                            fill={p.small ? `url(#${hatch})` : undefined} />
                  ))}
                </>
              ) : points.map((p, i) => {
                const width = Math.max(2, Math.min(40, band - 2));  // thin marks; at least a 2px surface gap between bars
                const h = Math.max(p.y === 0 ? 0 : 2, plotH - (yOf(valueOf(p)) - PAD.top));
                const x = xOf(i) - width / 2, y = PAD.top + plotH - h;
                const r = Math.min(4, width / 2, h);
                // rounded data end, square on the baseline
                const d = `M${x},${y + h} V${y + r} Q${x},${y} ${x + r},${y} H${x + width - r} Q${x + width},${y} ${x + width},${y + r} V${y + h} Z`;
                return <path key={i} d={d} className={p.small ? "ab-chart-bar small" : "ab-chart-bar"} fill={p.small ? `url(#${hatch})` : undefined} />;
              })}
              {points.map((p, i) => (i % every === 0 ? (
                <text key={`x${i}`} x={xOf(i)} y={H - PAD.bottom + 16} textAnchor="middle" className="ab-chart-tick">
                  {label(p.x, time).slice(0, 14)}</text>) : null))}
              {points.map((p, i) => (
                <rect key={`hit${i}`} x={PAD.left + band * i} y={PAD.top} width={band} height={plotH} className="ab-chart-hit"
                      tabIndex={0} aria-label={`${label(p.x, time)}: ${p.small ? "fewer than 5" : p.y === null ? "no value" : fmt(p.y)}`}
                      onMouseEnter={() => setHover(i)} onMouseLeave={() => setHover(null)} onFocus={() => setHover(i)} onBlur={() => setHover(null)} />
              ))}
            </svg>
            {hover !== null && points[hover] && (
              <div className="ab-chart-tip" role="status"
                   style={{ left: `${(xOf(hover) / W) * 100}%`, top: `${(yOf(valueOf(points[hover])) / H) * 100}%` }}>
                <span>{label(points[hover].x, time)}</span>
                <strong>{points[hover].small ? "<5" : points[hover].y === null ? "—" : fmt(points[hover].y!)}</strong>
              </div>
            )}
          </div>
          <p className="ab-chart-notes muted">
            {data.y_label}{data.truncated ? ` · first ${points.length} shown` : ""}{data.skipped ? ` · ${data.skipped} without a number left out` : ""}
            {points.some((p) => p.small) ? " · \"<5\" hides small counts" : ""}
          </p>
          <table className="sr-only">
            <caption>{title ?? "Chart"}</caption>
            <thead><tr><th scope="col">{time ? "Date" : "Group"}</th><th scope="col">{data.y_label}</th></tr></thead>
            <tbody>{points.map((p, i) => <tr key={i}><td>{label(p.x, time)}</td><td>{p.small ? "<5" : p.y ?? ""}</td></tr>)}</tbody>
          </table>
        </>
      )}
    </section>
  );
}
