"use client";

import React, { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import {
  CheckCircle2,
  Download,
  ExternalLink,
  Flag,
  HelpCircle,
  Share2,
  Tag,
  XCircle,
} from "lucide-react";
import { API_BASE, apiFetch, getGuestToken } from "@/lib/api";
import { DisclaimerBanner } from "@/components/report/DisclaimerBanner";
import { VerdictBadge } from "@/components/report/VerdictBadge";
import type { AnalysisReport } from "@/types/api";

export default function AnalysisReportPage() {
  const { id } = useParams<{ id: string }>();
  const [report, setReport] = useState<AnalysisReport | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  useEffect(() => {
    apiFetch<AnalysisReport>(`/analyses/${id}`, {}, getGuestToken(id))
      .then(setReport)
      .catch((err) => setError(err instanceof Error ? err.message : "Could not load report."));
  }, [id]);

  async function handleShare() {
    setNotice(null);
    try {
      const res = await apiFetch<{ url: string }>(`/analyses/${id}/share`, { method: "POST" });
      await navigator.clipboard?.writeText(res.url);
      setNotice(`Share link copied: ${res.url}`);
    } catch (err) {
      setNotice(err instanceof Error ? err.message : "Sign in to create a share link.");
    }
  }

  if (error) {
    return (
      <div className="mx-auto max-w-3xl rounded-xl border border-red-200 bg-verdict-false-bg p-6 text-sm text-verdict-false">
        {error}
      </div>
    );
  }

  if (!report) {
    return <div className="py-16 text-center text-sm text-slate-500">Loading analysis report…</div>;
  }

  const allEvidence = report.claims.flatMap((c) => c.evidence);
  const factChecks = allEvidence.filter((e) => e.provider === "google_factcheck" || e.source_category === "fact_checker");
  const confidence = report.model_confidence ?? 0;

  return (
    <div className="space-y-6">
      <DisclaimerBanner />

      {/* Header card */}
      <section className="rounded-2xl border border-slate-200 bg-white p-6 dark:border-slate-700 dark:bg-card-dark">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-2">
            <VerdictBadge verdict={report.verdict} />
            {report.tags.map((tag) => (
              <span
                key={tag}
                className="inline-flex items-center gap-1 rounded-full border border-slate-200 bg-slate-100 px-3 py-1 text-xs font-semibold text-navy dark:border-slate-600 dark:bg-slate-800 dark:text-slate-200"
              >
                <Tag className="h-3.5 w-3.5" aria-hidden="true" />
                {tag === "satire" ? "Satire" : "Misleading Context"}
              </span>
            ))}
            {report.status === "partial" && (
              <span className="rounded-full bg-verdict-misleading-bg px-2.5 py-1 text-xs font-semibold text-navy">
                Partial Result (some sources unavailable)
              </span>
            )}
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={handleShare}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-semibold text-navy hover:bg-slate-100 dark:border-slate-700 dark:text-slate-200"
            >
              <Share2 className="h-3.5 w-3.5" /> Share Link
            </button>
            <a
              href={`${API_BASE}/analyses/${id}/pdf`}
              className="inline-flex items-center gap-1.5 rounded-lg bg-navy px-3 py-1.5 text-xs font-semibold text-white hover:bg-navy/90 dark:bg-slate-100 dark:text-navy"
            >
              <Download className="h-3.5 w-3.5" /> Download PDF
            </a>
            <button
              type="button"
              onClick={() => setNotice("Use the Feedback form in History (Phase 5) or POST /api/v1/analyses/{id}/feedback.")}
              className="inline-flex items-center gap-1.5 rounded-lg border border-red-200 px-3 py-1.5 text-xs font-semibold text-verdict-false hover:bg-verdict-false-bg"
            >
              <Flag className="h-3.5 w-3.5" /> Report Incorrect
            </button>
          </div>
        </div>

        {notice && <p className="mt-3 rounded-lg bg-slate-100 px-3 py-2 text-xs text-navy dark:bg-slate-800 dark:text-slate-200">{notice}</p>}

        <div className="mt-5 grid gap-6 lg:grid-cols-12 lg:items-center">
          <div className="lg:col-span-8">
            <h1 className="text-2xl font-bold text-navy dark:text-white">
              &ldquo;{report.submission.title || "Submitted content"}&rdquo;
            </h1>
            <p className="mt-2 text-xs text-slate-500 dark:text-slate-400">
              {report.submission.publisher ? `Publisher: ${report.submission.publisher} · ` : ""}
              Language: {report.submission.language === "ta" ? "Tamil (தமிழ்)" : "English"} ·{" "}
              <span className="font-mono">
                Analyzed: {new Date(report.analyzed_at || report.created_at).toLocaleString()}
              </span>
            </p>
          </div>

          <div className="rounded-xl border border-slate-200 bg-slate-50 p-4 lg:col-span-4 dark:border-slate-700 dark:bg-slate-900">
            <div className="flex items-baseline justify-between">
              <span className="text-xs font-semibold text-navy dark:text-slate-200">Model confidence %</span>
              <span className="tabular-nums text-2xl font-bold text-navy dark:text-white">{confidence.toFixed(0)}%</span>
            </div>
            <div className="mt-2 h-2 w-full overflow-hidden rounded-full bg-slate-200 dark:bg-slate-700">
              <div
                className="h-full rounded-full bg-verdict-misleading transition-all"
                style={{ width: `${Math.min(Math.max(confidence, 0), 100)}%` }}
              />
            </div>
            <p className="mt-2 text-[11px] leading-snug text-slate-500 dark:text-slate-400">{report.confidence_note}</p>
          </div>
        </div>
      </section>

      {/* Main 2-column body */}
      <div className="grid gap-6 lg:grid-cols-12">
        {/* Left: Explanation + Claims */}
        <div className="space-y-6 lg:col-span-8">
          <section className="rounded-2xl border border-slate-200 bg-white p-6 dark:border-slate-700 dark:bg-card-dark">
            <h2 className="text-lg font-bold text-navy dark:text-white">Plain-Language Explanation</h2>
            <p className="mt-2 text-sm leading-relaxed text-slate-700 dark:text-slate-300">
              {report.explanation || "No explanation available yet."}
            </p>
            {report.missing_evidence.length > 0 && (
              <div className="mt-4 rounded-xl border border-slate-200 bg-slate-50 p-4 text-xs text-slate-700 dark:border-slate-700 dark:bg-slate-800/60 dark:text-slate-300">
                <strong className="font-semibold text-navy dark:text-white">What could not be checked:</strong>
                <ul className="mt-1 list-disc space-y-1 pl-4">
                  {report.missing_evidence.map((m, i) => (
                    <li key={i}>{m}</li>
                  ))}
                </ul>
              </div>
            )}
          </section>

          <section className="space-y-4">
            <h2 className="text-lg font-bold text-navy dark:text-white">Extracted Claims ({report.claims.length})</h2>
            {report.claims.length === 0 ? (
              <div className="rounded-xl border border-slate-200 bg-white p-5 text-sm text-slate-500 dark:border-slate-700 dark:bg-card-dark">
                No checkable claims recorded yet.
              </div>
            ) : (
              report.claims.map((claim) => (
                <div
                  key={claim.id}
                  className="rounded-2xl border border-slate-200 bg-white p-5 dark:border-slate-700 dark:bg-card-dark"
                >
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <p className="flex-1 text-sm font-bold text-navy dark:text-white">&ldquo;{claim.claim_text}&rdquo;</p>
                    <span
                      className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-semibold ${
                        claim.status === "supported"
                          ? "bg-verdict-credible text-navy"
                          : claim.status === "contradicted"
                          ? "bg-verdict-false text-white"
                          : "bg-verdict-unverified text-white"
                      }`}
                    >
                      {claim.status === "supported" ? (
                        <CheckCircle2 className="h-3.5 w-3.5" />
                      ) : claim.status === "contradicted" ? (
                        <XCircle className="h-3.5 w-3.5" />
                      ) : (
                        <HelpCircle className="h-3.5 w-3.5" />
                      )}
                      {claim.status}
                    </span>
                  </div>

                  {claim.evidence.length === 0 ? (
                    <p className="mt-3 text-xs text-slate-500">No relevant retrieved evidence for this claim.</p>
                  ) : (
                    <div className="mt-3 space-y-2.5">
                      {claim.evidence.map((ev) => (
                        <div
                          key={ev.id}
                          className={`rounded-xl border p-3.5 text-xs ${
                            ev.stance === "contradicts"
                              ? "border-verdict-false-accent/40 bg-verdict-false-bg dark:bg-red-950/25"
                              : ev.stance === "supports"
                              ? "border-verdict-credible/40 bg-verdict-credible-bg dark:bg-emerald-950/25"
                              : "border-slate-200 bg-slate-50 dark:border-slate-700 dark:bg-slate-800/50"
                          }`}
                        >
                          <div className="flex items-center justify-between gap-2 font-semibold text-navy dark:text-white">
                            <span>
                              {ev.source_name} ({ev.source_category}) {ev.is_mock && "[Simulated]"}
                            </span>
                            {ev.published_at && (
                              <span className="font-mono text-[11px] font-normal text-slate-500">
                                {new Date(ev.published_at).toLocaleDateString()}
                              </span>
                            )}
                          </div>
                          <p className="mt-1 text-slate-700 dark:text-slate-300">&ldquo;{ev.excerpt}&rdquo;</p>
                          <a
                            href={ev.url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="mt-1.5 inline-flex items-center gap-1 font-medium text-navy hover:underline dark:text-slate-200"
                          >
                            View source <ExternalLink className="h-3 w-3" />
                          </a>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              ))
            )}
          </section>
        </div>

        {/* Right: Source Comparison + Fact-Check References */}
        <aside className="space-y-6 lg:col-span-4">
          <section className="rounded-2xl border border-slate-200 bg-white p-5 dark:border-slate-700 dark:bg-card-dark">
            <h2 className="text-base font-bold text-navy dark:text-white">Source Comparison</h2>
            {allEvidence.length === 0 ? (
              <p className="mt-2 text-xs text-slate-500">No external sources retrieved for comparison.</p>
            ) : (
              <table className="mt-3 w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-slate-200 text-slate-500 dark:border-slate-700">
                    <th className="py-2 font-semibold">Source</th>
                    <th className="py-2 font-semibold">Category</th>
                    <th className="py-2 font-semibold">Stance</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                  {allEvidence.slice(0, 8).map((ev) => (
                    <tr key={ev.id}>
                      <td className="py-2 font-semibold text-navy dark:text-slate-100">{ev.source_name}</td>
                      <td className="py-2 text-slate-600 dark:text-slate-400">{ev.source_category}</td>
                      <td
                        className={`py-2 font-semibold ${
                          ev.stance === "contradicts"
                            ? "text-verdict-false"
                            : ev.stance === "supports"
                            ? "text-verdict-credible"
                            : "text-slate-500"
                        }`}
                      >
                        {ev.stance}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </section>

          <section className="rounded-2xl border border-slate-200 bg-white p-5 dark:border-slate-700 dark:bg-card-dark">
            <h2 className="text-base font-bold text-navy dark:text-white">Fact-Check References</h2>
            {factChecks.length === 0 ? (
              <p className="mt-2 text-xs text-slate-500">No published fact-check matches found.</p>
            ) : (
              <div className="mt-3 space-y-2.5">
                {factChecks.map((fc) => (
                  <a
                    key={fc.id}
                    href={fc.url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="flex items-start justify-between gap-2 rounded-xl border border-slate-200 p-3 text-xs hover:bg-slate-50 dark:border-slate-700 dark:hover:bg-slate-800"
                  >
                    <div>
                      <div className="font-semibold text-navy dark:text-white">{fc.title}</div>
                      <div className="mt-0.5 text-slate-500">{fc.source_name}</div>
                    </div>
                    <ExternalLink className="h-3.5 w-3.5 shrink-0 text-slate-400" />
                  </a>
                ))}
              </div>
            )}
          </section>
        </aside>
      </div>
    </div>
  );
}
