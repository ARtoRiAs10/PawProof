"use client";

import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { ApiError, apiFetch } from "./api";

export type User = {
  id: number;
  email: string;
  name: string;
  role: "rescuer" | "reviewer" | "admin";
  created_at: string;
};

type AuthContextValue = {
  user: User | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<User>;
  register: (name: string, email: string, password: string) => Promise<User>;
  logout: () => Promise<void>;
  refresh: () => Promise<void>;
};

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);

  const refresh = useCallback(async () => {
    try {
      const me = await apiFetch<User>("/api/auth/me");
      setUser(me);
    } catch (err) {
      if (!(err instanceof ApiError) || err.status !== 401) {
        // keep user null on any auth error
      }
      setUser(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  const login = useCallback(async (email: string, password: string) => {
    const me = await apiFetch<User>("/api/auth/login", {
      method: "POST",
      body: { email, password },
    });
    setUser(me);
    return me;
  }, []);

  const register = useCallback(async (name: string, email: string, password: string) => {
    const me = await apiFetch<User>("/api/auth/register", {
      method: "POST",
      body: { name, email, password },
    });
    setUser(me);
    return me;
  }, []);

  const logout = useCallback(async () => {
    try {
      await apiFetch("/api/auth/logout", { method: "POST" });
    } finally {
      setUser(null);
    }
  }, []);

  return (
    <AuthContext.Provider value={{ user, loading, login, register, logout, refresh }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
