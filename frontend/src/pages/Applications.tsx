import { useState, type FormEvent } from "react";
import { Edit3, History, Play, Plus, Power, Trash2 } from "lucide-react";
import { checkAppHealth, createApp, deleteApp, getAppHistory, listApps, updateApp } from "../api/applications";
import { getDashboardApplications } from "../api/dashboard";
import { useAsync } from "../hooks/useAsync";
import { useAction } from "../hooks/useAction";
import { useAuth } from "../auth/AuthContext";
import {
  Button,
  Card,
  ConfirmDialog,
  EmptyState,
  ErrorState,
  Field,
  HealthDot,
  Modal,
  Notice,
  SkeletonRows,
  StatusBadge,
  inputCls,
} from "../components/ui";
import { fmtDate, fmtMs, relTime } from "../utils/format";
import type { DashboardApplication, ManualHealthResult, MonitoredApp, MonitoredAppInput } from "../types/api";

const POLL = 10000;

const EMPTY: MonitoredAppInput = {
  name: "",
  health_url: "",
  environment: "development",
  interval_seconds: 10,
  failure_threshold: 3,
  timeout_seconds: 5,
  enabled: true,
};

// Constraints mirror schemas/monitored_app.py
function validate(f: MonitoredAppInput): Record<string, string> {
  const e: Record<string, string> = {};
  if (f.name.trim().length < 2 || f.name.length > 150) e.name = "Name must be 2–150 characters.";
  if (!f.health_url.trim() || f.health_url.length > 500) e.health_url = "Health URL is required (max 500 characters).";
  if (f.environment.length > 50) e.environment = "Max 50 characters.";
  if (!Number.isInteger(f.interval_seconds) || f.interval_seconds < 5 || f.interval_seconds > 3600)
    e.interval_seconds = "Whole number between 5 and 3600.";
  if (!Number.isInteger(f.failure_threshold) || f.failure_threshold < 1 || f.failure_threshold > 20)
    e.failure_threshold = "Whole number between 1 and 20.";
  if (!(f.timeout_seconds > 0) || f.timeout_seconds > 60) e.timeout_seconds = "Greater than 0 and at most 60.";
  return e;
}

function AppForm({
  initial,
  onSubmit,
  onClose,
  submitLabel,
}: {
  initial: MonitoredAppInput;
  onSubmit: (f: MonitoredAppInput) => Promise<unknown>;
  onClose: () => void;
  submitLabel: string;
}) {
  const [f, setF] = useState(initial);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const action = useAction(onSubmit);
  const set = <K extends keyof MonitoredAppInput>(k: K, v: MonitoredAppInput[K]) => setF((p) => ({ ...p, [k]: v }));

  async function submit(ev: FormEvent) {
    ev.preventDefault();
    const errs = validate(f);
    setErrors(errs);
    if (Object.keys(errs).length) return;
    const ok = await action.run({ ...f, name: f.name.trim(), health_url: f.health_url.trim() });
    if (ok !== undefined) onClose();
  }
  const num = (k: "interval_seconds" | "failure_threshold" | "timeout_seconds") => (e: React.ChangeEvent<HTMLInputElement>) =>
    set(k, e.target.value === "" ? NaN : Number(e.target.value));

  return (
    <form onSubmit={submit} className="space-y-4">
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label="Name" error={errors.name}>
          <input className={inputCls} value={f.name} onChange={(e) => set("name", e.target.value)} />
        </Field>
        <Field label="Environment" error={errors.environment}>
          <input className={inputCls} value={f.environment} onChange={(e) => set("environment", e.target.value)} />
        </Field>
      </div>
      <Field label="Health URL" error={errors.health_url} hint="Must be allowed by the backend SSRF policy (SSRF_ALLOWED_HOSTS).">
        <input className={inputCls} placeholder="http://127.0.0.1:9000/health" value={f.health_url} onChange={(e) => set("health_url", e.target.value)} />
      </Field>
      <div className="grid gap-4 sm:grid-cols-3">
        <Field label="Interval (s)" error={errors.interval_seconds} hint="5–3600">
          <input type="number" className={inputCls} value={Number.isNaN(f.interval_seconds) ? "" : f.interval_seconds} onChange={num("interval_seconds")} />
        </Field>
        <Field label="Failure threshold" error={errors.failure_threshold} hint="1–20">
          <input type="number" className={inputCls} value={Number.isNaN(f.failure_threshold) ? "" : f.failure_threshold} onChange={num("failure_threshold")} />
        </Field>
        <Field label="Timeout (s)" error={errors.timeout_seconds} hint="0–60">
          <input type="number" step="0.5" className={inputCls} value={Number.isNaN(f.timeout_seconds) ? "" : f.timeout_seconds} onChange={num("timeout_seconds")} />
        </Field>
      </div>
      <label className="flex items-center gap-2 text-sm text-slate-300">
        <input type="checkbox" checked={f.enabled} onChange={(e) => set("enabled", e.target.checked)} /> Monitoring enabled
      </label>
      {action.error && <ErrorState message={action.error} />}
      <div className="flex justify-end gap-2">
        <Button type="button" onClick={onClose} disabled={action.pending}>Cancel</Button>
        <Button type="submit" variant="primary" loading={action.pending}>{submitLabel}</Button>
      </div>
    </form>
  );
}

