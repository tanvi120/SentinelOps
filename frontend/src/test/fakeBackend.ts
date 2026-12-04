import { AxiosError, type InternalAxiosRequestConfig } from "axios";
import { http, setApiKey } from "../api/client";
import type { Role } from "../types/api";

export const KEYS: Record<string, Role> = {
  "admin-key": "ADMIN",
  "operator-key": "OPERATOR",
  "viewer-key": "VIEWER",
};

const rank: Record<Role, number> = { VIEWER: 0, OPERATOR: 1, ADMIN: 2 };

export const INCIDENT = {
  incident_id: "INC-1",
  title: "Checkout API down",
  description: "Health endpoint failing",
  severity: "HIGH",
  status: "OPEN",
  created_at: "2026-12-01T10:00:00Z",
};

const APP = {
  id: 7,
  name: "checkout",
  health_url: "http://127.0.0.1:9000/health",
  environment: "test",
  interval_seconds: 30,
  failure_threshold: 3,
  timeout_seconds: 5,
  enabled: true,
  created_at: "2026-12-01T10:00:00Z",
  updated_at: null,
};

export interface Call {
  method: string;
  url: string;
  key: string | null;
}

/**
 * Replaces the axios transport with an in-memory backend that enforces the same 401/403
 * rules as the real API, so the real login flow, role probes and API modules are exercised.
 */
export function installFakeBackend() {
  const calls: Call[] = [];
  const state = { rejectAll: false };

  http.defaults.adapter = async (config: InternalAxiosRequestConfig) => {
    const method = (config.method ?? "get").toLowerCase();
    const url = (config.url ?? "").replace(/\?.*$/, "");
    const key = (config.headers.get("X-API-Key") as string | undefined) ?? null;
    calls.push({ method, url, key });

    const reply = (status: number, data: unknown) => {
      const response = { data, status, statusText: String(status), headers: {}, config, request: {} };
      const ok = config.validateStatus ? config.validateStatus(status) : status >= 200 && status < 300;
      if (!ok) throw new AxiosError(`HTTP ${status}`, "ERR_BAD_REQUEST", config, {}, response);
      return response;
    };

    const role = key && !state.rejectAll ? KEYS[key] : undefined;
    if (!role) return reply(401, { detail: "Invalid API key" });
    const need = (min: Role) => rank[role] >= rank[min];

    // Role probes used by the frontend: role check first (403), then body validation (422).
    if (method === "post" && url === "/api/approvals/_probe_/approve")
      return need("ADMIN") ? reply(422, { detail: "validation" }) : reply(403, { detail: "forbidden" });
    if (method === "patch" && url === "/api/incidents/_probe_/status")
      return need("OPERATOR") ? reply(422, { detail: "validation" }) : reply(403, { detail: "forbidden" });

    if (method !== "get") return reply(405, { detail: "not mocked" });

    if (url === "/api/dashboard/overview")
      return reply(200, {
        total_applications: 1,
        healthy_applications: 1,
        unhealthy_or_unknown_applications: 0,
        active_incidents: 1,
        resolved_incidents: 0,
        total_incidents: 1,
      });
    if (url === "/api/dashboard/applications") return reply(200, { total: 0, applications: [] });
    if (url === "/api/dashboard/incidents")
      return reply(200, {
        total: 1,
        incidents: [{ ...INCIDENT, app_id: null, application_name: null, description: null, first_seen: null, last_seen: null, resolved_at: null }],
      });
    if (url === "/api/dashboard/health-history") return reply(200, { total: 0, history: [] });
    if (url === "/api/monitored-apps/") return reply(200, { total: 1, applications: [APP] });
    if (url === "/api/incidents/") return reply(200, { total_incidents: 1, incidents: [INCIDENT] });

    const m = url.match(/^\/api\/(incidents|rca|remediation|recovery)\/([^/]+)(?:\/(history|evidence))?$/);
    if (m) {
      const [, kind, id, sub] = m;
      if (id !== INCIDENT.incident_id) return reply(404, { detail: "Incident not found" });
      if (kind === "incidents" && !sub) return reply(200, { incident: INCIDENT });
      if (kind === "incidents" && sub === "history") return reply(200, { history: [] });
      if (kind === "incidents" && sub === "evidence") return reply(200, { total_evidence: 0, evidence: [] });
      if (kind === "rca") return reply(200, { total_investigations: 0, investigations: [] });
      if (kind === "remediation") return reply(200, { total_actions: 0, actions: [] });
      // An incident with no recovery records is a valid, empty 200 response.
      if (kind === "recovery") return reply(200, { recoveries: [] });
    }
    return reply(404, { detail: "not mocked" });
  };

  setApiKey(null);
  return { calls, state };
}