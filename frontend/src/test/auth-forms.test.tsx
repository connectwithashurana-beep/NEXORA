import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { vi } from "vitest";
import App from "../App";
import { tokens } from "../api/tokens";
import { errorMessage, applyFieldErrors, errorCode } from "../api/client";
import { renderApp } from "./helpers";

const login = vi.fn(); const registerCompany = vi.fn(); const resend = vi.fn();
vi.mock("../api/endpoints", async (orig) => {
  const real = await orig<typeof import("../api/endpoints")>();
  return { ...real, authApi: { ...real.authApi, login: (b: unknown) => login(b), registerCompany: (b: unknown) => registerCompany(b), resendVerification: (e: string) => resend(e) } };
});

const apiError = (status: number, data: unknown) => ({ response: { status, data }, isAxiosError: true });

beforeEach(() => { tokens.clear(); login.mockReset(); registerCompany.mockReset(); resend.mockReset(); });

describe("login", () => {
  it("validates before calling the API", async () => {
    renderApp(<App />, "/login");
    await userEvent.click(await screen.findByRole("button", { name: "Sign in" }));
    expect(await screen.findByText("Enter your email address")).toBeInTheDocument();
    expect(screen.getByText("Enter your password")).toBeInTheDocument();
    expect(login).not.toHaveBeenCalled();
  });
  it("shows a single generic message for bad credentials plus lockout guidance", async () => {
    login.mockRejectedValue(apiError(401, { detail: "Invalid email or password.", code: "invalid_credentials" }));
    renderApp(<App />, "/login");
    await userEvent.type(await screen.findByLabelText("Email"), "a@b.test");
    await userEvent.type(screen.getByLabelText("Password"), "wrong-password");
    await userEvent.click(screen.getByRole("button", { name: "Sign in" }));
    expect(await screen.findByText("Invalid email or password.")).toBeInTheDocument();
    expect(screen.getByText(/temporarily locked/i)).toBeInTheDocument();
  });
  it("offers to resend the verification email when the account is unverified", async () => {
    login.mockRejectedValue(apiError(403, { detail: "Please verify your email address before signing in.", code: "email_not_verified" }));
    resend.mockResolvedValue({ detail: "ok" });
    renderApp(<App />, "/login");
    await userEvent.type(await screen.findByLabelText("Email"), "new@b.test");
    await userEvent.type(screen.getByLabelText("Password"), "whatever-123");
    await userEvent.click(screen.getByRole("button", { name: "Sign in" }));
    await userEvent.click(await screen.findByRole("button", { name: /resend verification email/i }));
    await waitFor(() => expect(resend).toHaveBeenCalledWith("new@b.test"));
  });
});

describe("company registration", () => {
  const fill = async (over: Record<string, string> = {}) => {
    const v = { "Company name": "Acme Corp", "First name": "Asha", "Work email": "asha@acme.test", Password: "Correct-Horse-9", "Confirm password": "Correct-Horse-9", ...over };
    for (const [label, value] of Object.entries(v)) { const el = screen.getByLabelText(label); await userEvent.clear(el); await userEvent.type(el, value); }
  };
  it("rejects mismatched passwords client-side", async () => {
    renderApp(<App />, "/register");
    await screen.findByRole("heading", { name: "Register your company" });
    await fill({ "Confirm password": "different-pass-1" });
    await userEvent.click(screen.getByRole("button", { name: /create company account/i }));
    expect(await screen.findByText("Passwords don’t match")).toBeInTheDocument();
    expect(registerCompany).not.toHaveBeenCalled();
  });
  it("never sends a role, company id or the confirm field", async () => {
    registerCompany.mockResolvedValue({ detail: "ok" });
    renderApp(<App />, "/register");
    await screen.findByRole("heading", { name: "Register your company" });
    await fill();
    await userEvent.click(screen.getByRole("button", { name: /create company account/i }));
    await screen.findByText(/check your email/i, { selector: "h1" });
    const sent = registerCompany.mock.calls[0][0];
    expect(Object.keys(sent).sort()).toEqual(["company_name", "email", "first_name", "last_name", "password", "phone"]);
  });
  it("maps server field errors onto the right input", async () => {
    registerCompany.mockRejectedValue(apiError(400, { email: ["An account with this email already exists."] }));
    renderApp(<App />, "/register");
    await screen.findByRole("heading", { name: "Register your company" });
    await fill();
    await userEvent.click(screen.getByRole("button", { name: /create company account/i }));
    expect(await screen.findByText("An account with this email already exists.")).toBeInTheDocument();
  });
});

describe("api helpers", () => {
  it("extracts messages from every DRF error shape", () => {
    expect(errorMessage(apiError(400, { detail: "Nope." }))).toBe("Nope.");
    expect(errorMessage(apiError(400, { password: ["Too common."] }))).toBe("Too common.");
    expect(errorMessage(apiError(400, ["List error."]))).toBe("List error.");
    expect(errorMessage(apiError(429, {}))).toMatch(/too many attempts/i);
    expect(errorMessage(apiError(500, { detail: "SECRET INTERNAL TRACE" }))).not.toMatch(/SECRET/);
    expect(errorMessage({})).toMatch(/cannot reach the server/i);
    expect(errorCode(apiError(403, { code: "company_suspended" }))).toBe("company_suspended");
  });
  it("applyFieldErrors only maps known fields", () => {
    const set = vi.fn();
    expect(applyFieldErrors(apiError(400, { email: ["Bad."], mystery: ["Ignored."] }), set, ["email"])).toBe(true);
    expect(set).toHaveBeenCalledTimes(1);
    expect(applyFieldErrors(apiError(400, { detail: "x" }), set, ["email"])).toBe(false);
  });
});

describe("token storage", () => {
  it("keeps the access token in memory only and the refresh token in sessionStorage", () => {
    tokens.set({ access: "ACCESS", refresh: "REFRESH" });
    expect(tokens.access).toBe("ACCESS");
    expect(sessionStorage.getItem("nexora.refresh")).toBe("REFRESH");
    expect(JSON.stringify({ ...localStorage })).not.toMatch(/ACCESS|REFRESH/);
    expect(JSON.stringify({ ...sessionStorage })).not.toMatch(/ACCESS/);
    tokens.clear();
    expect(tokens.access).toBeNull();
    expect(sessionStorage.getItem("nexora.refresh")).toBeNull();
  });
});
