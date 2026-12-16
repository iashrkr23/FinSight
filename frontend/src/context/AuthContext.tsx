import React, { createContext, useContext, useEffect, useState } from "react";
import { apiFetch } from "../api/client";
import type { User, UserPreferences } from "../types";

interface AuthContextValue {
  user: User | null;
  preferences: UserPreferences | null;
  loading: boolean;
  theme: "light" | "dark";
  setTheme: (t: "light" | "dark") => void;
  login: (email: string, password: string) => Promise<void>;
  register: (email: string, fullName: string, password: string) => Promise<void>;
  demoLogin: () => Promise<void>;
  logout: () => void;
  refreshUserAndPrefs: () => Promise<void>;
  updateLocalPrefs: (p: UserPreferences) => void;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<User | null>(null);
  const [preferences, setPreferences] = useState<UserPreferences | null>(null);
  const [loading, setLoading] = useState(true);
  const [theme, setThemeState] = useState<"light" | "dark">(() => {
    const saved = localStorage.getItem("finsight_theme");
    return saved === "light" ? "light" : "dark";
  });

  const applyThemeClass = (t: "light" | "dark") => {
    const root = document.documentElement;
    if (t === "dark") {
      root.classList.add("dark");
    } else {
      root.classList.remove("dark");
    }
    localStorage.setItem("finsight_theme", t);
  };

  useEffect(() => {
    applyThemeClass(theme);
  }, [theme]);

  const setTheme = (t: "light" | "dark") => {
    setThemeState(t);
    applyThemeClass(t);
  };

  const refreshUserAndPrefs = async () => {
    const token = localStorage.getItem("finsight_token");
    if (!token) {
      setUser(null);
      setPreferences(null);
      setLoading(false);
      return;
    }
    try {
      const [me, prefs] = await Promise.all([
        apiFetch<User>("/auth/me"),
        apiFetch<UserPreferences>("/preferences"),
      ]);
      setUser(me);
      setPreferences(prefs);
      if (prefs.theme === "light" || prefs.theme === "dark") {
        setTheme(prefs.theme);
      }
    } catch {
      localStorage.removeItem("finsight_token");
      setUser(null);
      setPreferences(null);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    refreshUserAndPrefs();
  }, []);

  const login = async (email: string, password: string) => {
    const res = await apiFetch<{ access_token: string; user: User }>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    });
    localStorage.setItem("finsight_token", res.access_token);
    await refreshUserAndPrefs();
  };

  const register = async (email: string, fullName: string, password: string) => {
    const res = await apiFetch<{ access_token: string; user: User }>("/auth/register", {
      method: "POST",
      body: JSON.stringify({ email, full_name: fullName, password }),
    });
    localStorage.setItem("finsight_token", res.access_token);
    await refreshUserAndPrefs();
  };

  const demoLogin = async () => {
    const res = await apiFetch<{ access_token: string; user: User }>("/auth/demo-login", {
      method: "POST",
    });
    localStorage.setItem("finsight_token", res.access_token);
    await refreshUserAndPrefs();
  };

  const logout = () => {
    localStorage.removeItem("finsight_token");
    setUser(null);
    setPreferences(null);
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        preferences,
        loading,
        theme,
        setTheme,
        login,
        register,
        demoLogin,
        logout,
        refreshUserAndPrefs,
        updateLocalPrefs: setPreferences,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
};

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
