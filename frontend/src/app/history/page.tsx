"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { Search, Trash2 } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { useApp } from "@/lib/app-context";
import { VerdictBadge } from "@/components/report/VerdictBadge";
import type { PaginatedAnalyses } from "@/types/api";

export default function HistoryPage() {
  const { user, authLoading } = useApp();
  const [q, setQ] = useState("");
  const [verdict, setVerdict] = useState("");
  const [language, setLanguage] = useState("");
  const [data, setData] = useState<PaginatedAnalyses | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    if (!user) return;
    setError(null);
    const params = new URLSearchParams();
    if (q.trim()) params.set("q", q.trim());
    if (verdict) params.set("verdict", verdict);
    if (language) params.set("language", language);
    try {
      const res = await apiFetch<PaginatedAnalyses>(`/analyses?${params.toString()}`);
      setData(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load history.");
    }
  }, [user, q, verdict, language]);

  useEffect(() => {
    load();
  }, [load]);

  async function handleDelete(id: string) {
    try {
      await apiFetch(`/analyses/${id}`, { method: "DELETE" });
      load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Delete failed.");
    }
  }

  if (authLoading) return <div className="py-16 text-center text-sm text-slate-500">Loading…</div>;
  if (!user) {
    return (
      <div className="mx-auto max-w-lg rounded-2xl border border-slate-200 bg-white p-8 text-center dark:border-slate-700 dark:bg-card-dark">
        <h1 className="text-xl font-bold text-navy dark:text-white">Analysis History</h1>
        <p className="mt-2 text-sm text-slate-600 dark:text-slate-300">Sign in to search, filter, reopen, and manage your saved reports.</p>
        <Link href="/login" className="mt-5 inline-flex rounded-xl bg-navy px-5 py-2.5 text-sm font-semibold text-white dark:bg-slate-100 dark:text-navy">
          Sign In
        </Link>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold text-navy dark:text-white">Analysis History</h1>

      {/* Search & Filters */}
      <div className="grid gap-3 rounded-2xl border border-slate-200 bg-white p-4 sm:grid-cols-12 dark:border-slate-700 dark:bg-card-dark">
        <div className="relative sm:col-span-6">
          <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
          <input
            type="text"
            value={q}
            onChange={(e) => setQ(e.target.value)}
            placeholder="Search by keyword…"
            className="w-full rounded-xl border border-slate-300 py-2 pl-9 pr-3 text-sm dark:border-slate-600 dark:bg-slate-900 dark:text-white"
          />
        </div>
        <select
          value={verdict}
          onChange={(e) => setVerdict(e.target.value)}
          className="rounded-xl border border-slate-300 px-3 py-2 text-sm sm:col-span-3 dark:border-slate-600 dark:bg-slate-900 dark:text-white"
        >
          <option value="">All verdicts</option>
          <option value="likely_credible">Likely Credible</option>
          <option value="potentially_misleading">Potentially Misleading</option>
          <option value="likely_false">Likely False</option>
          <option value="unverified">Unverified</option>
        </select>
        <select
          value={language}
          onChange={(e) => setLanguage(e.target.value)}
          className="rounded-xl border border-slate-300 px-3 py-2 text-sm sm:col-span-3 dark:border-slate-600 dark:bg-slate-900 dark:text-white"
        >
          <option value="">All languages</option>
          <option value="en">English (en)</option>
          <option value="ta">Tamil (தமிழ்)</option>
        </select>
      </div>

      {error && <div className="rounded-xl bg-verdict-false-bg p-3 text-sm text-verdict-false">{error}</div>}

      <div className="rounded-2xl border border-slate-200 bg-white dark:border-slate-700 dark:bg-card-dark">
        {!data || data.items.length === 0 ? (
          <p className="p-8 text-center text-sm text-slate-500">No matching reports found.</p>
        ) : (
          <div className="divide-y divide-slate-100 dark:divide-slate-800">
            {data.items.map((item) => (
              <div key={item.id} className="flex flex-wrap items-center justify-between gap-3 p-4">
                <div className="min-w-0 flex-1">
                  <Link href={`/analysis/${item.id}`} className="block truncate text-sm font-semibold text-navy hover:underline dark:text-white">
                    {item.title || "Untitled submission"}
                  </Link>
                  <div className="mt-0.5 text-xs text-slate-500">
                    {item.input_type} · {item.language.toUpperCase()} · {new Date(item.created_at).toLocaleString()}
                  </div>
                </div>
                <div className="flex items-center gap-3">
                  <VerdictBadge verdict={item.verdict} />
                  <button
                    type="button"
                    aria-label="Delete report"
                    onClick={() => handleDelete(item.id)}
                    className="rounded-lg p-2 text-slate-400 hover:bg-red-50 hover:text-verdict-false"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
