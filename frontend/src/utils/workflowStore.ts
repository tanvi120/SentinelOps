/**
 * The backend has no endpoint that lists approvals by action or executions by approval, so the
 * IDs the backend returns are remembered in this browser (IDs only, never keys or secrets).
 * They are re-validated against the backend (GET /api/approvals/{id}, GET /api/execution/{id}) on use.
 */
const APPROVALS = "sentinelops.approvalByAction";
const EXECUTIONS = "sentinelops.executionByApproval";

function read(key: string): Record<string, string> {
  try {
    return JSON.parse(localStorage.getItem(key) || "{}") as Record<string, string>;
  } catch {
    return {};
  }
}
function write(key: string, map: Record<string, string>) {
  try {
    localStorage.setItem(key, JSON.stringify(map));
  } catch {
    /* ignore */
  }
}

export const getApprovalIdForAction = (actionId: string) => read(APPROVALS)[actionId] ?? null;
export function rememberApproval(actionId: string, approvalId: string) {
  write(APPROVALS, { ...read(APPROVALS), [actionId]: approvalId });
}
export const getExecutionIdForApproval = (approvalId: string) => read(EXECUTIONS)[approvalId] ?? null;
export function rememberExecution(approvalId: string, executionId: string) {
  write(EXECUTIONS, { ...read(EXECUTIONS), [approvalId]: executionId });
}
