"use client";

import { AlertTriangle, CheckCircle2, HelpCircle, XCircle } from "lucide-react";
import { VERDICT_DISPLAY } from "@/lib/i18n";
import { useApp } from "@/lib/app-context";
import type { VerdictKey } from "@/types/api";

const STYLES: Record<VerdictKey, { bg: string; Icon: typeof CheckCircle2 }> = {
  likely_credible: { bg: "bg-verdict-credible text-navy", Icon: CheckCircle2 },
  potentially_misleading: { bg: "bg-verdict-misleading text-navy", Icon: AlertTriangle },
  likely_false: { bg: "bg-verdict-false text-white", Icon: XCircle },
  unverified: { bg: "bg-verdict-unverified text-white", Icon: HelpCircle },
};

export function VerdictBadge({ verdict }: { verdict?: VerdictKey | null }) {
  const { lang } = useApp();
  const key: VerdictKey = verdict && verdict in STYLES ? verdict : "unverified";
  const { bg, Icon } = STYLES[key];
  return (
    <span className={`inline-flex items-center gap-1.5 rounded-full px-3.5 py-1.5 text-sm font-semibold ${bg}`}>
      <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
      {VERDICT_DISPLAY[key][lang]}
    </span>
  );
}
