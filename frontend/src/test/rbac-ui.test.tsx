import { screen, waitFor } from "@testing-library/react";
import { vi } from "vitest";
import App from "../App";
import { tokens } from "../api/tokens";
import { makeMe, renderApp } from "./helpers";
import type { Role } from "../api/types";

const me = vi.fn();
vi.mock("../api/endpoints", async (orig) => {
  const real = await orig<typeof import("../api/endpoints")>();
  return {
    ...real,
    authApi: { ...real.authApi, me: () => me() },
    usersApi: { ...real.usersApi, summary: async () => ({ total: 3, active: 3, inactive: 0, invitations_pending: 0, by_role: { owner: 1, employee: 2 } }), list: async () => ({ count: 0, next: null, previous: null, results: [] }), assignableRoles: async () => [] },
    companyApi: { ...real.companyApi, get: async () => ({ id: "c1", name: "Acme", currency: "INR", timezone: "Asia/Kolkata", status: "active" }) },
    auditApi: { ...real.auditApi, list: async () => ({ count: 0, next: null, previous: null, results: [] }) },
    platformApi: { ...real.platformApi, overview: async () => ({ companies_total: 2, companies_active: 2, companies_suspended: 0, companies_new_30d: 1, users_total: 5, users_active: 5 }), companies: async () => ({ count: 0, next: null, previous: null, results: [] }) },
  };
});
vi.mock("../api/client", async (orig) => ({ ...(await orig<typeof import("../api/client")>()), refreshAccess: vi.fn().mockResolvedValue("new-access") }));

async function signedInAs(role: Role, route = "/") {
  tokens.set({ access: "a", refresh: "r" });
  me.mockResolvedValue(makeMe(role));
  renderApp(<App />, route);
  await screen.findByRole("navigation", { name: "Main" });
}

describe("role-aware navigation (driven by server-granted permissions)", () => {
  it("owner sees users, company settings and audit log", async () => {
    await signedInAs("owner");
    expect(screen.getByRole("link", { name: /users/i })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /company settings/i })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /audit log/i })).toBeInTheDocument();
  });
  it("hr manager sees users but not the audit log", async () => {
    await signedInAs("hr_manager");
    expect(screen.getByRole("link", { name: /users/i })).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: /audit log/i })).not.toBeInTheDocument();
  });
  it("employee sees neither users nor audit log", async () => {
    await signedInAs("employee");
    expect(screen.queryByRole("link", { name: /^users$/i })).not.toBeInTheDocument();
    expect(screen.queryByRole("link", { name: /audit log/i })).not.toBeInTheDocument();
    expect(screen.getByRole("link", { name: /my account/i })).toBeInTheDocument();
  });
  it("super admin sees the platform Companies link and no tenant pages", async () => {
    await signedInAs("super_admin");
    expect(screen.getByRole("link", { name: /^companies$/i })).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: /^users$/i })).not.toBeInTheDocument();
    expect(await screen.findByText(/platform overview/i)).toBeInTheDocument();
  });
});

describe("route guards", () => {
  it("typing a restricted URL as an employee shows the access-denied page, not the page", async () => {
    await signedInAs("employee", "/users");
    expect(await screen.findByText(/don’t have access to this page/i)).toBeInTheDocument();
  });
  it("typing the platform URL as an owner is denied", async () => {
    await signedInAs("owner", "/platform/companies");
    expect(await screen.findByText(/don’t have access to this page/i)).toBeInTheDocument();
  });
  it("an anonymous visitor is redirected to sign in", async () => {
    tokens.clear();
    renderApp(<App />, "/users");
    expect(await screen.findByRole("heading", { name: "Sign in" })).toBeInTheDocument();
  });
  it("dashboard shows the server-granted permission list with allowed/denied markers", async () => {
    await signedInAs("employee");
    await waitFor(() => expect(screen.getByText("View company profile")).toBeInTheDocument());
    expect(screen.getAllByLabelText("Not allowed").length).toBe(7);
    expect(screen.getAllByLabelText("Allowed").length).toBe(1);
  });
});
