import { get } from "./client";
import type { DashboardApplication, DashboardHealthRecord, DashboardIncident, DashboardOverview } from "../types/api";

export const getOverview = () => get<DashboardOverview>("/api/dashboard/overview");
export const getDashboardApplications = () =>
  get<{ total: number; applications: DashboardApplication[] }>("/api/dashboard/applications");
export const getDashboardIncidents = () =>
  get<{ total: number; incidents: DashboardIncident[] }>("/api/dashboard/incidents");
export const getHealthHistory = (appId?: number, limit = 100) =>
  get<{ total: number; history: DashboardHealthRecord[] }>("/api/dashboard/health-history", {
    app_id: appId,
    limit,
  });
