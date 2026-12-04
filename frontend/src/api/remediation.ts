import { get, post } from "./client";
import type { RemediationAction, RemediationInput } from "../types/api";

export const createRemediation = (body: RemediationInput) =>
  post<{ message: string; action: { action_id: string; status: string } }>("/api/remediation/create", body);
export const getRemediation = (incidentId: string) =>
  get<{ total_actions: number; actions: RemediationAction[] }>(`/api/remediation/${encodeURIComponent(incidentId)}`);
