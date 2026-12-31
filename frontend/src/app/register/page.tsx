"use client";

import React, { useState } from "react";
import Link from "next/link";
import { apiFetch } from "@/lib/api";

export default function RegisterPage() {
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setSuccess(null);
    setLoading(true);
    try {
      const res = await apiFetch<{ message: string }>("/auth/register", {
        method: "POST",
        body: JSON.stringify({ name, email, password }),
      });
      setSuccess(res.message);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Registration failed.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="mx-auto max-w-md py-10">
      <form
        onSubmit={onSubmit}
        className="space-y-4 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm dark:border-slate-700 dark:bg-card-dark"
      >
        <h1 className="text-2xl font-bold text-navy dark:text-white">Create Account</h1>
        <div>
          <label className="mb-1 block text-sm font-medium text-navy dark:text-slate-200">Name</label>
          <input
            type="text"
            required
            minLength={2}
            value={name}
            onChange={(e) => setName(e.target.value)}
            className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm dark:border-slate-600 dark:bg-slate-900 dark:text-white"
          />
        </div>
        <div>
          <label className="mb-1 block text-sm font-medium text-navy dark:text-slate-200">Email</label>
          <input
            type="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm dark:border-slate-600 dark:bg-slate-900 dark:text-white"
          />
        </div>
        <div>
          <label className="mb-1 block text-sm font-medium text-navy dark:text-slate-200">Password</label>
          <input
            type="password"
            required
            minLength={8}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm dark:border-slate-600 dark:bg-slate-900 dark:text-white"
          />
          <p className="mt-1 text-xs text-slate-500">Minimum 8 characters; common passwords are rejected.</p>
        </div>
        {error && <p className="rounded-lg bg-verdict-false-bg px-3 py-2 text-xs text-verdict-false">{error}</p>}
        {success && <p className="rounded-lg bg-verdict-credible-bg px-3 py-2 text-xs text-navy">{success}</p>}
        <button
          type="submit"
          disabled={loading}
          className="w-full rounded-xl bg-navy py-2.5 text-sm font-semibold text-white hover:bg-navy/90 disabled:opacity-60 dark:bg-slate-100 dark:text-navy"
        >
          {loading ? "Creating account…" : "Create Account"}
        </button>
        <p className="text-center text-xs text-slate-500">
          Already registered?{" "}
          <Link href="/login" className="font-semibold text-navy hover:underline dark:text-slate-200">
            Sign In
          </Link>
        </p>
      </form>
    </div>
  );
}
