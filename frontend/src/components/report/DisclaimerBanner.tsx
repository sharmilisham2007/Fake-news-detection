"use client";

import { Info } from "lucide-react";
import { MANDATORY_DISCLAIMER } from "@/lib/i18n";
import { useApp } from "@/lib/app-context";

export function DisclaimerBanner() {
  const { lang } = useApp();
  return (
    <div
      role="note"
      className="flex items-start gap-2.5 rounded-xl border border-slate-200 bg-slate-50 px-4 py-3 text-sm text-slate-700 dark:border-slate-700 dark:bg-slate-800/70 dark:text-slate-200"
    >
      <Info className="mt-0.5 h-4 w-4 shrink-0 text-navy dark:text-slate-300" aria-hidden="true" />
      <p>{MANDATORY_DISCLAIMER[lang]}</p>
    </div>
  );
}
