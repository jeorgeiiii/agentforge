"use client";
/**
 * Roles and permissions - /admin/roles (PRD I-01, I-02)
 * The checkbox matrix: one row per permission, one column per role. Owners hold everything and some rows are owner-only,
 * so those boxes are fixed. Only owners can change the matrix; everyone else sees it read-only.
 */
import { Lock, RotateCcw } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { getPermissions, savePermissions, type PermissionMatrix } from "@/lib/api";
import { refreshPermissions } from "@/lib/permissions";
import { useSession } from "@/lib/session";
import { ListSkeleton } from "@/components/feedback";

const MODULES: { id: "build" | "operate" | "apps" | "admin"; title: string }[] = [
  { id: "build", title: "Build" },
  { id: "operate", title: "Operate" },
  { id: "apps", title: "Apps" },
  { id: "admin", title: "Admin" },
];

const same = (a: Record<string, string[]>, b: Record<string, string[]>) =>
  Object.keys({ ...a, ...b }).every((r) => [...(a[r] ?? [])].sort().join() === [...(b[r] ?? [])].sort().join());

export default function RolesPage() {
  const { workspace } = useSession();
  const ws = workspace!.id;
  const [data, setData] = useState<PermissionMatrix | null>(null);
  const [draft, setDraft] = useState<Record<string, string[]>>({});
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    setData(null);
    getPermissions(ws).then((d) => { setData(d); setDraft(d.matrix); }).catch((e) => setError(e.message));
  }, [ws]);

  const canChange = data?.my_permissions.includes("admin.roles.manage") ?? false;
  const dirty = data ? !same(draft, data.matrix) : false;
  const atDefaults = data ? same(draft, data.defaults) : true;
  const counts = useMemo(() => Object.fromEntries(Object.entries(draft).map(([r, keys]) => [r, keys.length])), [draft]);

  function toggle(role: string, key: string) {
    setNotice("");
    setDraft((d) => ({ ...d, [role]: d[role]?.includes(key) ? d[role].filter((k) => k !== key) : [...(d[role] ?? []), key] }));
  }

  async function save() {
    setSaving(true); setError("");
    try {
      const editable = Object.fromEntries(Object.entries(draft).filter(([r]) => r !== "owner"));
      const saved = await savePermissions(ws, editable);
      setData(saved); setDraft(saved.matrix); refreshPermissions(ws); setNotice("Saved. The new permissions apply straight away.");
    } catch (e) { setError(e instanceof Error ? e.message : "Could not save."); }
    finally { setSaving(false); }
  }

  if (!data) return error ? <p className="form-error" role="alert">{error}</p> : <ListSkeleton />;
  const roles = data.roles;

  return (
    <>
      {error && <p className="form-error" role="alert">{error}</p>}
      {notice && <p className="ge-ok" role="status">{notice}</p>}
      {!canChange && <p className="muted">You can see what each role may do. Only owners can change it.</p>}

      <div className="table-card">
        <table className="data-table perm-table">
          <thead>
            <tr>
              <th scope="col">Permission</th>
              {roles.map((r) => (
                <th key={r.id} scope="col" className="perm-col">
                  {r.label}<span className="perm-count">{r.id === "owner" ? data.catalog.length : counts[r.id] ?? 0}</span>
                </th>
              ))}
            </tr>
          </thead>
          {MODULES.map((m) => (
            <tbody key={m.id}>
              <tr className="perm-group"><th colSpan={roles.length + 1} scope="colgroup">{m.title}</th></tr>
              {data.catalog.filter((p) => p.module === m.id).map((p) => (
                <tr key={p.key}>
                  <th scope="row">
                    <span className="perm-label">{p.label}</span>
                    <code className="perm-key">{p.key}</code>
                  </th>
                  {roles.map((r) => {
                    const fixed = !r.editable || p.locked || !canChange;
                    const on = r.id === "owner" || (!p.locked && (draft[r.id] ?? []).includes(p.key));
                    return (
                      <td key={r.id} className="perm-col">
                        {p.locked && r.editable
                          ? <Lock size={14} aria-label="Owners only" className="perm-lock" />
                          : <input type="checkbox" checked={on} disabled={fixed} onChange={() => toggle(r.id, p.key)}
                                   aria-label={`${r.label}: ${p.label}`} />}
                      </td>
                    );
                  })}
                </tr>
              ))}
            </tbody>
          ))}
        </table>
      </div>

      {canChange && (
        <div className="perm-actions">
          <button type="button" className="btn" disabled={atDefaults || saving}
                  onClick={() => { setDraft({ ...data.defaults }); setNotice(""); }}>
            <RotateCcw size={16} aria-hidden /> Use the defaults
          </button>
          <span className="perm-spacer" />
          {dirty && <button type="button" className="btn" disabled={saving} onClick={() => setDraft(data.matrix)}>Discard</button>}
          <button type="button" className="btn primary" disabled={!dirty || saving} onClick={() => void save()}>
            {saving ? "Saving…" : "Save changes"}
          </button>
        </div>
      )}
    </>
  );
}
