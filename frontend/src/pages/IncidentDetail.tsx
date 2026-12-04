import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ArrowLeft } from "lucide-react";
import { getIncident, getIncidentEvidence, getIncidentHistory, updateIncidentStatus } from "../api/incidents";
import { getInvestigations } from "../api/rca";
import { getRemediation } from "../api/remediation";
import { useAsync } from "../hooks/useAsync";
import { useAction } from "../hooks/useAction";
import { useAuth } from "../auth/AuthContext";
import { Button, Card, EmptyState, ErrorState, KV, Notice, Pre, SeverityBadge, Skeleton, SkeletonRows, StatusBadge, cx, inputCls } from "../components/ui";
import RcaPanel from "../components/incident/RcaPanel";
import RemediationPanel from "../components/incident/RemediationPanel";
import RecoveryPanel from "../components/incident/RecoveryPanel";
import { parseDate, fmtDate, prettyJson } from "../utils/format";
import { getApprovalIdForAction, getExecutionIdForApproval } from "../utils/workflowStore";
import { INCIDENT_STATUSES, type IncidentStatus } from "../types/api";

type Tab = "overview" | "rca" | "remediation" | "recovery";
const TABS: { id: Tab; label: string }[] = [
  { id: "overview", label: "Overview & timeline" },
  { id: "rca", label: "Root cause analysis" },
  { id: "remediation", label: "Remediation & approval" },
  { id: "recovery", label: "Recovery" },
];

// RESOLVED is intentionally not offered: only the backend's verified recovery flow may resolve an incident.
const MANUAL_STATUSES = INCIDENT_STATUSES.filter((s) => s !== "RESOLVED");

