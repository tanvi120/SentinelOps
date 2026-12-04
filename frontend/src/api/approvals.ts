import { get, post } from "./client";
import type { Approval } from "../types/api";

const enc = encodeURIComponent;

export const requestApproval = (incident_id: string, action_id: string) =>
  post<{ message: string; approval: Approval }>("/api/approvals/request", { incident_id, action_id });
export const getApproval = (id: string) => get<{ approval: Approval }>(`/api/approvals/${enc(id)}`);
export const approve = (id: string, comments?: string) =>
  post<{ message: string; approval: Approval }>(`/api/approvals/${enc(id)}/approve`, {
    decision: "APPROVED",
    comments: comments || null,
  });
export const reject = (id: string, comments?: string) =>
  post<{ message: string; approval: Approval }>(`/api/approvals/${enc(id)}/reject`, {
    decision: "REJECTED",
    comments: comments || null,
  });
