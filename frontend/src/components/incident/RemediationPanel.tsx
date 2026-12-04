import { useState, type FormEvent } from "react";
import { CheckCircle2, Play, Plus, ShieldCheck, XCircle } from "lucide-react";
import { createRemediation, getRemediation } from "../../api/remediation";
import { approve, getApproval, reject, requestApproval } from "../../api/approvals";
import { executeApproved, getExecution } from "../../api/execution";
import { useAsync } from "../../hooks/useAsync";
import { useAction } from "../../hooks/useAction";
import { useAuth } from "../../auth/AuthContext";
import { Badge, Button, Card, EmptyState, ErrorState, Field, KV, Notice, Pre, SkeletonRows, StatusBadge, inputCls } from "../ui";
import { fmtDate } from "../../utils/format";
import { getApprovalIdForAction, getExecutionIdForApproval, rememberApproval, rememberExecution } from "../../utils/workflowStore";
import type { Incident, RemediationAction, RemediationActionType } from "../../types/api";

export function ExecutionView({ executionId }: { executionId: string }) {
  const ex = useAsync(() => getExecution(executionId), [executionId], 4000);
  if (ex.loading) return <SkeletonRows rows={2} />;
  if (ex.error) return <ErrorState message={ex.error} onRetry={ex.reload} />;
  const e = ex.data!.execution;
  const output = e.execution_output;
  return (
    <div className="space-y-3 rounded-md border border-ink-600 p-3">
      <div className="flex flex-wrap items-center gap-2">
        <h4 className="text-sm font-semibold text-slate-100">Execution {e.execution_id}</h4>
        <StatusBadge status={e.status} />
      </div>
      <dl className="grid gap-3 sm:grid-cols-4">
        <KV label="Approval">{e.approval_id}</KV>
        <KV label="Action">{e.action_id}</KV>
        <KV label="Started">{fmtDate(e.started_at)}</KV>
        <KV label="Completed">{fmtDate(e.completed_at)}</KV>
      </dl>
      {e.status === "RUNNING" && <Notice>Execution in progress…</Notice>}
      {e.status === "FAILED" && <ErrorState message={`Execution failed${e.error_details ? `: ${e.error_details}` : "."}`} />}
      {e.error_details && e.status !== "FAILED" && <ErrorState message={e.error_details} />}
      {output !== null && output !== undefined && (
        <div>
          <div className="mb-1 text-xs uppercase tracking-wide text-slate-500">Output</div>
          <Pre>{typeof output === "string" ? output : JSON.stringify(output, null, 2)}</Pre>
        </div>
      )}
    </div>
  );
}

