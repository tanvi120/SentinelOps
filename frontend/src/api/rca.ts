import { get, post } from "./client";
import type { Investigation, RCARequest } from "../types/api";

// AI investigations can take a while; allow up to 2 minutes.
export const investigate = (body: RCARequest) =>
  post<{ message: string; incident_id: string; investigation_id: number; data: Record<string, unknown> }>(
    "/api/rca/investigate",
    body,
    120000,
  );
export const getInvestigations = (incidentId: string) =>
  get<{ total_investigations: number; investigations: Investigation[] }>(
    `/api/rca/${encodeURIComponent(incidentId)}`,
  );
