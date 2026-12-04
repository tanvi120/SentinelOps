import { useState } from "react";
import { Brain, CheckCircle2, HelpCircle, Lightbulb, ShieldQuestion } from "lucide-react";
import { getIncidentEvidence } from "../../api/incidents";
import { getInvestigations, investigate } from "../../api/rca";
import { useAsync } from "../../hooks/useAsync";
import { useAction } from "../../hooks/useAction";
import { useAuth } from "../../auth/AuthContext";
import { Badge, Button, Card, EmptyState, ErrorState, Field, Notice, SkeletonRows, inputCls } from "../ui";
import { parseDate, fmtDate } from "../../utils/format";
import type { Incident, IncidentEvidence, Investigation } from "../../types/api";

function List({ items, empty }: { items: string[]; empty: string }) {
  if (!items.length) return <p className="text-sm text-slate-500">{empty}</p>;
  return (
    <ul className="list-inside list-disc space-y-1 text-sm text-slate-300">
      {items.map((x, i) => <li key={i}>{x}</li>)}
    </ul>
  );
}

export function InvestigationView({ inv }: { inv: Investigation }) {
  const pct = Math.round(inv.confidence * 100);
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-2 text-xs text-slate-400">
        <Badge tone="violet">{inv.failure_category}</Badge>
        <Badge tone={pct >= 70 ? "green" : pct >= 40 ? "amber" : "red"}>Confidence {pct}%</Badge>
        <span>Investigation #{inv.investigation_id} · {fmtDate(inv.created_at)}</span>
      </div>
      <div>
        <h4 className="mb-1 text-xs uppercase tracking-wide text-slate-500">Summary</h4>
        <p className="text-sm text-slate-200">{inv.summary}</p>
      </div>
      <div className="rounded-md border border-brand-500/30 bg-brand-500/5 p-3">
        <h4 className="mb-1 flex items-center gap-1.5 text-xs uppercase tracking-wide text-brand-400"><Brain className="h-3.5 w-3.5" /> Probable root cause</h4>
        <p className="text-sm text-slate-100">{inv.probable_root_cause}</p>
      </div>
      <div className="grid gap-4 lg:grid-cols-2">
        <div className="rounded-md border border-emerald-500/25 p-3">
          <h4 className="mb-2 flex items-center gap-1.5 text-xs uppercase tracking-wide text-emerald-400"><CheckCircle2 className="h-3.5 w-3.5" /> Confirmed evidence</h4>
          <List items={inv.confirmed_evidence} empty="No confirmed evidence reported." />
        </div>
        <div className="rounded-md border border-amber-500/25 p-3">
          <h4 className="mb-2 flex items-center gap-1.5 text-xs uppercase tracking-wide text-amber-400"><HelpCircle className="h-3.5 w-3.5" /> Possible causes (unconfirmed)</h4>
          <List items={inv.possible_causes} empty="No alternative causes reported." />
        </div>
        <div className="rounded-md border border-ink-600 p-3">
          <h4 className="mb-2 flex items-center gap-1.5 text-xs uppercase tracking-wide text-sky-400"><Lightbulb className="h-3.5 w-3.5" /> Recommendations</h4>
          <List items={inv.recommendations} empty="No recommendations." />
        </div>
        <div className="rounded-md border border-ink-600 p-3">
          <h4 className="mb-2 flex items-center gap-1.5 text-xs uppercase tracking-wide text-slate-400"><ShieldQuestion className="h-3.5 w-3.5" /> Missing information</h4>
          <List items={inv.missing_information} empty="None reported." />
        </div>
      </div>
    </div>
  );
}

function buildIncidentText(i: Incident) {
  // The backend RCA validator requires an "Original Severity:" line (see services/rca_service.py).
  return `Incident ID: ${i.incident_id}\nIncident Title: ${i.title}\nOriginal Severity: ${i.severity}\nIncident Description: ${i.description ?? ""}`;
}
function buildEvidenceText(list: IncidentEvidence[]) {
  return JSON.stringify(
    list.map((e) => ({
      type: e.evidence_type,
      source: e.source,
      collected_at: e.collected_at,
      cpu_usage: e.cpu_usage,
      ram_usage: e.ram_usage,
      disk_usage: e.disk_usage,
      data: (() => { try { return e.evidence_data ? JSON.parse(e.evidence_data) : null; } catch { return e.evidence_data; } })(),
    })),
    null,
    2,
  );
}