function HistoryModal({ app, onClose }: { app: MonitoredApp; onClose: () => void }) {
  const h = useAsync(() => getAppHistory(app.id), [app.id]);
  return (
    <Modal open title={`Health history — ${app.name}`} onClose={onClose} wide>
      {h.loading ? (
        <SkeletonRows />
      ) : h.error ? (
        <ErrorState message={h.error} onRetry={h.reload} />
      ) : !h.data?.history.length ? (
        <EmptyState title="No health checks recorded" />
      ) : (
        <div className="max-h-96 overflow-auto">
          <table className="w-full text-sm">
            <thead className="sticky top-0 bg-ink-800 text-left text-xs uppercase tracking-wide text-slate-500">
              <tr><th className="py-2 pr-3">Checked</th><th className="pr-3">Status</th><th className="pr-3">HTTP</th><th className="pr-3">Response</th><th>Error</th></tr>
            </thead>
            <tbody className="divide-y divide-ink-700">
              {h.data.history.map((r) => (
                <tr key={r.id}>
                  <td className="py-2 pr-3 text-slate-400">{fmtDate(r.checked_at)}</td>
                  <td className="pr-3"><StatusBadge status={r.status} /></td>
                  <td className="pr-3 text-slate-300">{r.http_status_code ?? "—"}</td>
                  <td className="pr-3 text-slate-300">{fmtMs(r.response_time_ms)}</td>
                  <td className="max-w-[16rem] truncate text-slate-500" title={r.error ?? ""}>{r.error ?? ""}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="mt-2 text-xs text-slate-500">{h.data.total_records} records</p>
        </div>
      )}
    </Modal>
  );
}

export default function Applications() {
  const { can } = useAuth();
  const apps = useAsync(listApps, [], POLL);
  const dash = useAsync(getDashboardApplications, [], POLL);
  const [adding, setAdding] = useState(false);
  const [editing, setEditing] = useState<MonitoredApp | null>(null);
  const [deleting, setDeleting] = useState<MonitoredApp | null>(null);
  const [historyApp, setHistoryApp] = useState<MonitoredApp | null>(null);
  const [checkResult, setCheckResult] = useState<ManualHealthResult | null>(null);
  const [rowError, setRowError] = useState<string | null>(null);

  const reloadAll = async () => {
    await Promise.all([apps.reload(), dash.reload()]);
  };

  const del = useAction(deleteApp);
  const toggle = useAction((a: MonitoredApp) => updateApp(a.id, { enabled: !a.enabled }));
  const check = useAction(checkAppHealth);

  const dashById = new Map<number, DashboardApplication>((dash.data?.applications ?? []).map((d) => [d.app_id, d]));

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold text-white">Monitored applications</h1>
          <p className="text-sm text-slate-400">Registered services, their latest health and monitoring settings.</p>
        </div>
        <Button variant="primary" onClick={() => setAdding(true)} disabled={!can("OPERATOR")} title={can("OPERATOR") ? "" : "Requires OPERATOR or ADMIN role"}>
          <Plus className="h-4 w-4" /> Add application
        </Button>
      </div>

      {!can("OPERATOR") && <Notice tone="amber">Your key has the VIEWER role: applications are read-only.</Notice>}
      {rowError && <ErrorState message={rowError} />}
      {checkResult && (
        <Notice tone={checkResult.health.status === "healthy" ? "green" : "amber"}>
          Manual check of <b>{checkResult.application}</b>: {checkResult.health.status}
          {checkResult.health.http_status_code ? ` · HTTP ${checkResult.health.http_status_code}` : ""} ·{" "}
          {fmtMs(checkResult.health.response_time_ms)}
          {checkResult.health.error ? ` · ${checkResult.health.error}` : ""}
        </Notice>
      )}

      <Card padded={false}>
        {apps.loading ? (
          <div className="p-4"><SkeletonRows rows={5} /></div>
        ) : apps.error ? (
          <div className="p-4"><ErrorState message={apps.error} onRetry={apps.reload} /></div>
        ) : !apps.data?.applications.length ? (
          <EmptyState title="No applications registered" hint="Add an application with a reachable health endpoint to begin monitoring." />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="text-left text-xs uppercase tracking-wide text-slate-500">
                <tr>
                  <th className="px-4 py-2">Application</th>
                  <th className="px-4 py-2">Health URL</th>
                  <th className="px-4 py-2">Monitoring</th>
                  <th className="px-4 py-2">Latest health</th>
                  <th className="px-4 py-2 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-ink-700">
                {apps.data.applications.map((a) => {
                  const d = dashById.get(a.id);
                  return (
                    <tr key={a.id} className={a.enabled ? "" : "opacity-60"}>
                      <td className="px-4 py-3">
                        <div className="font-medium text-slate-100">{a.name}</div>
                        <div className="text-xs text-slate-500">#{a.id} · {a.environment}</div>
                      </td>
                      <td className="max-w-[18rem] truncate px-4 py-3 font-mono text-xs text-slate-400" title={a.health_url}>{a.health_url}</td>
                      <td className="px-4 py-3 text-xs text-slate-400">
                        <div>{a.enabled ? <span className="text-emerald-300">Enabled</span> : <span className="text-slate-400">Disabled</span>}</div>
                        <div>every {a.interval_seconds}s · threshold {a.failure_threshold}</div>
                      </td>
                      <td className="px-4 py-3">
                        {d ? (
                          <div className="space-y-0.5">
                            <div className="flex items-center gap-2"><HealthDot status={d.health_status} /><StatusBadge status={d.health_status} /></div>
                            <div className="text-xs text-slate-400">{fmtMs(d.last_response_time_ms)} · {relTime(d.last_checked_at)}</div>
                            {d.last_error && <div className="max-w-[14rem] truncate text-xs text-red-300/80" title={d.last_error}>{d.last_error}</div>}
                          </div>
                        ) : (
                          <span className="text-xs text-slate-500">{a.enabled ? "Loading…" : "Not monitored (disabled)"}</span>
                        )}
                      </td>
                      <td className="px-4 py-3">
                        <div className="flex justify-end gap-1.5">
                          <Button size="sm" title="Run health check now" disabled={!can("OPERATOR") || check.pending}
                            onClick={async () => {
                              setRowError(null);
                              const r = await check.run(a.id);
                              if (r) { setCheckResult(r); await reloadAll(); }
                            }}>
                            <Play className="h-3.5 w-3.5" /> Check
                          </Button>
                          <Button size="sm" title="Health history" onClick={() => setHistoryApp(a)}><History className="h-3.5 w-3.5" /></Button>
                          <Button size="sm" title={a.enabled ? "Disable monitoring" : "Enable monitoring"} disabled={!can("OPERATOR") || toggle.pending}
                            onClick={async () => { setRowError(null); const r = await toggle.run(a); if (r) await reloadAll(); }}>
                            <Power className="h-3.5 w-3.5" />
                          </Button>
                          <Button size="sm" title="Edit" disabled={!can("OPERATOR")} onClick={() => setEditing(a)}><Edit3 className="h-3.5 w-3.5" /></Button>
                          <Button size="sm" title={can("ADMIN") ? "Delete" : "Requires ADMIN role"} disabled={!can("ADMIN")} onClick={() => setDeleting(a)}>
                            <Trash2 className="h-3.5 w-3.5 text-red-400" />
                          </Button>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </Card>
      {(toggle.error || check.error) && <ErrorState message={(toggle.error || check.error)!} />}

      <Modal open={adding} title="Add application" onClose={() => setAdding(false)} wide>
        <AppForm
          initial={EMPTY}
          submitLabel="Register"
          onClose={() => setAdding(false)}
          onSubmit={async (f) => { const r = await createApp(f); await reloadAll(); return r; }}
        />
      </Modal>

      {editing && (
        <Modal open title={`Edit ${editing.name}`} onClose={() => setEditing(null)} wide>
          <AppForm
            initial={{
              name: editing.name,
              health_url: editing.health_url,
              environment: editing.environment,
              interval_seconds: editing.interval_seconds,
              failure_threshold: editing.failure_threshold,
              timeout_seconds: editing.timeout_seconds,
              enabled: editing.enabled,
            }}
            submitLabel="Save changes"
            onClose={() => setEditing(null)}
            onSubmit={async (f) => { const r = await updateApp(editing.id, f); await reloadAll(); return r; }}
          />
        </Modal>
      )}

      {historyApp && <HistoryModal app={historyApp} onClose={() => setHistoryApp(null)} />}

      <ConfirmDialog
        open={!!deleting}
        title="Delete application"
        message={<>Delete <b>{deleting?.name}</b>? Monitoring stops and the backend removes it. This cannot be undone.</>}
        confirmLabel="Delete"
        pending={del.pending}
        error={del.error}
        onClose={() => { setDeleting(null); del.clearError(); }}
        onConfirm={async () => {
          if (!deleting) return;
          const r = await del.run(deleting.id);
          if (r) { setDeleting(null); await reloadAll(); }
        }}
      />
    </div>
  );
}
