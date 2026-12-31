"use client";

import React, { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import { apiFetch } from "@/lib/api";
import { DisclaimerBanner } from "@/components/report/DisclaimerBanner";
import { VerdictBadge } from "@/components/report/VerdictBadge";
import type { AnalysisReport } from "@/types/api";

export default function SharedReportPage() {
  const { token } = useParams<{ token: string }>();
  const [report, setReport] = useState<AnalysisReport | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    apiFetch<AnalysisReport>(`/share/${token}`)
      .then(setReport)
      .catch((err) => setError(err instanceof Error ? err.message : "Shared report not found or revoked."));
  }, [token]);

  if (error) {
    return (
      <div className="mx-auto max-w-2xl rounded-2xl border border-red-200 bg-verdict-false-bg p-6 text-center text-sm text-verdict-false">
        {error}
      </div>
    );
  }
  if (!report) return <div className="py-16 text-center text-sm text-slate-500">Loading shared report…</div>;

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <DisclaimerBanner />
      <section className="rounded-2xl border border-slate-200 bg-white p-6 dark:border-slate-700 dark:bg-card-dark">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <VerdictBadge verdict={report.verdict} />
          <span className="text-xs font-medium text-slate-500">Shared public report · Submitter anonymous</span>
        </div>
        <h1 className="mt-4 text-2xl font-bold text-navy dark:text-white">&ldquo;{report.submission.title}&rdquo;</h1>
        <p className="mt-3 text-sm leading-relaxed text-slate-700 dark:text-slate-300">{report.explanation}</p>
        <div className="mt-4 text-xs font-mono text-slate-500">
          Model confidence: {report.model_confidence?.toFixed(0) ?? "N/A"}% · Analyzed:{" "}
          {new Date(report.analyzed_at || report.created_at).toLocaleString()}
        </div>
      </section>
    </div>
  );
}
