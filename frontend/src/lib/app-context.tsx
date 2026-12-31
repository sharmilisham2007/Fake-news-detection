"use client";

import React, { createContext, useContext, useEffect, useState } from "react";
import { apiFetch, setAccessToken } from "@/lib/api";
import type { AuthResponse, Language, UserPublic } from "@/types/api";

interface AppContextValue {
  lang: Language;
  setLang: (l: Language) => void;
  dark: boolean;
  toggleDark: () => void;
  user: UserPublic | null;
  authLoading: boolean;
  setAuthSession: (res: AuthResponse) => void;
  logout: () => Promise<void>;
}

const AppContext = createContext<AppContextValue | undefined>(undefined);

export function AppProvider({ children }: { children: React.ReactNode }) {
  const [lang, setLangState] = useState<Language>("en");
  const [dark, setDark] = useState(false);
  const [user, setUser] = useState<UserPublic | null>(null);
  const [authLoading, setAuthLoading] = useState(true);

  useEffect(() => {
    const savedLang = localStorage.getItem("fl_lang");
    if (savedLang === "en" || savedLang === "ta") setLangState(savedLang);
    const savedTheme = localStorage.getItem("fl_theme");
    const isDark = savedTheme ? savedTheme === "dark" : window.matchMedia("(prefers-color-scheme: dark)").matches;
    setDark(isDark);
    document.documentElement.classList.toggle("dark", isDark);

    // Attempt silent session restore via HttpOnly refresh cookie
    apiFetch<AuthResponse>("/auth/refresh", { method: "POST", body: JSON.stringify({}) }, null, false)
      .then((res) => {
        setAccessToken(res.access_token);
        setUser(res.user);
      })
      .catch(() => {
        setAccessToken(null);
        setUser(null);
      })
      .finally(() => setAuthLoading(false));
  }, []);

  const setLang = (l: Language) => {
    setLangState(l);
    localStorage.setItem("fl_lang", l);
  };

  const toggleDark = () => {
    setDark((prev) => {
      const next = !prev;
      document.documentElement.classList.toggle("dark", next);
      localStorage.setItem("fl_theme", next ? "dark" : "light");
      return next;
    });
  };

  const setAuthSession = (res: AuthResponse) => {
    setAccessToken(res.access_token);
    setUser(res.user);
  };

  const logout = async () => {
    try {
      await apiFetch("/auth/logout", { method: "POST" }, null, false);
    } finally {
      setAccessToken(null);
      setUser(null);
    }
  };

  return (
    <AppContext.Provider value={{ lang, setLang, dark, toggleDark, user, authLoading, setAuthSession, logout }}>
      {children}
    </AppContext.Provider>
  );
}

export function useApp() {
  const ctx = useContext(AppContext);
  if (!ctx) throw new Error("useApp must be used within AppProvider");
  return ctx;
}
