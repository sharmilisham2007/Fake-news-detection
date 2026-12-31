"use client";

import React, { useCallback, useEffect, useState } from "react";
import { apiFetch } from "@/lib/api";
import { useApp } from "@/lib/app-context";

type AdminTab = "sources" | "flags" | "users" | "audit";

interface SourceRow {
  id: string;
  name: string;
  domain: string;
  category: string;
  language: string;
  reliability_weight: number;
  enabled: boolean;
}

interface FlagRow {
  id: string;
  analysis_id: string;
  issue_type: string;
  reason: string;
  status: string;
  created_at: string;
}

interface AuditRow {
  id: string;
  action: string;
  target_type: string | null;
  target_id: string | null;
  created_at: string;
}

export default function AdminPage() {
  const { user, authLoading } = useApp();
  const [tab, setTab] = useState<AdminTab>("sources");
  const [sources, setSources] = useState<SourceRow[]>([]);
  const [flags, setFlags] = useState<FlagRow[]>([]);
  const [audits, setAudits] = useState<AuditRow[]>([]);
  const [users, setUsers] = useState<{ id: string; name: string; email: string; role: string; status: string }[]>([]);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    if (!user || user.role !== "admin") return;
    setError(null);
    try {
      if (tab === "sources") setSources(await apiFetch<SourceRow[]>("/admin/sources"));
      if (tab === "flags") setFlags((await apiFetch<{ items: FlagRow[] }>("/admin/flags")).items);
      if (tab === "users") setUsers((await apiFetch<{ items: typeof users }>("/admin/users")).items);
      if (tab === "audit") setAudits((await apiFetch<{ items: AuditRow[] }>("/admin/audit-logs")).items);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load admin data.");
    }
  }, [user, tab]);

  useEffect(() => {
    load();
  }, [load]);

  if (authLoading) return <div className="py-16 text-center text-sm text-slate-500">Loading…</div>;
  if (!user || user.role !== "admin") {
    return (
      <div className="mx-auto max-w-lg rounded-2xl border border-red-200 bg-verdict-false-bg p-8 text-center text-sm text-verdict-false">
        Administrator role required. Access is enforced on the server.
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-bold text-navy dark:text-white">Administration Panel</h1>
        <div className="flex gap-1 rounded-xl bg-slate-100 p-1 dark:bg-slate-800">
          {(["sources", "flags", "users", "audit"] as AdminTab[]).map((t) => (
            <button
              key={t}
              type="button"
              onClick={() => setTab(t)}
              className={`rounded-lg px-3 py-1.5 text-xs font-semibold capitalize ${
                tab === t ? "bg-white text-navy shadow-sm dark:bg-card-dark dark:text-white" : "text-slate-600 dark:text-slate-300"
              }`}
            >
              {t === "audit" ? "Audit Logs" : t}
            </button>
          ))}
        </div>
      </div>

      {error && <div className="rounded-xl bg-verdict-false-bg p-3 text-sm text-verdict-false">{error}</div>}

      <div className="overflow-x-auto rounded-2xl border border-slate-200 bg-white p-5 dark:border-slate-700 dark:bg-card-dark">
        {tab === "sources" && (
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-slate-200 text-slate-500">
                <th className="py-2">Name</th>
                <th className="py-2">Domain</th>
                <th className="py-2">Category</th>
                <th className="py-2">Lang</th>
                <th className="py-2">Weight</th>
                <th className="py-2">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {sources.map((s) => (
                <tr key={s.id}>
                  <td className="py-2.5 font-semibold text-navy dark:text-white">{s.name}</td>
                  <td className="py-2.5 font-mono">{s.domain}</td>
                  <td className="py-2.5 capitalize">{s.category}</td>
                  <td className="py-2.5">{s.language}</td>
                  <td className="py-2.5 tabular-nums">{s.reliability_weight}</td>
                  <td className="py-2.5">{s.enabled ? "Enabled" : "Disabled"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}

        {tab === "flags" && (
          <div className="space-y-2 text-xs">
            {flags.length === 0 ? (
              <p className="text-slate-500">No flagged items in the review queue.</p>
            ) : (
              flags.map((f) => (
                <div key={f.id} className="rounded-xl border border-slate-200 p-3 dark:border-slate-700">
                  <div className="flex justify-between font-semibold">
                    <span>{f.issue_type}</span>
                    <span className="uppercase">{f.status}</span>
                  </div>
                  <p className="mt-1 text-slate-600 dark:text-slate-300">{f.reason}</p>
                </div>
              ))
            )}
          </div>
        )}

        {tab === "users" && (
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-slate-200 text-slate-500">
                <th className="py-2">Name</th>
                <th className="py-2">Email</th>
                <th className="py-2">Role</th>
                <th className="py-2">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {users.map((u) => (
                <tr key={u.id}>
                  <td className="py-2.5 font-semibold text-navy dark:text-white">{u.name}</td>
                  <td className="py-2.5">{u.email}</td>
                  <td className="py-2.5">{u.role}</td>
                  <td className="py-2.5">{u.status}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}

        {tab === "audit" && (
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-slate-200 text-slate-500">
                <th className="py-2">Time</th>
                <th className="py-2">Action</th>
                <th className="py-2">Target</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {audits.map((a) => (
                <tr key={a.id}>
                  <td className="py-2.5 font-mono">{new Date(a.created_at).toLocaleString()}</td>
                  <td className="py-2.5 font-semibold text-navy dark:text-white">{a.action}</td>
                  <td className="py-2.5 font-mono">{a.target_type}:{a.target_id}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}
