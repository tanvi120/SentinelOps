import { get, post } from "./client";
import type { ExecutionRecordDto } from "../types/api";

export const executeApproved = (approval_id: string) =>
  post<{ message: string; execution: ExecutionRecordDto }>("/api/execution/execute", { approval_id });
export const getExecution = (id: string) =>
  get<{ execution: ExecutionRecordDto }>(`/api/execution/${encodeURIComponent(id)}`);
