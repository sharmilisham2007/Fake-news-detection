"use client";

import { COPY } from "@/lib/i18n";
import { useApp } from "@/lib/app-context";

export function Footer() {
  const { lang } = useApp();
  const t = COPY[lang];
  return (
    <footer className="mt-auto border-t border-slate-200 bg-white dark:border-slate-800 dark:bg-card-dark">
      <div className="mx-auto flex max-w-7xl flex-col items-center justify-between gap-2 px-4 py-5 text-xs text-slate-500 sm:flex-row sm:px-6 dark:text-slate-400">
        <span>{t.footerLeft}</span>
        <span>{t.footerRight}</span>
      </div>
    </footer>
  );
}
