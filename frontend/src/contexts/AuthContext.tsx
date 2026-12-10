import { createContext, ReactNode, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { authApi } from "../api/endpoints";
import { refreshAccess, setSessionExpiredHandler } from "../api/client";
import { tokens } from "../api/tokens";
import type { Me } from "../api/types";

type Status = "loading" | "authenticated" | "anonymous";
interface AuthValue {
  user: Me | null; status: Status;
  login: (email: string, password: string) => Promise<Me>;
  logout: () => Promise<void>;
  refreshUser: () => Promise<void>;
  /** True if the SERVER granted this permission to the current user (the UI never hardcodes the matrix). */
  can: (permission: string) => boolean;
}
const Ctx = createContext<AuthValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<Me | null>(null);
  const [status, setStatus] = useState<Status>("loading");

  const expire = useCallback(() => { setUser(null); setStatus("anonymous"); }, []);
  useEffect(() => { setSessionExpiredHandler(expire); }, [expire]);

  // Restore a session after a page reload: refresh token -> new access token -> /me.
  useEffect(() => {
    let cancelled = false;
    (async () => {
      if (!tokens.refresh) { setStatus("anonymous"); return; }
      try {
        await refreshAccess();
        const me = await authApi.me();
        if (!cancelled) { setUser(me); setStatus("authenticated"); }
      } catch {
        tokens.clear();
        if (!cancelled) expire();
      }
    })();
    return () => { cancelled = true; };
  }, [expire]);

  const login = useCallback(async (email: string, password: string) => {
    const res = await authApi.login({ email, password });
    tokens.set({ access: res.access, refresh: res.refresh });
    setUser(res.user); setStatus("authenticated");
    return res.user;
  }, []);

  const logout = useCallback(async () => {
    const refresh = tokens.refresh;
    try { if (refresh) await authApi.logout(refresh); } catch { /* token already invalid: still sign out locally */ }
    tokens.clear(); expire();
  }, [expire]);

  const refreshUser = useCallback(async () => { setUser(await authApi.me()); }, []);

  const value = useMemo<AuthValue>(
    () => ({ user, status, login, logout, refreshUser, can: (p) => !!user?.permissions.includes(p) }),
    [user, status, login, logout, refreshUser],
  );
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function useAuth() {
  const v = useContext(Ctx);
  if (!v) throw new Error("useAuth must be used inside <AuthProvider>");
  return v;
}
