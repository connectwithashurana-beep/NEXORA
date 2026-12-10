import { ReactNode } from "react";
import { MemoryRouter } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render } from "@testing-library/react";
import { AuthProvider } from "../contexts/AuthContext";
import { ToastProvider } from "../components/Toast";
import type { Me, Role } from "../api/types";

export const PERMS: Record<string, string[]> = {
  owner: ["company.view", "company.update", "users.view", "users.create", "users.update", "users.change_role", "users.deactivate", "audit.view"],
  hr_manager: ["company.view", "users.view"],
  employee: ["company.view"],
  super_admin: [],
};

export const makeMe = (role: Role, over: Partial<Me> = {}): Me => ({
  id: "u1", email: "a@b.test", first_name: "Asha", last_name: "Patel", full_name: "Asha Patel", phone: "", role,
  role_display: role, permissions: PERMS[role] ?? [], is_email_verified: true, last_login: null, created_at: "2026-01-01T00:00:00Z",
  company: role === "super_admin" ? null : { id: "c1", name: "Acme", slug: "acme", currency: "INR", timezone: "Asia/Kolkata", primary_color: "#1E3A8A", status: "active" },
  ...over,
});

export function renderApp(ui: ReactNode, route = "/") {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <MemoryRouter initialEntries={[route]}>
      <QueryClientProvider client={qc}><ToastProvider><AuthProvider>{ui}</AuthProvider></ToastProvider></QueryClientProvider>
    </MemoryRouter>,
  );
}
