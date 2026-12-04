import { get, patch } from "./client";
import type { Incident, IncidentEvidence, IncidentHistoryEvent, IncidentStatus } from "../types/api";

const enc = encodeURIComponent;

export const listIncidents = () => get<{ total_incidents: number; incidents: Incident[] }>("/api/incidents/");
export const getIncident = (id: string) => get<{ incident: Incident }>(`/api/incidents/${enc(id)}`);
export const updateIncidentStatus = (id: string, status: IncidentStatus) =>
  patch<{ message: string; incident: { incident_id: string; previous_status: string; new_status: string } }>(
    `/api/incidents/${enc(id)}/status`,
    { status },
  );
export const getIncidentHistory = (id: string) =>
  get<{ history: IncidentHistoryEvent[] }>(`/api/incidents/${enc(id)}/history`);
export const getIncidentEvidence = (id: string) =>
  get<{ total_evidence: number; evidence: IncidentEvidence[] }>(`/api/incidents/${enc(id)}/evidence`);