function ApprovalSection({ incident, action, onChanged }: { incident: Incident; action: RemediationAction; onChanged: () => void }) {
  const { can } = useAuth();
  const [approvalId, setApprovalId] = useState<string | null>(() => getApprovalIdForAction(action.action_id));
  const [executionId, setExecutionId] = useState<string | null>(() => {
    const a = getApprovalIdForAction(action.action_id);
    return a ? getExecutionIdForApproval(a) : null;
  });
  const [comments, setComments] = useState("");
  const approval = useAsync(async () => (approvalId ? (await getApproval(approvalId)).approval : null), [approvalId, action.status], 8000);

  const request = useAction(() => requestApproval(incident.incident_id, action.action_id));
  const decide = useAction((kind: "approve" | "reject") => (kind === "approve" ? approve : reject)(approvalId!, comments.trim()));
  const exec = useAction(() => executeApproved(approvalId!));

  const a = approval.data;

  async function doRequest() {
    const r = await request.run();
    if (r) {
      rememberApproval(action.action_id, r.approval.approval_id);
      setApprovalId(r.approval.approval_id);
      onChanged();
    }
  }
  async function doDecide(kind: "approve" | "reject") {
    const r = await decide.run(kind);
    if (r) {
      setComments("");
      await approval.reload();
      onChanged();
    }
  }
  async function doExecute() {
    const r = await exec.run();
    if (r) {
      rememberExecution(approvalId!, r.execution.execution_id);
      setExecutionId(r.execution.execution_id);
      onChanged();
    }
  }

  return (
    <div className="space-y-3 border-t border-ink-600 pt-3">
      <h4 className="flex items-center gap-1.5 text-xs uppercase tracking-wide text-slate-500"><ShieldCheck className="h-3.5 w-3.5" /> Human approval</h4>

      {!approvalId && (
        <div className="space-y-2">
          {action.status === "PROPOSED" ? (
            <>
              <p className="text-sm text-slate-400">No approval requested from this browser yet.</p>
              <Button variant="primary" size="sm" onClick={doRequest} loading={request.pending} disabled={!can("OPERATOR")} title={can("OPERATOR") ? "" : "Requires OPERATOR or ADMIN role"}>
                Request approval
              </Button>
            </>
          ) : (
            <Notice tone="amber">
              This action is {action.status}, but the approval ID is not known to this browser. The backend has no endpoint to list approvals by
              action; paste the approval ID below to continue.
              <LinkApproval onLink={(id) => { rememberApproval(action.action_id, id); setApprovalId(id); }} />
            </Notice>
          )}
          {request.error && <ErrorState message={request.error} />}
        </div>
      )}

      {approvalId && approval.loading && <SkeletonRows rows={2} />}
      {approvalId && approval.error && <ErrorState message={approval.error} onRetry={approval.reload} />}

      {a && (
        <div className="space-y-3">
          <div className="flex flex-wrap items-center gap-2">
            <span className="font-mono text-xs text-slate-400">{a.approval_id}</span>
            <StatusBadge status={a.status} />
          </div>
          <dl className="grid gap-3 sm:grid-cols-4">
            <KV label="Requested by">{a.requested_by}</KV>
            <KV label="Requested">{fmtDate(a.requested_at)}</KV>
            <KV label="Decided by">{a.decided_by ?? "—"}</KV>
            <KV label="Decided">{fmtDate(a.decided_at)}</KV>
          </dl>
          {a.comments && <KV label="Decision comments">{a.comments}</KV>}

          {a.status === "PENDING" && (
            <div className="space-y-2 rounded-md border border-amber-500/30 bg-amber-500/5 p-3">
              <p className="text-sm text-amber-200">Waiting for an administrator decision.</p>
              {can("ADMIN") ? (
                <>
                  <Field label="Comments (optional, max 2000)">
                    <textarea className={inputCls + " h-16"} maxLength={2000} value={comments} onChange={(e) => setComments(e.target.value)} />
                  </Field>
                  <div className="flex gap-2">
                    <Button variant="primary" size="sm" onClick={() => doDecide("approve")} loading={decide.pending}><CheckCircle2 className="h-3.5 w-3.5" /> Approve</Button>
                    <Button variant="danger" size="sm" onClick={() => doDecide("reject")} disabled={decide.pending}><XCircle className="h-3.5 w-3.5" /> Reject</Button>
                  </div>
                </>
              ) : (
                <p className="text-xs text-slate-400">Only ADMIN keys can approve or reject. Your role does not permit it.</p>
              )}
              {decide.error && <ErrorState message={decide.error} />}
            </div>
          )}

          {a.status === "APPROVED" && !executionId && (
            <div className="space-y-2">
              <Notice tone="green">Approved. The backend will execute the allow-listed action only for this approval.</Notice>
              <Button variant="primary" size="sm" onClick={doExecute} loading={exec.pending} disabled={!can("ADMIN")} title={can("ADMIN") ? "" : "Requires ADMIN role"}>
                <Play className="h-3.5 w-3.5" /> Execute approved action
              </Button>
              {exec.error && <ErrorState message={exec.error} />}
            </div>
          )}
          {a.status === "REJECTED" && <Notice tone="amber">This action was rejected and cannot be executed.</Notice>}
        </div>
      )}

      {executionId && <ExecutionView executionId={executionId} />}
    </div>
  );
}

function LinkApproval({ onLink }: { onLink: (id: string) => void }) {
  const [v, setV] = useState("");
  return (
    <div className="mt-2 flex gap-2">
      <input className={inputCls} placeholder="APR-XXXXXXXX" value={v} onChange={(e) => setV(e.target.value)} />
      <Button size="sm" disabled={!v.trim()} onClick={() => onLink(v.trim())}>Link</Button>
    </div>
  );
}

function ActionCard({ incident, action, onChanged }: { incident: Incident; action: RemediationAction; onChanged: () => void }) {
  return (
    <div className="space-y-4 rounded-md border border-ink-600 p-4">
      <div className="flex flex-wrap items-center gap-2">
        <h3 className="text-sm font-semibold text-slate-100">{action.action_type.replace(/_/g, " ")}</h3>
        <span className="font-mono text-xs text-slate-500">{action.action_id}</span>
        <StatusBadge status={action.status} />
        <Badge tone={action.risk_level === "LOW" ? "green" : action.risk_level === "MEDIUM" ? "amber" : "red"}>Risk: {action.risk_level}</Badge>
        {action.requires_approval && <Badge tone="blue">Approval required</Badge>}
      </div>
      <dl className="grid gap-4 sm:grid-cols-2">
        <KV label="Description">{action.description}</KV>
        <KV label="Expected outcome">{action.expected_outcome}</KV>
        <KV label="Prerequisites">{action.prerequisites}</KV>
        <KV label="Rollback instructions">{action.rollback_instructions}</KV>
      </dl>
      <p className="text-xs text-slate-500">Created {fmtDate(action.created_at)}</p>
      <ApprovalSection incident={incident} action={action} onChanged={onChanged} />
    </div>
  );
}

