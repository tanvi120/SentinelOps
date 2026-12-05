import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { errorMessage, getApiKey, setApiKey, setUnauthorizedHandler } from "../api/client";
import { detectRole, validateKey } from "../api/auth";
import type { Role } from "../types/api";

interface AuthState {
  authenticated: boolean;
  role: Role | null;
  restoring: boolean;
  login: (key: string) => Promise<void>;
  logout: (reason?: string) => void;
  notice: string | null;
  can: (min: Role) => boolean;
}

const rank: Record<Role, number> = { VIEWER: 0, OPERATOR: 1, ADMIN: 2 };
const Ctx = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [authenticated, setAuthenticated] = useState(false);
  const [role, setRole] = useState<Role | null>(null);
  const [restoring, setRestoring] = useState(!!getApiKey());
  const [notice, setNotice] = useState<string | null>(null);

  const logout = useCallback((reason?: string) => {
    setApiKey(null);
    setAuthenticated(false);
    setRole(null);
    setNotice(reason ?? null);
  }, []);

  const login = useCallback(async (key: string) => {
    setApiKey(key.trim());
    try {
      await validateKey();
      const r = await detectRole();
      setRole(r);
      setAuthenticated(true);
      setNotice(null);
    } catch (e) {
      setApiKey(null);
      throw e;
    }
  }, []);

  // Restore an existing session (same tab) by re-validating the stored key with the backend.
  useEffect(() => {
    if (!getApiKey()) return;
    (async () => {
      try {
        await validateKey();
        setRole(await detectRole());
        setAuthenticated(true);
      } catch (e) {
        // Do not drop the session silently: tell the user why they are back at the login form
        // (e.g. the backend is unreachable, or the key was rejected).
        setApiKey(null);
        setNotice(`Could not restore your session: ${errorMessage(e)}`);
      } finally {
        setRestoring(false);
      }
    })();
  }, []);

  // Any 401 after login ends the session.
  useEffect(() => {
    setUnauthorizedHandler(() => logout("Your session ended: the API key was rejected by the backend."));
    return () => setUnauthorizedHandler(null);
  }, [logout]);

  const value = useMemo<AuthState>(
    () => ({
      authenticated,
      role,
      restoring,
      login,
      logout,
      notice,
      can: (min) => (role ? rank[role] >= rank[min] : false),
    }),
    [authenticated, role, restoring, login, logout, notice],
  );
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function useAuth(): AuthState {
  const v = useContext(Ctx);
  if (!v) throw new Error("useAuth must be used inside AuthProvider");
  return v;
}
