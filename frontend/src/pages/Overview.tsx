import { Link } from "react-router-dom";
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Activity, AlertTriangle, CheckCircle2, HeartPulse, Server, Siren, type LucideIcon } from "lucide-react";
import { getDashboardApplications, getDashboardIncidents, getHealthHistory, getOverview } from "../api/dashboard";
import { useAsync } from "../hooks/useAsync";
import {
  Card,
  EmptyState,
  ErrorState,
  HealthDot,
  SeverityBadge,
  Skeleton,
  SkeletonRows,
  StatusBadge,
} from "../components/ui";
import { fmtDate, fmtMs, fmtTime, relTime } from "../utils/format";

const POLL = 10000;

function Stat({ label, value, icon: Icon, tone }: { label: string; value: number | undefined; icon: LucideIcon; tone: string }) {
  return (
    <div className="rounded-lg border border-ink-600/70 bg-ink-800 p-4">
      <div className="flex items-center justify-between text-slate-400">
        <span className="text-xs uppercase tracking-wide">{label}</span>
        <Icon className={`h-4 w-4 ${tone}`} />
      </div>
      <div className="mt-2 text-3xl font-semibold text-white">
        {value === undefined ? <Skeleton className="h-8 w-12" /> : value}
      </div>
    </div>
  );
}

