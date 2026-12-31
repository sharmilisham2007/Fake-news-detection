"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { apiFetch } from "@/lib/api";
import { useApp } from "@/lib/app-context";
import { VerdictBadge } from "@/components/report/VerdictBadge";
import type { DashboardData, VerdictKey } from "@/types/api";

const VERDICT_COLORS: Record<VerdictKey, string> = {
  likely_credible: "#2EAD67",
  potentially_misleading: "#F4B942",
  likely_false: "#C62835",
  unverified: "#64748B",
};

const VERDICT_SHORT: Record<VerdictKey, string> = {
  likely_credible: "Credible",
  potentially_misleading: "Misleading",
  likely_false: "Likely False",
  unverified: "Unverified",
};

export default function DashboardPage() {
  const { user, authLoading } = useApp();
  const [data, setData] = useState<DashboardData | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!user) return;
    apiFetch<DashboardData>("/dashboard")
      .then(setData)
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load dashboard."));
  }, [user]);

  if (authLoading) return <div className="py-16 text-center text-sm text-slate-500">Loading…</div>;
  if (!user) {
    return (
      <div className="mx-auto max-w-lg rounded-2xl border border-slate-200 bg-white p-8 text-center dark:border-slate-700 dark:bg-card-dark">
        <h1 className="text-xl font-bold text-navy dark:text-white">Personal Dashboard</h1>
        <p className="mt-2 text-sm text-slate-600 dark:text-slate-300">
          Sign in to view your verification statistics, verdict distribution, and activity over time.
        </p>
        <Link
          href="/login"
          className="mt-5 inline-flex rounded-xl bg-navy px-5 py-2.5 text-sm font-semibold text-white dark:bg-slate-100 dark:text-navy"
        >
          Sign In
        </Link>
      </div>
    );
  }

  if (error) return <div className="rounded-xl bg-verdict-false-bg p-4 text-sm text-verdict-false">{error}</div>;
  if (!data) return <div className="py-16 text-center text-sm text-slate-500">Loading dashboard…</div>;

  const chartData = (Object.keys(VERDICT_COLORS) as VerdictKey[]).map((key) => ({
    key,
    name: VERDICT_SHORT[key],
    count: data.by_verdict[key] || 0,
    color: VERDICT_COLORS[key],
  }));

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-navy dark:text-white">Your Dashboard</h1>
          <p className="text-sm text-slate-500">Showing only analyses submitted by {user.name}.</p>
        </div>
        <Link
          href="/"
          className="rounded-xl bg-navy px-4 py-2 text-sm font-semibold text-white hover:bg-navy/90 dark:bg-slate-100 dark:text-navy"
        >
          New Verification
        </Link>
      </div>

      {/* KPI Row */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
        <div className="rounded-2xl border border-slate-200 bg-white p-5 dark:border-slate-700 dark:bg-card-dark">
          <div className="text-xs font-semibold text-slate-500">Total Analyses</div>
          <div className="tabular-nums mt-1 text-3xl font-bold text-navy dark:text-white">{data.total_analyses}</div>
        </div>
        {chartData.map((d) => (
          <div key={d.key} className="rounded-2xl border border-slate-200 bg-white p-5 dark:border-slate-700 dark:bg-card-dark">
            <div className="text-xs font-semibold text-slate-500">{d.name}</div>
            <div className="tabular-nums mt-1 text-3xl font-bold" style={{ color: d.color }}>
              {d.count}
            </div>
          </div>
        ))}
      </div>

      {/* Charts */}
      <div className="grid gap-6 lg:grid-cols-2">
        <section className="rounded-2xl border border-slate-200 bg-white p-5 dark:border-slate-700 dark:bg-card-dark">
          <h2 className="mb-4 text-base font-bold text-navy dark:text-white">Verdict Distribution</h2>
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="name" tick={{ fontSize: 12 }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 12 }} />
                <Tooltip />
                <Bar dataKey="count" radius={[6, 6, 0, 0]}>
                  {chartData.map((entry) => (
                    <Cell key={entry.key} fill={entry.color} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </section>

        <section className="rounded-2xl border border-slate-200 bg-white p-5 dark:border-slate-700 dark:bg-card-dark">
          <h2 className="mb-4 text-base font-bold text-navy dark:text-white">Activity (Last 30 Days)</h2>
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={data.activity_30d}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="date" tick={{ fontSize: 11 }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 12 }} />
                <Tooltip />
                <Line type="monotone" dataKey="count" stroke="#14213D" strokeWidth={2} dot={{ r: 3 }} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </section>
      </div>

      {/* Recent analyses */}
      <section className="rounded-2xl border border-slate-200 bg-white p-5 dark:border-slate-700 dark:bg-card-dark">
        <div className="mb-3 flex items-center justify-between">
          <h2 className="text-base font-bold text-navy dark:text-white">Recent Analyses</h2>
          <Link href="/history" className="text-xs font-semibold text-navy hover:underline dark:text-slate-200">
            View all →
          </Link>
        </div>
        {data.recent_analyses.length === 0 ? (
          <p className="py-6 text-center text-sm text-slate-500">No analyses yet. Submit your first headline or article to get started.</p>
        ) : (
          <div className="divide-y divide-slate-100 dark:divide-slate-800">
            {data.recent_analyses.map((item) => (
              <div key={item.id} className="flex flex-wrap items-center justify-between gap-3 py-3">
                <div className="min-w-0 flex-1">
                  <Link
                    href={`/analysis/${item.id}`}
                    className="block truncate text-sm font-semibold text-navy hover:underline dark:text-white"
                  >
                    {item.title || "Untitled submission"}
                  </Link>
                  <div className="text-xs text-slate-500">
                    {item.language.toUpperCase()} · {new Date(item.created_at).toLocaleString()}
                  </div>
                </div>
                <VerdictBadge verdict={item.verdict} />
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
