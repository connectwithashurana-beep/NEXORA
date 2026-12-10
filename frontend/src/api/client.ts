import axios, { AxiosError, InternalAxiosRequestConfig } from "axios";
import { tokens } from "./tokens";
import type { TokenPair } from "./types";

export const api = axios.create({ baseURL: "/api/v1", headers: { "Content-Type": "application/json" } });
const bare = axios.create({ baseURL: "/api/v1", headers: { "Content-Type": "application/json" } });

let onSessionExpired: () => void = () => {};
export const setSessionExpiredHandler = (fn: () => void) => { onSessionExpired = fn; };

// Single-flight refresh: concurrent 401s (and React StrictMode's double effects) share ONE request.
// Refresh tokens rotate, so a second parallel refresh with the same token would be rejected.
let inflight: Promise<string> | null = null;
export function refreshAccess(): Promise<string> {
  if (inflight) return inflight;
  const refresh = tokens.refresh;
  if (!refresh) return Promise.reject(new Error("no refresh token"));
  inflight = bare
    .post<TokenPair>("/auth/token/refresh/", { refresh })
    .then((r) => { tokens.set(r.data); return r.data.access; })
    .finally(() => { inflight = null; });
  return inflight;
}

api.interceptors.request.use((config) => {
  if (tokens.access) config.headers.Authorization = `Bearer ${tokens.access}`;
  return config;
});

type Retriable = InternalAxiosRequestConfig & { _retried?: boolean };

api.interceptors.response.use(
  (r) => r,
  async (error: AxiosError) => {
    const original = error.config as Retriable | undefined;
    const isAuthCall = original?.url?.includes("/auth/login") || original?.url?.includes("/auth/token/refresh");
    if (error.response?.status === 401 && original && !original._retried && !isAuthCall && tokens.refresh) {
      original._retried = true;
      try {
        const access = await refreshAccess();
        original.headers.Authorization = `Bearer ${access}`;
        return api(original);
      } catch {
        tokens.clear();
        onSessionExpired();
      }
    } else if (error.response?.status === 401 && !isAuthCall) {
      tokens.clear();
      onSessionExpired();
    }
    return Promise.reject(error);
  },
);

/** Human-readable message from any API error (DRF shapes: {detail}, {field: [msgs]}, [msgs]). */
export function errorMessage(err: unknown, fallback = "Something went wrong. Please try again."): string {
  const e = err as AxiosError<any>;
  if (!e?.response) return "Cannot reach the server. Check your connection and try again.";
  if (e.response.status === 429) return "Too many attempts. Please wait a moment and try again.";
  const d = e.response.data;
  if (e.response.status >= 500) {
    // Only our explicit 503 (e.g. SMTP delivery failed) is safe to show.
    // Never surface 500 details, which can contain internal traces.
    if (e.response.status === 503 && typeof d?.detail === "string" && d.detail) return d.detail;
    return "The server hit an unexpected error. Please try again.";
  }
  if (typeof d?.detail === "string") return d.detail;
  if (Array.isArray(d) && typeof d[0] === "string") return d[0];
  if (d && typeof d === "object") {
    const first = Object.values(d).flat()[0];
    if (typeof first === "string") return first;
  }
  return fallback;
}
export const errorCode = (err: unknown): string | undefined => (err as AxiosError<any>)?.response?.data?.code;

/** Map DRF field errors onto react-hook-form fields; returns true if any were mapped. */
export function applyFieldErrors(err: unknown, setError: (name: any, e: { message: string }) => void, known: string[]): boolean {
  const d = (err as AxiosError<any>)?.response?.data;
  if (!d || typeof d !== "object" || Array.isArray(d)) return false;
  let mapped = false;
  for (const [field, msgs] of Object.entries(d)) {
    const msg = Array.isArray(msgs) ? String(msgs[0]) : typeof msgs === "string" ? msgs : null;
    if (msg && known.includes(field)) { setError(field, { message: msg }); mapped = true; }
  }
  return mapped;
}
