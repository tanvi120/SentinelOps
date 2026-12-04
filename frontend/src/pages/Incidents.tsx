import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { listIncidents } from "../api/incidents";
import { useAsync } from "../hooks/useAsync";
import { Card, EmptyState, ErrorState, SeverityBadge, SkeletonRows, StatusBadge, inputCls } from "../components/ui";
import { fmtDate } from "../utils/format";
import { INCIDENT_STATUSES, SEVERITIES } from "../types/api";

export default function Incidents() {
  const incidents = useAsync(listIncidents, [], 10000);
  const [severity, setSeverity] = useState("");
  const [status, setStatus] = useState("");
  const [q, setQ] = useState("");

  const rows = useMemo(
    () =>
      (incidents.data?.incidents ?? []).filter(
        (i) =>
          (!severity || i.severity === severity) &&
          (!status || i.status === status) &&
          (!q || `${i.incident_id} ${i.title}`.toLowerCase().includes(q.toLowerCase())),
      ),
    [incidents.data, severity, status, q],
  );

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold text-white">Incidents</h1>
        <p className="text-sm text-slate-400">Incidents are created automatically when a monitored application exceeds its failure threshold.</p>
      </div>

      <div className="flex flex-wrap gap-3">
        <input className={inputCls + " max-w-xs"} placeholder="Search ID or title" value={q} onChange={(e) => setQ(e.target.value)} />
        <select className={inputCls + " max-w-[11rem]"} value={severity} onChange={(e) => setSeverity(e.target.value)} aria-label="Severity filter">
          <option value="">All severities</option>
          {SEVERITIES.map((s) => <option key={s}>{s}</option>)}
        </select>
        <select className={inputCls + " max-w-[13rem]"} value={status} onChange={(e) => setStatus(e.target.value)} aria-label="Status filter">
          <option value="">All statuses</option>
          {INCIDENT_STATUSES.map((s) => <option key={s} value={s}>{s.replace(/_/g, " ")}</option>)}
        </select>
      </div>

      <Card padded={false}>
        {incidents.loading ? (
          <div className="p-4"><SkeletonRows rows={6} /></div>
        ) : incidents.error ? (
          <div className="p-4"><ErrorState message={incidents.error} onRetry={incidents.reload} /></div>
        ) : !incidents.data?.incidents.length ? (
          <EmptyState title="No incidents" hint="Nothing has failed yet." />
        ) : !rows.length ? (
          <EmptyState title="No incidents match the filters" />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="text-left text-xs uppercase tracking-wide text-slate-500">
                <tr>
                  <th className="px-4 py-2">Incident</th>
                  <th className="px-4 py-2">Severity</th>
                  <th className="px-4 py-2">Status</th>
                  <th className="px-4 py-2">Created</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-ink-700">
                {rows.map((i) => (
                  <tr key={i.incident_id} className="hover:bg-ink-700/40">
                    <td className="px-4 py-3">
                      <Link to={`/incidents/${i.incident_id}`} className="font-medium text-slate-100 hover:text-brand-400">{i.title}</Link>
                      <div className="font-mono text-xs text-slate-500">{i.incident_id}</div>
                    </td>
                    <td className="px-4 py-3"><SeverityBadge severity={i.severity} /></td>
                    <td className="px-4 py-3"><StatusBadge status={i.status} /></td>
                    <td className="px-4 py-3 text-slate-400">{fmtDate(i.created_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
      {incidents.data && <p className="text-xs text-slate-500">Showing {rows.length} of {incidents.data.total_incidents}</p>}
    </div>
  );
}
