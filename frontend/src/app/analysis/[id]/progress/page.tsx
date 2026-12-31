"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { ArrowLeft, CheckCircle2, FileText, Loader2, Scale, Search, Type } from "lucide-react";
import { apiFetch, getGuestToken } from "@/lib/api";
import type { AnalysisReport } from "@/types/api";

const STAGE_DEFS = [
  { number: 1, title: "1. Extracting content & language", desc: "Normalizing text and confirming English or Tamil", Icon: FileText },
  { number: 2, title: "2. Identifying checkable claims", desc: "Extracting check-worthy factual claims", Icon: Type },
  { number: 3, title: "3. Searching evidence", desc: "Querying Google Fact Check Tools, Search API & trusted sources", Icon: Search },
  { number: 4, title: "4. Comparing evidence & source reliability", desc: "Evaluating stance (supports / contradicts / unrelated)", Icon: Scale },
  { number: 5, title: "5. Explaining verdict & confidence", desc: "Generating grounded summary with citations", Icon: FileText },
];

export default function AnalysisProgressPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const [report, setReport] = useState<AnalysisReport | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    const guestToken = getGuestToken(id);

    const poll = async () => {
      try {
        const data = await apiFetch<AnalysisReport>(`/analyses/${id}`, {}, guestToken);
        if (!active) return;
        setReport(data);
        if (data.status === "completed" || data.status === "partial") {
          router.replace(`/analysis/${id}`);
        }
      } catch (err) {
        if (active) setError(err instanceof Error ? err.message : "Could not load analysis status.");
      }
    };

    poll();
    const timer = setInterval(poll, 1500);
    return () => {
      active = false;
      clearInterval(timer);
    };
  }, [id, router]);

  async function handleCancel() {
    try {
      await apiFetch(`/analyses/${id}/cancel`, { method: "POST" }, getGuestToken(id));
      router.push("/");
    } catch {
      router.push("/");
    }
  }

  return (
    <div className="mx-auto max-w-3xl space-y-6 py-4">
      <div className="flex items-center justify-between text-sm">
        <Link href="/" className="inline-flex items-center gap-1.5 font-medium text-navy hover:underline dark:text-slate-200">
          <ArrowLeft className="h-4 w-4" /> Back to Home
        </Link>
        <span className="font-mono text-xs text-slate-500">Job #{id.slice(0, 8)}</span>
        <button
          type="button"
          onClick={handleCancel}
          className="rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-semibold text-navy hover:bg-slate-100 dark:border-slate-700 dark:text-slate-200"
        >
          Cancel Analysis
        </button>
      </div>

      {report && (
        <div className="rounded-2xl border border-slate-200 bg-white p-6 dark:border-slate-700 dark:bg-card-dark">
          <div className="flex items-center justify-between gap-4">
            <span className="text-xs font-semibold uppercase tracking-wide text-slate-500">
              Submitted {report.submission.input_type} · {report.submission.language === "ta" ? "Tamil" : "English"}
            </span>
            <span className="inline-flex items-center gap-1 rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-semibold text-navy dark:bg-slate-800 dark:text-slate-200">
              <Loader2 className="h-3 w-3 animate-spin" /> {report.status}
            </span>
          </div>
          <h1 className="mt-2 text-lg font-bold text-navy dark:text-white">
            &ldquo;{report.submission.title || "Submitted content"}&rdquo;
          </h1>
        </div>
      )}

      {error && (
        <div className="rounded-xl border border-red-200 bg-verdict-false-bg p-4 text-sm text-verdict-false">{error}</div>
      )}

      <div className="rounded-2xl border border-slate-200 bg-white p-6 dark:border-slate-700 dark:bg-card-dark">
        <div className="mb-4 flex items-center justify-between">
          <h2 className="text-base font-bold text-navy dark:text-white">Verification Pipeline</h2>
          <span className="text-xs text-slate-500">
            Stage {report?.progress.current_stage ?? 0} of 5
          </span>
        </div>

        <div className="space-y-3">
          {STAGE_DEFS.map(({ number, title, desc, Icon }) => {
            const detail = report?.progress.stages.find((s) => s.number === number);
            const done = detail?.status === "done";
            const active = !done && (report?.progress.current_stage ?? 0) + 1 === number && report?.status !== "failed";
            return (
              <div
                key={number}
                className={`flex items-center justify-between gap-4 rounded-xl border px-4 py-3.5 transition-colors ${
                  done
                    ? "border-verdict-credible/40 bg-verdict-credible-bg dark:bg-emerald-950/30"
                    : active
                    ? "border-2 border-navy bg-white dark:border-slate-200 dark:bg-slate-900"
                    : "border-slate-200 bg-slate-50/70 dark:border-slate-800 dark:bg-slate-900/40"
                }`}
              >
                <div className="flex items-center gap-3">
                  <div
                    className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-full ${
                      done
                        ? "bg-verdict-credible text-navy"
                        : active
                        ? "bg-navy text-white dark:bg-slate-100 dark:text-navy"
                        : "bg-slate-200 text-slate-600 dark:bg-slate-800 dark:text-slate-400"
                    }`}
                  >
                    {done ? <CheckCircle2 className="h-5 w-5" /> : <Icon className="h-4 w-4" />}
                  </div>
                  <div>
                    <div className="text-sm font-semibold text-navy dark:text-white">{title}</div>
                    <div className="text-xs text-slate-600 dark:text-slate-400">{detail?.summary || desc}</div>
                  </div>
                </div>
                <span className="shrink-0 font-mono text-xs text-slate-500">
                  {done && detail ? `${(detail.duration_ms / 1000).toFixed(1)}s` : active ? "In progress" : "Pending"}
                </span>
              </div>
            );
          })}
        </div>

        {report?.status === "failed" && (
          <div className="mt-4 rounded-xl border border-red-200 bg-verdict-false-bg p-4 text-sm text-verdict-false">
            Analysis could not be completed. You can go back and paste the article text directly.
          </div>
        )}
      </div>
    </div>
  );
}
