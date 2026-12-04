import { get, post } from "./client";
import type { RecoveryInput, RecoveryRecordDto } from "../types/api";

export const verifyRecovery = (body: RecoveryInput) =>
  post<{ message: string; recovery: RecoveryRecordDto & { incident_id: string } }>("/api/recovery/verify", body);

// An incident with no recovery records yet returns 200 with an empty list. A 404 now means the
// incident itself does not exist, which is a real error and is surfaced as one.
export async function getRecoveries(incidentId: string): Promise<RecoveryRecordDto[]> {
  const r = await get<{ recoveries: RecoveryRecordDto[] }>(`/api/recovery/${encodeURIComponent(incidentId)}`);
  return r.recoveries;
}
