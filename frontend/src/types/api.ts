// Types mirror the actual FastAPI response shapes in app/api/*.py and schemas/*.py.

export type Role = "ADMIN" | "OPERATOR" | "VIEWER";

export type Severity = "LOW" | "MEDIUM" | "HIGH" | "CRITICAL";
export const SEVERITIES: Severity[] = ["LOW", "MEDIUM", "HIGH", "CRITICAL"];

export type IncidentStatus =
  | "OPEN"
  | "INVESTIGATING"
  | "PENDING_APPROVAL"
  | "REMEDIATING"
  | "VERIFYING"
  | "RESOLVED"
  | "FAILED";
export const INCIDENT_STATUSES: IncidentStatus[] = [
  "OPEN",
  "INVESTIGATING",
  "PENDING_APPROVAL",
  "REMEDIATING",
  "VERIFYING",
  "RESOLVED",
  "FAILED",
];

// ---- Dashboard ----
export interface DashboardOverview {
  total_applications: number;
  healthy_applications: number;
  unhealthy_or_unknown_applications: number;
  active_incidents: number;
  resolved_incidents: number;
  total_incidents: number;
}

export type HealthStatus = "healthy" | "unhealthy" | "unknown" | string;

export interface DashboardApplication {
  app_id: number;
  name: string;
  environment: string;
  health_url: string;
  enabled: boolean;
  health_status: HealthStatus;
  last_checked_at: string | null;
  last_http_status_code: number | null;
  last_response_time_ms: number | null;
  last_error: string | null;
  average_response_time_ms: number | null;
  total_errors: number;
}

export interface DashboardIncident {
  incident_id: string;
  app_id: number | null;
  application_name: string | null;
  title: string;
  description: string | null;
  severity: Severity;
  status: IncidentStatus;
  first_seen: string | null;
  last_seen: string | null;
  created_at: string;
  resolved_at: string | null;
}

export interface HealthRecord {
  id: number;
  status: HealthStatus;
  http_status_code: number | null;
  response_time_ms: number | null;
  error: string | null;
  checked_at: string;
}
export interface DashboardHealthRecord extends HealthRecord {
  app_id: number;
  application_name: string | null;
}

// ---- Monitored apps ----
export interface MonitoredApp {
  id: number;
  name: string;
  health_url: string;
  environment: string;
  interval_seconds: number;
  failure_threshold: number;
  timeout_seconds: number;
  enabled: boolean;
  created_at: string;
  updated_at: string | null;
}
export interface MonitoredAppInput {
  name: string;
  health_url: string;
  environment: string;
  interval_seconds: number;
  failure_threshold: number;
  timeout_seconds: number;
  enabled: boolean;
}
export interface ManualHealthResult {
  application: string;
  app_id: number;
  health: {
    status: HealthStatus;
    http_status_code: number | null;
    response_time_ms: number | null;
    error: string | null;
    checked_at: string;
  };
}

// ---- Incidents ----
export interface Incident {
  incident_id: string;
  title: string;
  description: string | null;
  severity: Severity;
  status: IncidentStatus;
  created_at: string;
}
export interface IncidentHistoryEvent {
  previous_status: string | null;
  new_status: string | null;
  event_type: string;
  description: string | null;
  performed_by: string | null;
  created_at: string;
}
export interface IncidentEvidence {
  id: number;
  evidence_type: string;
  evidence_data: string | null;
  cpu_usage: number | null;
  ram_usage: number | null;
  disk_usage: number | null;
  source: string;
  collected_at: string;
}

// ---- RCA ----
export interface Investigation {
  investigation_id: number;
  summary: string;
  failure_category: string;
  probable_root_cause: string;
  confirmed_evidence: string[];
  possible_causes: string[];
  confidence: number;
  recommendations: string[];
  missing_information: string[];
  status: string;
  created_at: string;
}
export interface RCARequest {
  incident_id: string;
  incident: string;
  evidence: string;
}

// ---- Remediation / approvals / execution / recovery ----
export interface RemediationAction {
  action_id: string;
  action_type: string;
  description: string;
  expected_outcome: string;
  risk_level: string;
  prerequisites: string;
  rollback_instructions: string;
  requires_approval: boolean;
  status: string; // PROPOSED | APPROVED | REJECTED ...
  created_at: string;
}
export type RemediationActionType = "MEMORY_DIAGNOSTICS" | "RESET_DEMO_APP";
export interface RemediationInput {
  incident_id: string;
  action_type: RemediationActionType;
  root_cause: string;
  description: string;
  expected_outcome: string;
  prerequisites: string;
  rollback_instructions: string;
}
export interface Approval {
  approval_id: string;
  incident_id: string;
  action_id: string;
  status: "PENDING" | "APPROVED" | "REJECTED" | string;
  requested_by: string;
  decided_by?: string | null;
  comments?: string | null;
  requested_at: string;
  decided_at?: string | null;
}
export interface ExecutionRecordDto {
  execution_id: string;
  incident_id: string;
  action_id: string;
  approval_id: string;
  status: "RUNNING" | "SUCCESS" | "FAILED" | string;
  execution_output: unknown;
  error_details?: string | null;
  started_at: string | null;
  completed_at: string | null;
}
export interface RecoveryRecordDto {
  recovery_id: string;
  execution_id: string | null;
  status: "VERIFIED" | "FAILED" | string;
  before_cpu_usage: number | null;
  after_cpu_usage: number | null;
  before_ram_usage: number | null;
  after_ram_usage: number | null;
  before_disk_usage: number | null;
  after_disk_usage: number | null;
  application_healthy: string | null;
  verification_details: string | null;
  verified_at: string | null;
}
export interface Metrics {
  cpu_usage: number;
  ram_usage: number;
  disk_usage: number;
}
export interface RecoveryInput {
  incident_id: string;
  execution_id: string;
  /** Free text only. Stored and labelled as manual; the server never treats it as proof. */
  manual_observation?: string;
}
