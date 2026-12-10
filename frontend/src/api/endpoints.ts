import { api } from "./client";
import type {
  AuditEntry, Company, LoginResponse, Me, Paginated, PlatformCompany, PlatformOverview, Role, RoleOption, TokenPair, UserRecord, UserSummary,
} from "./types";

export const authApi = {
  registerCompany: (b: { company_name: string; first_name: string; last_name: string; email: string; phone?: string; password: string }) =>
    api.post<{ detail: string }>("/auth/register-company/", b).then((r) => r.data),
  login: (b: { email: string; password: string }) => api.post<LoginResponse>("/auth/login/", b).then((r) => r.data),
  logout: (refresh: string) => api.post("/auth/logout/", { refresh }),
  logoutAll: () => api.post("/auth/logout-all/"),
  verifyEmail: (token: string) => api.post<{ detail: string }>("/auth/verify-email/", { token }).then((r) => r.data),
  resendVerification: (email: string) => api.post<{ detail: string }>("/auth/resend-verification/", { email }).then((r) => r.data),
  requestReset: (email: string) => api.post<{ detail: string }>("/auth/password-reset/", { email }).then((r) => r.data),
  confirmReset: (b: { uid: string; token: string; new_password: string }) =>
    api.post<{ detail: string }>("/auth/password-reset/confirm/", b).then((r) => r.data),
  changePassword: (b: { old_password: string; new_password: string }) => api.post<TokenPair>("/auth/change-password/", b).then((r) => r.data),
  me: () => api.get<Me>("/auth/me/").then((r) => r.data),
  updateMe: (b: { first_name?: string; last_name?: string; phone?: string }) => api.patch<Me>("/auth/me/", b).then((r) => r.data),
};

export interface UserQuery { page: number; search?: string; role?: string; is_active?: string }
export const usersApi = {
  list: (q: UserQuery) => api.get<Paginated<UserRecord>>("/users/", { params: { ...q, page_size: 10 } }).then((r) => r.data),
  summary: () => api.get<UserSummary>("/users/summary/").then((r) => r.data),
  assignableRoles: () => api.get<RoleOption[]>("/users/assignable-roles/").then((r) => r.data),
  invite: (b: { email: string; first_name: string; last_name: string; phone?: string; role: Role }) =>
    api.post<UserRecord>("/users/", b).then((r) => r.data),
  update: (id: string, b: { first_name?: string; last_name?: string; phone?: string }) => api.patch<UserRecord>(`/users/${id}/`, b).then((r) => r.data),
  changeRole: (id: string, role: Role) => api.post<UserRecord>(`/users/${id}/change-role/`, { role }).then((r) => r.data),
  deactivate: (id: string) => api.post<UserRecord>(`/users/${id}/deactivate/`).then((r) => r.data),
  activate: (id: string) => api.post<UserRecord>(`/users/${id}/activate/`).then((r) => r.data),
  resendInvitation: (id: string) => api.post<UserRecord>(`/users/${id}/resend-invitation/`).then((r) => r.data),
};

export const companyApi = {
  get: () => api.get<Company>("/company/").then((r) => r.data),
  update: (b: Partial<Pick<Company, "name" | "email" | "phone" | "address" | "currency" | "timezone" | "primary_color">>) =>
    api.patch<Company>("/company/", b).then((r) => r.data),
};

export const auditApi = {
  list: (q: { page: number; search?: string; action_prefix?: string }) =>
    api.get<Paginated<AuditEntry>>("/audit-logs/", { params: { ...q, page_size: 15 } }).then((r) => r.data),
};

export const platformApi = {
  overview: () => api.get<PlatformOverview>("/platform/overview/").then((r) => r.data),
  companies: (q: { page: number; search?: string; status?: string }) =>
    api.get<Paginated<PlatformCompany>>("/platform/companies/", { params: { ...q, page_size: 10 } }).then((r) => r.data),
  suspend: (id: string, reason: string) => api.post<PlatformCompany>(`/platform/companies/${id}/suspend/`, { reason }).then((r) => r.data),
  activate: (id: string) => api.post<PlatformCompany>(`/platform/companies/${id}/activate/`).then((r) => r.data),
};
