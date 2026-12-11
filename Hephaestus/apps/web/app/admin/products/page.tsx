"use client";
/**
 * Products (super admin only) - /admin/products
 * Switch the products this deployment was shipped with on and off. Modules outside the licence never appear here:
 * they can only be added by redeploying with a different AGENTFORGE_EDITION / AGENTFORGE_MODULES.
 */
import { useEffect, useState } from "react";
import { getAdminModules, setAdminModules, type AdminModules, type ModuleKey } from "@/lib/api";
import { useModules } from "@/lib/modules";

export default function ModulesSettings() {
  const { isSuperadmin, refresh } = useModules();
  const [data, setData] = useState<AdminModules | null>(null);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!isSuperadmin) return;
    getAdminModules().then(setData).catch((reason) => setError(reason instanceof Error ? reason.message : "Could not load modules."));
  }, [isSuperadmin]);

  if (!isSuperadmin) {
    return <p className="muted">Only a platform super admin can see this page.</p>;
  }

  async function toggle(key: ModuleKey) {
    if (!data) return;
    const enabled = data.modules.filter((m) => (m.key === key ? !m.enabled : m.enabled)).map((m) => m.key);
    setSaving(true);
    setError("");
    try {
      setData(await setAdminModules(enabled));
      await refresh();  // menus update straight away
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not save.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <section>
      <h2>Products in this deployment</h2>
      <p className="muted">
        Edition: <strong>{data?.edition ?? "…"}</strong>. A product that is off disappears for everyone: its menus,
        pages and API. Turning it back on brings everything back; no data is deleted.
      </p>
      {error && <p className="form-error" role="alert">{error}</p>}
      <div className="list">
        {data?.modules.map((m) => (
          <div key={m.key} className="card wf-card">
            <div className="wf-main">
              <strong>{m.label}</strong>
              {!m.available && <span className="badge wait" style={{ marginLeft: 8 }}>coming later</span>}
              <div className="muted">{m.description}</div>
            </div>
            <div className="wf-actions">
              <label>
                <input type="checkbox" checked={m.enabled} disabled={saving} onChange={() => void toggle(m.key)} />{" "}
                {m.enabled ? "On" : "Off"}
              </label>
            </div>
          </div>
        ))}
      </div>
    </section>
  );
}
