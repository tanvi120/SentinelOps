import { useEffect, useState, type FormEvent } from "react";
import { getDashboardApplications, getDashboardIncidents } from "../../api/dashboard";
import { getRecoveries, verifyRecovery } from "../../api/recovery";
import { getExecution } from "../../api/execution";
import { useAsync } from "../../hooks/useAsync";
import { useAction } from "../../hooks/useAction";
import { useAuth } from "../../auth/AuthContext";
import { Button, Card, EmptyState, ErrorState, Field, KV, Notice, SkeletonRows, StatusBadge, inputCls } from "../ui";
import { fmtDate, fmtPct } from "../../utils/format";
import type { Incident, RecoveryRecordDto } from "../../types/api";

function RecoveryRecordView({ r }: { r: RecoveryRecordDto }) {
  const automatic = !r.execution_id;
  const hasMetrics = r.before_cpu_usage !== null || r.after_cpu_usage !== null;
  return (
    <div className="space-y-3 rounded-md border border-ink-600 p-4">
      <div className="flex flex-wrap items-center gap-2">
        <span className="font-mono text-xs text-slate-400">{r.recovery_id}</span>
        <StatusBadge status={r.status} />
        <span className="text-xs text-slate-500">{fmtDate(r.verified_at)}</span>
      </div>
      <dl className="grid gap-3 sm:grid-cols-3">
        <KV label="Execution">{r.execution_id ?? "— (automatic health-check verification)"}</KV>
        <KV label="Application health">{r.application_healthy ?? "—"}</KV>
        <KV label="Verification details">{r.verification_details ?? "—"}</KV>
      </dl>
      {hasMetrics ? (
        <table className="w-full max-w-md text-sm">
          <thead className="text-left text-xs uppercase tracking-wide text-slate-500">
            <tr><th className="py-1">Metric</th><th>Before</th><th>After</th></tr>
          </thead>
          <tbody className="divide-y divide-ink-700 text-slate-300">
            <tr><td className="py-1.5">CPU</td><td>{fmtPct(r.before_cpu_usage)}</td><td>{fmtPct(r.after_cpu_usage)}</td></tr>
            <tr><td className="py-1.5">RAM</td><td>{fmtPct(r.before_ram_usage)}</td><td>{fmtPct(r.after_ram_usage)}</td></tr>
            <tr><td className="py-1.5">Disk</td><td>{fmtPct(r.before_disk_usage)}</td><td>{fmtPct(r.after_disk_usage)}</td></tr>
          </tbody>
        </table>
      ) : (
        automatic && <p className="text-xs text-slate-500">No system metrics: this record was created by the monitor after consecutive successful health checks.</p>
      )}
    </div>
  );
}

