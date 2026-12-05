import { http } from "./client";
import type { Role } from "../types/api";

/**
 * The backend has no "whoami" endpoint. Role detection uses authorization probes that the backend
 * rejects BEFORE any side effect: role checks (403) run first, and an empty body then fails request
 * validation (422). Nothing is created or modified.
 */
async function probe(method: "post" | "patch", url: string): Promise<number> {
  const r = await http.request({ method, url, data: {}, validateStatus: () => true });
  return r.status;
}

export async function validateKey(): Promise<void> {
  const r = await http.get("/api/dashboard/overview", { validateStatus: () => true });
  if (r.status === 401) throw new Error("Invalid API key.");
  if (r.status === 403) throw new Error("This API key has no access.");
  if (r.status >= 400) throw new Error(`Backend error (HTTP ${r.status}).`);
}

export async function detectRole(): Promise<Role> {
  const adminProbe = await probe("post", "/api/approvals/_probe_/approve");
  if (adminProbe !== 403 && adminProbe !== 401) return "ADMIN";
  const opProbe = await probe("patch", "/api/incidents/_probe_/status");
  if (opProbe !== 403 && opProbe !== 401) return "OPERATOR";
  return "VIEWER";
}
