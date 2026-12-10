import type { AuditEntry } from "../api/types";
import { ROLE_LABEL } from "./roles";
import type { Role } from "../api/types";

const ACTION_LABEL: Record<string, string> = {
  "company.registered": "Company registered", "company.updated": "Company settings updated",
  "company.suspended": "Company suspended", "company.activated": "Company reactivated",
  "auth.login.success": "Signed in", "auth.login.failed": "Failed sign-in", "auth.logout": "Signed out",
  "auth.logout_all": "Signed out of all devices", "auth.email.verified": "Email verified",
  "auth.password.changed": "Password changed", "auth.password.reset_requested": "Password reset requested",
  "auth.password.reset_completed": "Password reset completed",
  "user.created": "User invited", "user.updated": "User updated", "user.role_changed": "Role changed",
  "user.deactivated": "User deactivated", "user.activated": "User reactivated", "user.invitation_resent": "Invitation resent",
  "profile.updated": "Profile updated",
};
export const actionLabel = (a: string) => ACTION_LABEL[a] ?? a;

const role = (r: unknown) => ROLE_LABEL[r as Role] ?? String(r);

/** A one-line, human description of what an audit entry recorded. */
export function describeEntry(e: AuditEntry): string {
  const m = e.metadata as Record<string, any>;
  if (e.action === "user.role_changed") return `${e.target_repr}: ${role(m.from)} → ${role(m.to)}`;
  if (e.action === "user.created") return `${e.target_repr} as ${role(m.role)}`;
  if (e.action === "company.suspended") return `Reason: ${m.reason ?? "—"}`;
  if (m.changes && typeof m.changes === "object") return Object.keys(m.changes).join(", ") + " changed";
  if (e.action === "auth.login.failed") return String(m.reason ?? "").replace(/_/g, " ");
  return e.target_repr || "";
}
