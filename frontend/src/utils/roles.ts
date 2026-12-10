import type { Role } from "../api/types";

/** Display labels only. Authorization comes from the server (`me.permissions`), never from this file. */
export const ROLE_LABEL: Record<Role, string> = {
  super_admin: "Super Admin", owner: "Company Owner", admin: "Company Admin", hr_manager: "HR Manager",
  finance_manager: "Finance Manager", sales_manager: "Sales Manager", inventory_manager: "Inventory Manager",
  project_manager: "Project Manager", employee: "Employee",
};
export const TENANT_ROLES = (Object.keys(ROLE_LABEL) as Role[]).filter((r) => r !== "super_admin");

export const formatDate = (iso: string | null) =>
  iso ? new Date(iso).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" }) : "Never";