export default function RemediationPanel({
  incident,
  latestRootCause,
  onChanged,
}: {
  incident: Incident;
  latestRootCause: string | null;
  onChanged: () => void;
}) {
  const { can } = useAuth();
  const actions = useAsync(() => getRemediation(incident.incident_id), [incident.incident_id], 10000);
  const [open, setOpen] = useState(false);
  const emptyForm = { root_cause: "", description: "", expected_outcome: "", prerequisites: "", rollback_instructions: "" };
  const [f, setF] = useState(emptyForm);
  const [actionType, setActionType] = useState<RemediationActionType>("MEMORY_DIAGNOSTICS");
  const create = useAction(createRemediation);

  function chooseType(t: RemediationActionType) {
    setActionType(t);
    if (t === "RESET_DEMO_APP") {
      // Convenience template only; every field stays editable and the backend re-validates the target.
      setF((p) => ({
        ...p,
        description: p.description || "Ask the dedicated demo application to clear its simulated failure (single fixed POST /api/recovery on the allow-listed demo host:port). No shell commands are run.",
        expected_outcome: p.expected_outcome || "The demo application's /health returns HTTP 200 again. Recovery is then confirmed by a fresh server-side health check, not by this action's own response.",
        prerequisites: p.prerequisites || "Incident is linked to the demo application on the backend's remediation allow-list; administrator approval granted.",
        rollback_instructions: p.rollback_instructions || "Re-inject the failure via the demo application's failure-simulation endpoint if the previous state must be restored. The action changes only the demo application's in-memory flags.",
      }));
    }
  }

  function openForm() {
    setF((p) => ({ ...p, root_cause: latestRootCause ?? p.root_cause }));
    setOpen(true);
  }
  async function submit(e: FormEvent) {
    e.preventDefault();
    const r = await create.run({ incident_id: incident.incident_id, action_type: actionType, ...f });
    if (r) {
      setOpen(false);
      setF(emptyForm);
      setActionType("MEMORY_DIAGNOSTICS");
      await actions.reload();
      onChanged();
    }
  }
  const set = (k: keyof typeof f) => (e: React.ChangeEvent<HTMLTextAreaElement>) => setF((p) => ({ ...p, [k]: e.target.value }));
  const valid = f.root_cause.trim() && f.description.trim() && f.expected_outcome.trim() && f.prerequisites.trim() && f.rollback_instructions.trim();

  return (
    <div className="space-y-4">
      <Card
        title="Remediation & approval"
        action={
          <Button variant="primary" size="sm" onClick={openForm} disabled={!can("OPERATOR")} title={can("OPERATOR") ? "" : "Requires OPERATOR or ADMIN role"}>
            <Plus className="h-3.5 w-3.5" /> Propose remediation
          </Button>
        }
      >
        <div className="space-y-4">
          <Notice>
            The backend only accepts allow-listed action types, and every one requires administrator approval before execution:{" "}
            <b>MEMORY_DIAGNOSTICS</b> (read-only diagnostics, risk LOW) and <b>RESET_DEMO_APP</b> (clears the failure simulation on the dedicated
            demo application only, risk MEDIUM). No arbitrary commands are ever run.
          </Notice>
          {actions.loading ? (
            <SkeletonRows rows={3} />
          ) : actions.error ? (
            <ErrorState message={actions.error} onRetry={actions.reload} />
          ) : !actions.data?.actions.length ? (
            <EmptyState title="No remediation actions" hint="Propose a remediation based on the investigation to start the approval workflow." />
          ) : (
            actions.data.actions.map((a) => <ActionCard key={a.action_id} incident={incident} action={a} onChanged={() => { void actions.reload(); onChanged(); }} />)
          )}
        </div>
      </Card>

      {open && (
        <Card title="Propose remediation action">
          <form onSubmit={submit} className="space-y-4">
            <Field label="Action type" hint="Allow-listed actions only. RESET_DEMO_APP is accepted only for the demo application.">
              <select className={inputCls} value={actionType} onChange={(e) => chooseType(e.target.value as RemediationActionType)}>
                <option value="MEMORY_DIAGNOSTICS">MEMORY_DIAGNOSTICS - read-only diagnostics</option>
                <option value="RESET_DEMO_APP">RESET_DEMO_APP - reset the demo application's simulated failure</option>
              </select>
            </Field>
            <Field label="Root cause (from investigation)" hint={latestRootCause ? "Pre-filled from the latest AI investigation; editable." : "No investigation available; describe the suspected root cause."}>
              <textarea className={inputCls + " h-20"} maxLength={5000} value={f.root_cause} onChange={set("root_cause")} />
            </Field>
            <Field label="Description"><textarea className={inputCls + " h-20"} maxLength={5000} value={f.description} onChange={set("description")} /></Field>
            <Field label="Expected outcome"><textarea className={inputCls + " h-16"} maxLength={2000} value={f.expected_outcome} onChange={set("expected_outcome")} /></Field>
            <Field label="Prerequisites"><textarea className={inputCls + " h-16"} maxLength={2000} value={f.prerequisites} onChange={set("prerequisites")} /></Field>
            <Field label="Rollback instructions"><textarea className={inputCls + " h-16"} maxLength={2000} value={f.rollback_instructions} onChange={set("rollback_instructions")} /></Field>
            {create.error && <ErrorState message={create.error} />}
            <div className="flex justify-end gap-2">
              <Button type="button" onClick={() => setOpen(false)} disabled={create.pending}>Cancel</Button>
              <Button type="submit" variant="primary" loading={create.pending} disabled={!valid}>Create proposal</Button>
            </div>
          </form>
        </Card>
      )}
    </div>
  );
}