export default function RecoveryPanel({
  incident,
  executionIds,
  version,
  onChanged,
}: {
  incident: Incident;
  executionIds: string[];
  version: number;
  onChanged: () => void;
}) {
  const { can } = useAuth();
  const recs = useAsync(() => getRecoveries(incident.incident_id), [incident.incident_id], 10000);
  const dashInc = useAsync(getDashboardIncidents, [incident.incident_id]);
  const dashApps = useAsync(getDashboardApplications, [incident.incident_id]);

  useEffect(() => {
    if (version === 0) return;
    void recs.reload();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [version]);

  const [executionId, setExecutionId] = useState(executionIds[0] ?? "");
  const [note, setNote] = useState("");
  const [open, setOpen] = useState(false);
  const [localError, setLocalError] = useState<string | null>(null);

  useEffect(() => {
    if (!executionId && executionIds[0]) setExecutionId(executionIds[0]);
  }, [executionIds, executionId]);

  // Execution status as reported by the backend for the selected execution.
  const execState = useAsync(async () => (executionId ? (await getExecution(executionId)).execution : null), [executionId]);

  const appId = dashInc.data?.incidents.find((i) => i.incident_id === incident.incident_id)?.app_id ?? null;
  const app = appId !== null ? dashApps.data?.applications.find((a) => a.app_id === appId) : undefined;

  const verify = useAction(verifyRecovery);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setLocalError(null);
    if (!executionId.trim()) {
      setLocalError("An execution ID is required.");
      return;
    }
    // Only identifiers (and an optional free-text note) are sent. The backend takes its own
    // fresh health check and telemetry; nothing entered here counts as proof of recovery.
    const r = await verify.run({
      incident_id: incident.incident_id,
      execution_id: executionId.trim(),
      manual_observation: note.trim() || undefined,
    });
    if (r) {
      setOpen(false);
      setNote("");
      await recs.reload();
      onChanged();
    }
  }

  const executionOk = execState.data?.status === "SUCCESS";
  const list = recs.data ?? [];
  const resolved = incident.status === "RESOLVED";

  return (
    <div className="space-y-4">
      <Card title="Recovery verification">
        {recs.loading ? (
          <SkeletonRows rows={3} />
        ) : recs.error ? (
          <ErrorState message={recs.error} onRetry={recs.reload} />
        ) : (
          <div className="space-y-4">
            <div className="flex flex-wrap items-center gap-2 text-sm">
              <span className="text-slate-400">Incident status (from backend):</span>
              <StatusBadge status={incident.status} />
              {resolved ? (
                <span className="text-emerald-300">Resolved</span>
              ) : list.length === 0 ? (
                <span className="text-amber-300">Verification pending — no recovery record yet</span>
              ) : list[0].status === "FAILED" ? (
                <span className="text-red-300">Last verification failed</span>
              ) : null}
            </div>
            {!list.length ? (
              <EmptyState title="No recovery records" hint="Recovery is recorded either automatically (consecutive healthy checks) or by running server-side verification after a successful execution." />
            ) : (
              list.map((r) => <RecoveryRecordView key={r.recovery_id} r={r} />)
            )}
          </div>
        )}
      </Card>

      <Card
        title="Verify recovery after execution"
        action={
          <Button variant="primary" size="sm" onClick={() => setOpen((o) => !o)} disabled={!can("OPERATOR")} title={can("OPERATOR") ? "" : "Requires OPERATOR or ADMIN role"}>
            {open ? "Close" : "Verify recovery"}
          </Button>
        }
      >
        <Notice>
          Recovery is verified by the <b>server</b>, not by this form: on submit the backend runs a fresh health check of the application
          (or fresh host telemetry for host-resource incidents) and applies its own fixed thresholds. Anything you type below is stored as a
          <b> manual observation</b> for the audit trail and is <b>never used as proof</b>.
        </Notice>
        {open && (
          <form onSubmit={submit} className="mt-4 space-y-4">
            <Field label="Execution ID" hint={executionIds.length ? "Executions run from this browser are suggested." : "Paste the EXE-… ID of a successful execution."}>
              <input className={inputCls} list="known-exec" value={executionId} onChange={(e) => setExecutionId(e.target.value)} placeholder="EXE-XXXXXXXX" />
              <datalist id="known-exec">{executionIds.map((x) => <option key={x} value={x} />)}</datalist>
            </Field>
            {executionId && execState.data && (
              <p className="text-xs text-slate-400">Backend reports execution status: <StatusBadge status={execState.data.status} /></p>
            )}
            {executionId && execState.error && <ErrorState message={execState.error} />}
            {executionId && execState.data && !executionOk && <Notice tone="amber">The backend only verifies recovery for SUCCESSFUL executions.</Notice>}
            {app && (
              <p className="text-xs text-slate-500">
                Backend's latest scheduled health check for <b>{app.name}</b>: <StatusBadge status={app.health_status} /> ({fmtDate(app.last_checked_at)}).
                Submitting runs a new check right now.
              </p>
            )}
            <Field label="Manual observation (optional, not used as proof)">
              <textarea className={inputCls} rows={2} maxLength={1000} value={note} onChange={(e) => setNote(e.target.value)} placeholder="What you checked by hand, if anything" />
            </Field>
            {(localError || verify.error) && <ErrorState message={(localError || verify.error)!} />}
            <div className="flex justify-end">
              <Button type="submit" variant="primary" loading={verify.pending}>Run server-side verification</Button>
            </div>
          </form>
        )}
      </Card>
    </div>
  );
}
