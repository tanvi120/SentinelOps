import { del, get, patch, post } from "./client";
import type { HealthRecord, ManualHealthResult, MonitoredApp, MonitoredAppInput } from "../types/api";

export const listApps = () => get<{ total: number; applications: MonitoredApp[] }>("/api/monitored-apps/");
export const getApp = (id: number) => get<MonitoredApp>(`/api/monitored-apps/${id}`);
export const createApp = (body: MonitoredAppInput) =>
  post<{ message: string; data: MonitoredApp }>("/api/monitored-apps/", body);
export const updateApp = (id: number, body: Partial<MonitoredAppInput>) =>
  patch<{ message: string; data: MonitoredApp }>(`/api/monitored-apps/${id}`, body);
export const deleteApp = (id: number) => del<{ message: string; app_id: number }>(`/api/monitored-apps/${id}`);
export const checkAppHealth = (id: number) => get<ManualHealthResult>(`/api/monitored-apps/${id}/health`);
export const getAppHistory = (id: number) =>
  get<{ application: string; app_id: number; total_records: number; history: HealthRecord[] }>(
    `/api/monitored-apps/${id}/history`,
  );
