/**
 * Token handling. The short-lived access token lives only in memory (not readable after a page
 * reload, not persisted). The refresh token is kept in sessionStorage so a reload can restore the
 * session but closing the tab ends it. Both are cleared on logout.
 */
const REFRESH_KEY = "nexora.refresh";
let accessToken: string | null = null;

export const tokens = {
  get access() { return accessToken; },
  get refresh() { try { return sessionStorage.getItem(REFRESH_KEY); } catch { return null; } },
  set(pair: { access: string; refresh: string }) {
    accessToken = pair.access;
    try { sessionStorage.setItem(REFRESH_KEY, pair.refresh); } catch { /* storage unavailable: memory-only session */ }
  },
  clear() {
    accessToken = null;
    try { sessionStorage.removeItem(REFRESH_KEY); } catch { /* ignore */ }
  },
};
