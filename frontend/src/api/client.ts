import axios, { AxiosError } from "axios";

export const API_BASE_URL: string =
  (import.meta.env.VITE_API_BASE_URL as string | undefined)?.replace(/\/+$/, "") || "http://127.0.0.1:8000";

const KEY_STORAGE = "sentinelops.apiKey";

// The API key lives in sessionStorage only: it is cleared when the tab closes.
let apiKey: string | null = null;
try {
  apiKey = sessionStorage.getItem(KEY_STORAGE);
} catch {
  apiKey = null;
}

let onUnauthorized: (() => void) | null = null;
export function setUnauthorizedHandler(fn: (() => void) | null) {
  onUnauthorized = fn;
}

export function setApiKey(key: string | null) {
  apiKey = key;
  try {
    if (key) sessionStorage.setItem(KEY_STORAGE, key);
    else sessionStorage.removeItem(KEY_STORAGE);
  } catch {
    /* storage unavailable: key stays in memory only */
  }
}
export const getApiKey = () => apiKey;

export const http = axios.create({ baseURL: API_BASE_URL, timeout: 20000 });

http.interceptors.request.use((config) => {
  if (apiKey) config.headers.set("X-API-Key", apiKey);
  return config;
});

export class ApiError extends Error {
  status: number | null;
  constructor(message: string, status: number | null) {
    super(message);
    this.status = status;
  }
}

function describeDetail(detail: unknown): string | null {
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    // FastAPI / Pydantic validation errors
    return detail
      .map((d) => {
        const loc = Array.isArray(d?.loc) ? d.loc.filter((p: unknown) => p !== "body").join(".") : "";
        return loc ? `${loc}: ${d?.msg}` : String(d?.msg ?? "invalid value");
      })
      .join("; ");
  }
  return null;
}

http.interceptors.response.use(
  (r) => r,
  (error: AxiosError<{ detail?: unknown }>) => {
    const status = error.response?.status ?? null;
    let message: string;
    if (!error.response) {
      message =
        error.code === "ECONNABORTED"
          ? "The request timed out."
          : `Cannot reach the SentinelOps API at ${API_BASE_URL}. Is the backend running?`;
    } else if (status === 401) {
      message = "Authentication failed: the API key is missing or invalid.";
      if (apiKey && onUnauthorized) onUnauthorized();
    } else if (status === 403) {
      message = "Forbidden: your role is not permitted to perform this action.";
    } else {
      message = describeDetail(error.response.data?.detail) ?? `Request failed (HTTP ${status}).`;
    }
    return Promise.reject(new ApiError(message, status));
  },
);

export const errorMessage = (e: unknown): string => (e instanceof Error ? e.message : "Unexpected error");

export async function get<T>(url: string, params?: Record<string, unknown>): Promise<T> {
  return (await http.get<T>(url, { params })).data;
}
export async function post<T>(url: string, body?: unknown, timeout?: number): Promise<T> {
  return (await http.post<T>(url, body, timeout ? { timeout } : undefined)).data;
}
export async function patch<T>(url: string, body?: unknown): Promise<T> {
  return (await http.patch<T>(url, body)).data;
}
export async function del<T>(url: string): Promise<T> {
  return (await http.delete<T>(url)).data;
}