export default function Overview() {
  const overview = useAsync(getOverview, [], POLL);
  const apps = useAsync(getDashboardApplications, [], POLL);
  const incidents = useAsync(getDashboardIncidents, [], POLL);
  const history = useAsync(() => getHealthHistory(undefined, 60), [], POLL);

  const o = overview.data;
  const chartData = (history.data?.history ?? [])
    .filter((h) => h.response_time_ms !== null)
    .slice()
    .reverse()
    .map((h) => ({ t: fmtTime(h.checked_at), ms: h.response_time_ms, app: h.application_name }));

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold text-white">Overview</h1>
        <p className="text-sm text-slate-400">Live status from the SentinelOps backend. Refreshes every {POLL / 1000}s.</p>
      </div>

      {overview.error && <ErrorState message={overview.error} onRetry={overview.reload} />}

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-3 xl:grid-cols-6">
        <Stat label="Applications" value={o?.total_applications} icon={Server} tone="text-slate-400" />
        <Stat label="Healthy" value={o?.healthy_applications} icon={HeartPulse} tone="text-emerald-400" />
        <Stat label="Unhealthy / unknown" value={o?.unhealthy_or_unknown_applications} icon={AlertTriangle} tone="text-amber-400" />
        <Stat label="Active incidents" value={o?.active_incidents} icon={Siren} tone="text-red-400" />
        <Stat label="Resolved" value={o?.resolved_incidents} icon={CheckCircle2} tone="text-emerald-400" />
        <Stat label="Total incidents" value={o?.total_incidents} icon={Activity} tone="text-slate-400" />
      </div>

      <div className="grid gap-6 xl:grid-cols-2">
        <Card title="Application health" action={<Link to="/applications" className="text-xs text-brand-400 hover:underline">Manage</Link>} padded={false}>
          {apps.loading ? (
            <div className="p-4"><SkeletonRows /></div>
          ) : apps.error ? (
            <div className="p-4"><ErrorState message={apps.error} onRetry={apps.reload} /></div>
          ) : !apps.data?.applications.length ? (
            <EmptyState title="No enabled applications" hint="Register an application to start monitoring." />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead className="text-left text-xs uppercase tracking-wide text-slate-500">
                  <tr>
                    <th className="px-4 py-2">Application</th>
                    <th className="px-4 py-2">Status</th>
                    <th className="px-4 py-2">Last / avg response</th>
                    <th className="px-4 py-2">Checked</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-ink-700">
                  {apps.data.applications.map((a) => (
                    <tr key={a.app_id}>
                      <td className="px-4 py-2.5">
                        <div className="flex items-center gap-2 font-medium text-slate-100">
                          <HealthDot status={a.health_status} /> {a.name}
                        </div>
                        <div className="text-xs text-slate-500">{a.environment}</div>
                      </td>
                      <td className="px-4 py-2.5"><StatusBadge status={a.health_status} /></td>
                      <td className="px-4 py-2.5 text-slate-300">
                        {fmtMs(a.last_response_time_ms)} <span className="text-slate-500">/ {fmtMs(a.average_response_time_ms)}</span>
                      </td>
                      <td className="px-4 py-2.5 text-slate-400" title={fmtDate(a.last_checked_at)}>{relTime(a.last_checked_at)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>

        <Card title="Recent incidents" action={<Link to="/incidents" className="text-xs text-brand-400 hover:underline">View all</Link>} padded={false}>
          {incidents.loading ? (
            <div className="p-4"><SkeletonRows /></div>
          ) : incidents.error ? (
            <div className="p-4"><ErrorState message={incidents.error} onRetry={incidents.reload} /></div>
          ) : !incidents.data?.incidents.length ? (
            <EmptyState title="No incidents" hint="Incidents appear when a monitored application exceeds its failure threshold." />
          ) : (
            <ul className="divide-y divide-ink-700">
              {incidents.data.incidents.slice(0, 6).map((i) => (
                <li key={i.incident_id}>
                  <Link to={`/incidents/${i.incident_id}`} className="flex items-center justify-between gap-3 px-4 py-2.5 hover:bg-ink-700/50">
                    <div className="min-w-0">
                      <div className="truncate text-sm font-medium text-slate-100">{i.title}</div>
                      <div className="truncate text-xs text-slate-500">
                        {i.incident_id} · {relTime(i.created_at)}
                      </div>
                    </div>
                    <div className="flex shrink-0 gap-1.5">
                      <SeverityBadge severity={i.severity} />
                      <StatusBadge status={i.status} />
                    </div>
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>

      <Card title="Recent health checks — response time (ms)">
        {history.loading ? (
          <Skeleton className="h-56 w-full" />
        ) : history.error ? (
          <ErrorState message={history.error} onRetry={history.reload} />
        ) : !history.data?.history.length ? (
          <EmptyState title="No health checks recorded yet" />
        ) : (
          <div className="space-y-4">
            {chartData.length > 1 && (
              <div className="h-56">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={chartData}>
                    <CartesianGrid stroke="#2a3444" strokeDasharray="3 3" />
                    <XAxis dataKey="t" stroke="#64748b" fontSize={11} minTickGap={32} />
                    <YAxis stroke="#64748b" fontSize={11} width={44} />
                    <Tooltip contentStyle={{ background: "#151b25", border: "1px solid #2a3444", fontSize: 12 }} />
                    <Line type="monotone" dataKey="ms" stroke="#2dd4bf" dot={false} strokeWidth={2} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            )}
            <div className="max-h-64 overflow-auto">
              <table className="w-full text-sm">
                <thead className="sticky top-0 bg-ink-800 text-left text-xs uppercase tracking-wide text-slate-500">
                  <tr>
                    <th className="py-2 pr-4">Time</th>
                    <th className="py-2 pr-4">Application</th>
                    <th className="py-2 pr-4">Status</th>
                    <th className="py-2 pr-4">HTTP</th>
                    <th className="py-2">Response</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-ink-700">
                  {history.data.history.slice(0, 20).map((h) => (
                    <tr key={h.id}>
                      <td className="py-2 pr-4 text-slate-400">{fmtDate(h.checked_at)}</td>
                      <td className="py-2 pr-4 text-slate-200">{h.application_name ?? `#${h.app_id}`}</td>
                      <td className="py-2 pr-4"><StatusBadge status={h.status} /></td>
                      <td className="py-2 pr-4 text-slate-300">{h.http_status_code ?? "—"}</td>
                      <td className="py-2 text-slate-300">{fmtMs(h.response_time_ms)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </Card>
    </div>
  );
}
