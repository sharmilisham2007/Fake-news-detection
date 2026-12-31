"use client";

import React from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { Moon, ShieldCheck, Sun } from "lucide-react";
import { COPY } from "@/lib/i18n";
import { useApp } from "@/lib/app-context";

export function Navbar() {
  const pathname = usePathname();
  const { lang, setLang, dark, toggleDark, user, logout } = useApp();
  const t = COPY[lang];

  const navItems = [
    { href: "/", label: t.navVerify },
    { href: "/dashboard", label: t.navDashboard },
    { href: "/history", label: t.navHistory },
    ...(user?.role === "admin" ? [{ href: "/admin/sources", label: t.navAdmin }] : []),
  ];

  return (
    <header className="sticky top-0 z-40 border-b border-slate-200 bg-white/95 backdrop-blur dark:border-slate-800 dark:bg-card-dark/95">
      <div className="mx-auto flex h-16 max-w-7xl items-center justify-between px-4 sm:px-6">
        <Link href="/" className="flex items-center gap-2.5 focus:outline-none focus:ring-2 focus:ring-navy/30 rounded-md">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-navy text-white dark:bg-slate-200 dark:text-navy">
            <ShieldCheck className="h-5 w-5" aria-hidden="true" />
          </div>
          <div className="leading-tight">
            <div className="text-sm font-bold text-navy dark:text-white">{t.brandTitle}</div>
            <div className="text-[11px] text-slate-500 dark:text-slate-400">{t.brandSub}</div>
          </div>
        </Link>

        <nav className="hidden items-center gap-6 md:flex" aria-label="Primary">
          {navItems.map((item) => {
            const active = item.href === "/" ? pathname === "/" : pathname.startsWith(item.href);
            return (
              <Link
                key={item.href}
                href={item.href}
                className={`border-b-2 py-5 text-sm font-medium transition-colors ${
                  active
                    ? "border-navy text-navy dark:border-slate-100 dark:text-white"
                    : "border-transparent text-slate-600 hover:text-navy dark:text-slate-300 dark:hover:text-white"
                }`}
              >
                {item.label}
              </Link>
            );
          })}
        </nav>

        <div className="flex items-center gap-2.5">
          {/* Language Switcher EN | தமிழ் */}
          <div
            className="inline-flex rounded-lg border border-slate-200 bg-slate-50 p-0.5 dark:border-slate-700 dark:bg-slate-800"
            role="group"
            aria-label="Language"
          >
            <button
              type="button"
              onClick={() => setLang("en")}
              className={`rounded-md px-2.5 py-1 text-xs font-semibold transition-colors ${
                lang === "en" ? "bg-navy text-white dark:bg-slate-100 dark:text-navy" : "text-slate-600 dark:text-slate-300"
              }`}
            >
              EN
            </button>
            <button
              type="button"
              onClick={() => setLang("ta")}
              className={`rounded-md px-2.5 py-1 text-xs font-semibold transition-colors ${
                lang === "ta" ? "bg-navy text-white dark:bg-slate-100 dark:text-navy" : "text-slate-600 dark:text-slate-300"
              }`}
            >
              தமிழ்
            </button>
          </div>

          <button
            type="button"
            onClick={toggleDark}
            aria-label="Toggle color theme"
            className="flex h-9 w-9 items-center justify-center rounded-lg border border-slate-200 text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-200 dark:hover:bg-slate-800"
          >
            {dark ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
          </button>

          {user ? (
            <button
              type="button"
              onClick={logout}
              className="rounded-lg border border-slate-200 px-3 py-1.5 text-sm font-medium text-navy hover:bg-slate-100 dark:border-slate-700 dark:text-slate-100 dark:hover:bg-slate-800"
            >
              {t.signOut}
            </button>
          ) : (
            <Link
              href="/login"
              className="rounded-lg border border-slate-200 px-3.5 py-1.5 text-sm font-medium text-navy hover:bg-slate-100 dark:border-slate-700 dark:text-slate-100 dark:hover:bg-slate-800"
            >
              {t.signIn}
            </Link>
          )}
        </div>
      </div>
    </header>
  );
}