export default function RcaPanel({ incident, onChanged }: { incident: Incident; onChanged: () => void }) {
  const { can } = useAuth();
  // Automatic RCA is saved by the backend a few seconds after the incident appears, so poll.
  const rca = useAsync(() => getInvestigations(incident.incident_id), [incident.incident_id], 8000);
  const evidence = useAsync(() => getIncidentEvidence(incident.incident_id), [incident.incident_id]);
  const [open, setOpen] = useState(false);
  const [incText, setIncText] = useState("");
  const [evText, setEvText] = useState("");

  const run = useAction(investigate);

  function openForm() {
    setIncText(buildIncidentText(incident));
    setEvText(evidence.data ? buildEvidenceText(evidence.data.evidence) : "");
    setOpen(true);
  }

  async function submit() {
    const r = await run.run({ incident_id: incident.incident_id, incident: incText, evidence: evText });
    if (r) {
      setOpen(false);
      await rca.reload();
      onChanged();
    }
  }

  const list = rca.data?.investigations ?? [];
  const latest = list.slice().sort((a, b) => +parseDate(b.created_at) - +parseDate(a.created_at));

  return (
    <div className="space-y-4">
      <Card
        title="AI root cause analysis"
        action={
          <Button variant="primary" size="sm" onClick={openForm} disabled={!can("OPERATOR") || run.pending} title={can("OPERATOR") ? "" : "Requires OPERATOR or ADMIN role"}>
            <Brain className="h-3.5 w-3.5" /> Run investigation
          </Button>
        }
      >
        {rca.loading ? (
          <SkeletonRows rows={5} />
        ) : rca.error ? (
          <ErrorState message={rca.error} onRetry={rca.reload} />
        ) : !latest.length ? (
          <EmptyState title="No investigation yet" hint="Automatic RCA runs when an incident is created by monitoring. You can also run one manually with the collected evidence." />
        ) : (
          <div className="space-y-6">
            <InvestigationView inv={latest[0]} />
            {latest.length > 1 && (
              <details className="text-sm">
                <summary className="cursor-pointer text-slate-400">Earlier investigations ({latest.length - 1})</summary>
                <div className="mt-4 space-y-6">
                  {latest.slice(1).map((inv) => (
                    <div key={inv.investigation_id} className="border-t border-ink-600 pt-4"><InvestigationView inv={inv} /></div>
                  ))}
                </div>
              </details>
            )}
          </div>
        )}
      </Card>

      {open && (
        <Card title="New investigation request">
          <div className="space-y-4">
            <Notice>
              The incident text and evidence below come from the backend. Review or edit them, then submit to the AI engine. Results are produced
              by the backend and saved; nothing is generated in the browser.
            </Notice>
            <Field label="Incident (max 10,000 chars)">
              <textarea className={inputCls + " h-28 font-mono text-xs"} value={incText} onChange={(e) => setIncText(e.target.value)} maxLength={10000} />
            </Field>
            <Field label="Evidence (max 50,000 chars)" hint={evidence.loading ? "Loading collected evidence…" : evidence.error ?? `${evidence.data?.total_evidence ?? 0} evidence record(s) loaded`}>
              <textarea className={inputCls + " h-56 font-mono text-xs"} value={evText} onChange={(e) => setEvText(e.target.value)} maxLength={50000} />
            </Field>
            {run.pending && (
              <Notice>AI investigation in progress… this can take up to a minute. Please keep this page open.</Notice>
            )}
            {run.error && <ErrorState message={run.error} />}
            <div className="flex justify-end gap-2">
              <Button onClick={() => setOpen(false)} disabled={run.pending}>Cancel</Button>
              <Button variant="primary" onClick={submit} loading={run.pending} disabled={!incText.trim() || !evText.trim()}>
                Start investigation
              </Button>
            </div>
          </div>
        </Card>
      )}
    </div>
  );
}
