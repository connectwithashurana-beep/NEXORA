export type Role =
  | "super_admin" | "owner" | "admin" | "hr_manager" | "finance_manager"
  | "sales_manager" | "inventory_manager" | "project_manager" | "employee";

export interface CompanySummary {
  id: string; name: string; slug: string; currency: string; timezone: string; primary_color: string; status: "active" | "suspended";
}
export interface Me {
  id: string; email: string; first_name: string; last_name: string; full_name: string; phone: string;
  role: Role; role_display: string; permissions: string[]; is_email_verified: boolean;
  company: CompanySummary | null; last_login: string | null; created_at: string;
}
export interface Company extends CompanySummary {
  email: string; phone: string; address: string; user_count: number; created_at: string; updated_at: string;
}
export interface Paginated<T> { count: number; next: string | null; previous: string | null; results: T[] }
export interface UserRecord {
  id: string; email: string; first_name: string; last_name: string; full_name: string; phone: string;
  role: Role; role_display: string; is_active: boolean; is_email_verified: boolean; invitation_pending: boolean;
  last_login: string | null; created_at: string;
}
export interface RoleOption { value: Role; label: string }
export interface AuditEntry {
  id: string; company: string | null; actor: string | null; actor_email: string; action: string;
  target_type: string; target_id: string; target_repr: string; metadata: Record<string, unknown>;
  ip_address: string | null; created_at: string;
}
export interface PlatformCompany {
  id: string; name: string; slug: string; email: string; currency: string; status: "active" | "suspended";
  suspended_at: string | null; suspension_reason: string; user_count: number; created_at: string;
}
export interface PlatformOverview {
  companies_total: number; companies_active: number; companies_suspended: number; companies_new_30d: number;
  users_total: number; users_active: number;
}
export interface LoginResponse { access: string; refresh: string; user: Me }
export interface TokenPair { access: string; refresh: string }
export interface UserSummary { total: number; active: number; inactive: number; invitations_pending: number; by_role: Partial<Record<Role, number>> }
