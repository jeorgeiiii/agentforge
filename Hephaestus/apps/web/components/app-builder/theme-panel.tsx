"use client";
/** The builder's Theme panel (A-06): colour, mode, corners, density and logo. Changes show in the canvas at once. */
import { ImageUp, RotateCcw, X } from "lucide-react";
import { useEffect, useState } from "react";
import { AAVYA_PRIMARY, PRESETS, contrast, type AppTheme } from "@/lib/app-theme";
import { listFiles, uploadFile, type StoredFile } from "@/lib/api";

const LOGO_TYPES = ["image/png", "image/jpeg"];
const OPTIONS = {
  mode: [["", "Follow Hephaestus"], ["light", "Light"], ["dark", "Dark"], ["system", "Device"]],
  corners: [["sharp", "Sharp"], ["default", "Default"], ["round", "Round"]],
  density: [["comfortable", "Comfortable"], ["compact", "Compact"]],
} as const;

export default function ThemePanel({ workspaceId, theme, onChange, onClose }: {
  workspaceId: number; theme: AppTheme | null; onChange: (theme: AppTheme | null) => void; onClose: () => void;
}) {
  const [files, setFiles] = useState<StoredFile[] | null>(null);
  const [hex, setHex] = useState(theme?.primary ?? AAVYA_PRIMARY);
  const [error, setError] = useState("");
  useEffect(() => { listFiles(workspaceId).then((all) => setFiles(all.filter((f) => LOGO_TYPES.includes(f.mime) && f.size <= 1_000_000))).catch(() => setFiles([])); }, [workspaceId]);
  useEffect(() => { setHex(theme?.primary ?? AAVYA_PRIMARY); }, [theme?.primary]);

  const set = (patch: Partial<AppTheme>) => {
    const next: AppTheme = { ...(theme ?? {}), ...patch };
    for (const key of Object.keys(next) as (keyof AppTheme)[]) if (next[key] === null || next[key] === "") delete next[key];
    onChange(Object.keys(next).length ? next : null);
  };
  const primary = theme?.primary ?? AAVYA_PRIMARY;
  const lowContrast = Math.min(contrast(primary, "#FFFFFF"), contrast(primary, "#121212")) < 3;
  const logoMissing = !!theme?.logo_file_id && files !== null && !files.some((f) => f.id === theme.logo_file_id);

  const upload = async (file: File | undefined) => {
    if (!file) return;
    setError("");
    if (!LOGO_TYPES.includes(file.type)) { setError("The logo must be a PNG or JPEG image."); return; }
    if (file.size > 1_000_000) { setError("The logo must be 1 MB or smaller."); return; }
    try {
      const stored = await uploadFile(file, workspaceId);
      setFiles((now) => [stored, ...(now ?? [])]);
      set({ logo_file_id: stored.id });
    } catch (e) { setError(e instanceof Error ? e.message : "Could not upload the logo."); }
  };

  return (
    <aside className="tp" role="dialog" aria-label="Theme">
      <div className="tp-head"><strong>Theme</strong>
        <button type="button" className="btn small" onClick={onClose} aria-label="Close"><X size={14} aria-hidden /></button></div>

      <fieldset><legend>Primary colour</legend>
        <div className="tp-colour">
          <input type="color" value={HEXOK(hex) ? hex : primary} aria-label="Pick a colour" onChange={(e) => { setHex(e.target.value.toUpperCase()); set({ primary: e.target.value.toUpperCase() }); }} />
          <input className="input-field" value={hex} aria-label="Colour (hex)" maxLength={7}
                 onChange={(e) => { setHex(e.target.value); if (HEXOK(e.target.value)) set({ primary: e.target.value.toUpperCase() }); }} />
        </div>
        <div className="tp-swatches">{PRESETS.map((c) => (
          <button key={c} type="button" className={`tp-swatch${primary.toUpperCase() === c ? " active" : ""}`} style={{ background: c }}
                  aria-label={c === AAVYA_PRIMARY ? `Aavya indigo ${c}` : c} aria-pressed={primary.toUpperCase() === c}
                  onClick={() => set({ primary: c === AAVYA_PRIMARY ? undefined : c })} />
        ))}</div>
        {lowContrast && <p className="tp-note" role="status">Buttons may be hard to see with this colour.</p>}
      </fieldset>

      {(Object.keys(OPTIONS) as (keyof typeof OPTIONS)[]).map((key) => (
        <fieldset key={key}><legend>{{ mode: "Light or dark", corners: "Corners", density: "Density" }[key]}</legend>
          <div className="tp-seg" role="group">
            {OPTIONS[key].map(([value, label]) => {
              const current = (theme?.[key] as string | undefined) ?? (key === "mode" ? "" : key === "corners" ? "default" : "comfortable");
              return <button key={value} type="button" aria-pressed={current === value} className={current === value ? "active" : ""}
                             onClick={() => set({ [key]: value || undefined } as Partial<AppTheme>)}>{label}</button>;
            })}
          </div>
        </fieldset>
      ))}

      <fieldset><legend>Logo</legend>
        {logoMissing && <p className="tp-note" role="status">Logo missing: the file was deleted, or you can&apos;t see it in Files.
          <button type="button" className="btn small" onClick={() => set({ logo_file_id: undefined })}>Remove logo</button></p>}
        <select className="input-field" aria-label="Logo" value={logoMissing ? "" : theme?.logo_file_id ?? ""}
                onChange={(e) => set({ logo_file_id: e.target.value || undefined })}>
          <option value="">No logo (show the app name)</option>
          {(files ?? []).map((f) => <option key={f.id} value={f.id}>{f.name}</option>)}
        </select>
        <label className="btn small tp-upload"><ImageUp size={14} aria-hidden /> Upload a PNG or JPEG
          <input type="file" accept="image/png,image/jpeg" hidden onChange={(e) => void upload(e.target.files?.[0])} /></label>
        {error && <p className="form-error" role="alert">{error}</p>}
      </fieldset>

      <button type="button" className="btn" onClick={() => onChange(null)}><RotateCcw size={14} aria-hidden /> Reset to Aavya</button>
    </aside>
  );
}

function HEXOK(value: string) { return /^#[0-9a-f]{6}$/i.test(value); }