export default function IncidentDetail() {
  const { incidentId = "" } = useParams();
  const { can } = useAuth();
  const [tab, setTab] = useState<Tab>("overview");
  const [version, setVersion] = useState(0);
  const bump = () => setVersion((v) => v + 1);

  const incident = useAsync(async () => (await getIncident(incidentId)).incident, [incidentId], 10000);
  const history = useAsync(async () => (await getIncidentHistory(incidentId)).history, [incidentId], 10000);
  const evidence = useAsync(async () => (await getIncidentEvidence(incidentId)).evidence, [incidentId]);
  const rca = useAsync(() => getInvestigations(incidentId), [incidentId]);
  const actions = useAsync(() => getRemediation(incidentId), [incidentId]);

  // After any mutation in a child panel, refresh the data this page owns.
  useEffect(() => {
    if (version === 0) return;
    void incident.reload();
    void history.reload();
    void rca.reload();
    void actions.reload();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [version]);

  const [nextStatus, setNextStatus] = useState<IncidentStatus>("INVESTIGATING");
  const change = useAction((s: IncidentStatus) => updateIncidentStatus(incidentId, s));

  if (incident.loading)
    return (
      <div className="space-y-4">
        <Skeleton className="h-8 w-64" />
        <SkeletonRows rows={5} />
      </div>
    );
  if (incident.error || !incident.data)
    return (
      <div className="space-y-4">
        <Link to="/incidents" className="inline-flex items-center gap-1 text-sm text-brand-400"><ArrowLeft className="h-4 w-4" /> Incidents</Link>
        <ErrorState message={incident.error ?? "Incident not found"} onRetry={incident.reload} />
      </div>
    );

  const inc = incident.data;
  const latestRca = (rca.data?.investigations ?? []).slice().sort((a, b) => +parseDate(b.created_at) - +parseDate(a.created_at))[0];

  // Execution IDs known to this browser for this incident's actions (backend has no listing endpoint).
  const executionIds = (actions.data?.actions ?? [])
    .map((a) => {
      const ap = getApprovalIdForAction(a.action_id);
      return ap ? getExecutionIdForApproval(ap) : null;
    })
    .filter((x): x is string => !!x);

  return (
    <div className="space-y-6">
      <div>
        <Link to="/incidents" className="mb-3 inline-flex items-center gap-1 text-sm text-brand-400 hover:underline"><ArrowLeft className="h-4 w-4" /> Incidents</Link>
        <div className="flex flex-wrap items-center gap-3">
          <h1 className="text-xl font-semibold text-white">{inc.title}</h1>
          <SeverityBadge severity={inc.severity} />
          <StatusBadge status={inc.status} />
        </div>
        <p className="mt-1 font-mono text-xs text-slate-500">{inc.incident_id}</p>
      </div>

      <div className="flex gap-1 overflow-x-auto border-b border-ink-700" role="tablist">
        {TABS.map((t) => (
          <button
            key={t.id}
            role="tab"
            aria-selected={tab === t.id}
            onClick={() => setTab(t.id)}
            className={cx(
              "whitespace-nowrap border-b-2 px-4 py-2 text-sm font-medium",
              tab === t.id ? "border-brand-500 text-white" : "border-transparent text-slate-400 hover:text-slate-200",
            )}
          >
            {t.label}
          </button>
        ))}
      </div>

      {tab === "overview" && (
        <div className="grid gap-6 xl:grid-cols-3">
          <div className="min-w-0 space-y-6 xl:col-span-2">
            <Card title="Details">
              <dl className="grid gap-4 sm:grid-cols-2">
                <KV label="Incident ID">{inc.incident_id}</KV>
                <KV label="Created">{fmtDate(inc.created_at)}</KV>
                <KV label="Severity"><SeverityBadge severity={inc.severity} /></KV>
                <KV label="Status"><StatusBadge status={inc.status} /></KV>
              </dl>
              <div className="mt-4">
                <div className="mb-1 text-xs uppercase tracking-wide text-slate-500">Description</div>
                <Pre>{inc.description || "—"}</Pre>
              </div>
            </Card>

            <Card title="Collected evidence" padded={false}>
              <div className="p-4">
                {evidence.loading ? (
                  <SkeletonRows rows={3} />
                ) : evidence.error ? (
                  <ErrorState message={evidence.error} onRetry={evidence.reload} />
                ) : !evidence.data?.length ? (
                  <EmptyState title="No evidence collected" />
                ) : (
                  <div className="space-y-3">
                    {evidence.data.map((e) => (
                      <details key={e.id} className="rounded-md border border-ink-600">
                        <summary className="cursor-pointer px-3 py-2 text-sm text-slate-200">
                          <span className="font-medium">{e.evidence_type}</span>
                          <span className="ml-2 text-xs text-slate-500">{e.source} · {fmtDate(e.collected_at)}</span>
                        </summary>
                        <div className="space-y-2 px-3 pb-3">
                          {(e.cpu_usage !== null || e.ram_usage !== null || e.disk_usage !== null) && (
                            <p className="text-xs text-slate-400">CPU {e.cpu_usage ?? "—"}% · RAM {e.ram_usage ?? "—"}% · Disk {e.disk_usage ?? "—"}%</p>
                          )}
                          <Pre>{prettyJson(e.evidence_data) || "—"}</Pre>
                        </div>
                      </details>
                    ))}
                  </div>
                )}
              </div>
            </Card>
          </div>

          <div className="min-w-0 space-y-6">
            <Card title="Status timeline">
              {history.loading ? (
                <SkeletonRows rows={3} />
              ) : history.error ? (
                <ErrorState message={history.error} onRetry={history.reload} />
              ) : !history.data?.length ? (
                <EmptyState title="No history" />
              ) : (
                <ol className="relative space-y-4 border-l border-ink-600 pl-4">
                  {history.data.map((h, i) => (
                    <li key={i} className="relative">
                      <span className="absolute -left-[21px] top-1.5 h-2.5 w-2.5 rounded-full bg-brand-500" />
                      <div className="text-sm text-slate-200">
                        {h.previous_status ? `${h.previous_status} → ${h.new_status}` : h.new_status}
                      </div>
                      <div className="text-xs text-slate-400">{h.description}</div>
                      <div className="text-xs text-slate-500">{fmtDate(h.created_at)} · {h.performed_by ?? "—"}</div>
                    </li>
                  ))}
                </ol>
              )}
            </Card>

            <Card title="Update status">
              {can("OPERATOR") ? (
                <div className="space-y-3">
                  <select className={inputCls} value={nextStatus} onChange={(e) => setNextStatus(e.target.value as IncidentStatus)} aria-label="New status">
                    {MANUAL_STATUSES.map((s) => <option key={s} value={s}>{s.replace(/_/g, " ")}</option>)}
                  </select>
                  <Button
                    className="w-full"
                    loading={change.pending}
                    disabled={nextStatus === inc.status}
                    onClick={async () => { if (await change.run(nextStatus)) { await incident.reload(); bump(); } }}
                  >
                    Apply status
                  </Button>
                  {change.error && <ErrorState message={change.error} />}
                  <p className="text-xs text-slate-500">Resolution is only set by the backend after verified recovery.</p>
                </div>
              ) : (
                <Notice tone="amber">VIEWER keys cannot change incident status.</Notice>
              )}
            </Card>

            <Card title="Next steps">
              <div className="space-y-2 text-sm">
                <button className="block text-brand-400 hover:underline" onClick={() => setTab("rca")}>View root cause analysis →</button>
                <button className="block text-brand-400 hover:underline" onClick={() => setTab("remediation")}>View remediation & approvals →</button>
                <button className="block text-brand-400 hover:underline" onClick={() => setTab("recovery")}>View recovery verification →</button>
              </div>
            </Card>
          </div>
        </div>
      )}

      {tab === "rca" && <RcaPanel incident={inc} onChanged={bump} />}
      {tab === "remediation" && (
        <RemediationPanel incident={inc} latestRootCause={latestRca?.probable_root_cause ?? null} onChanged={bump} />
      )}
      {tab === "recovery" && <RecoveryPanel incident={inc} executionIds={executionIds} version={version} onChanged={bump} />}
    </div>
  );
}
