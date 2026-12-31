"use client";

import React, { useState } from "react";
import { useRouter } from "next/navigation";
import {
  FileText,
  Globe,
  Languages,
  Link2,
  Scale,
  Search,
  ShieldCheck,
  Type,
  Upload,
} from "lucide-react";
import { apiFetch, saveGuestToken } from "@/lib/api";
import { COPY } from "@/lib/i18n";
import { useApp } from "@/lib/app-context";
import type { AnalysisQueuedResponse } from "@/types/api";

type TabType = "headline" | "text" | "url" | "upload";

const STAGE_ICONS = [FileText, Type, Search, Scale, FileText];

export default function HomePage() {
  const router = useRouter();
  const { lang } = useApp();
  const t = COPY[lang];

  const [tab, setTab] = useState<TabType>("headline");
  const [content, setContent] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const tabs: { id: TabType; label: string; Icon: typeof Type }[] = [
    { id: "headline", label: t.tabHeadline, Icon: Type },
    { id: "text", label: t.tabArticle, Icon: FileText },
    { id: "url", label: t.tabUrl, Icon: Link2 },
    { id: "upload", label: t.tabUpload, Icon: Upload },
  ];

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);

    if (tab !== "upload" && !content.trim()) {
      setError(lang === "ta" ? "தயவுசெய்து உரை அல்லது URL-ஐ உள்ளிடவும்." : "Please enter content to verify.");
      return;
    }
    if (tab === "headline" && (content.trim().length < 10 || content.trim().length > 300)) {
      setError(lang === "ta" ? "தலைப்பு 10 முதல் 300 எழுத்துகளுக்குள் இருக்க வேண்டும்." : "Headline must be between 10 and 300 characters.");
      return;
    }
    if (tab === "text" && content.trim().length < 50) {
      setError(lang === "ta" ? "கட்டுரை உரை குறைந்தது 50 எழுத்துகள் இருக்க வேண்டும்." : "Article text must be at least 50 characters.");
      return;
    }
    if (tab === "upload" && !file) {
      setError(lang === "ta" ? "தயவுசெய்து ஒரு ஆவணத்தைத் தேர்ந்தெடுக்கவும்." : "Please select a TXT, PDF, or DOCX file.");
      return;
    }

    setSubmitting(true);
    try {
      let res: AnalysisQueuedResponse;
      if (tab === "upload" && file) {
        const form = new FormData();
        form.append("file", file);
        res = await apiFetch<AnalysisQueuedResponse>("/analyses/upload", { method: "POST", body: form });
      } else {
        res = await apiFetch<AnalysisQueuedResponse>("/analyses", {
          method: "POST",
          body: JSON.stringify({ input_type: tab, content: content.trim() }),
        });
      }
      if (res.guest_token) saveGuestToken(res.id, res.guest_token);
      router.push(`/analysis/${res.id}/progress`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Submission failed. Please try again.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="space-y-12 py-4">
      {/* Hero + Workbench */}
      <section className="grid gap-8 lg:grid-cols-12 lg:items-center">
        <div className="space-y-5 lg:col-span-5">
          <span className="inline-flex items-center gap-1.5 rounded-full bg-slate-200/80 px-3 py-1 text-xs font-semibold text-navy dark:bg-slate-800 dark:text-slate-200">
            <Languages className="h-3.5 w-3.5" aria-hidden="true" />
            {t.badgeLang}
          </span>
          <h1 className="text-3xl font-bold tracking-tight text-navy sm:text-4xl dark:text-white">{t.heroTitle}</h1>
          <p className="text-base leading-relaxed text-slate-600 dark:text-slate-300">{t.heroDesc}</p>
          <ul className="space-y-2 text-sm text-slate-700 dark:text-slate-300">
            <li className="flex items-center gap-2">
              <ShieldCheck className="h-4 w-4 text-verdict-credible" aria-hidden="true" />
              {t.heroBullet1}
            </li>
            <li className="flex items-center gap-2">
              <Globe className="h-4 w-4 text-navy dark:text-slate-300" aria-hidden="true" />
              {t.heroBullet2}
            </li>
          </ul>
        </div>

        <form
          onSubmit={handleSubmit}
          className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6 lg:col-span-7 dark:border-slate-700 dark:bg-card-dark"
        >
          {/* Tabs */}
          <div className="mb-5 grid grid-cols-4 gap-1 rounded-xl bg-slate-100 p-1 dark:bg-slate-800" role="tablist">
            {tabs.map(({ id, label, Icon }) => (
              <button
                key={id}
                type="button"
                role="tab"
                aria-selected={tab === id}
                onClick={() => {
                  setTab(id);
                  setError(null);
                }}
                className={`flex items-center justify-center gap-1.5 rounded-lg px-2 py-2 text-xs font-semibold transition-colors sm:text-sm ${
                  tab === id
                    ? "bg-white text-navy shadow-sm dark:bg-card-dark dark:text-white"
                    : "text-slate-600 hover:text-navy dark:text-slate-300 dark:hover:text-white"
                }`}
              >
                <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                <span className="truncate">{label}</span>
              </button>
            ))}
          </div>

          {/* Input */}
          <div className="space-y-2">
            <label className="block text-sm font-semibold text-navy dark:text-slate-100">
              {tab === "headline" && t.labelHeadline}
              {tab === "text" && t.labelArticle}
              {tab === "url" && t.labelUrl}
              {tab === "upload" && t.labelUpload}
            </label>

            {tab === "headline" && (
              <input
                type="text"
                value={content}
                onChange={(e) => setContent(e.target.value)}
                placeholder="Central Bank announces 50% subsidy on all domestic electricity bills starting next week"
                className="w-full rounded-xl border border-slate-300 bg-white px-4 py-3 text-sm text-navy focus:border-navy focus:outline-none focus:ring-2 focus:ring-navy/20 dark:border-slate-600 dark:bg-slate-900 dark:text-white"
              />
            )}

            {tab === "text" && (
              <textarea
                rows={5}
                value={content}
                onChange={(e) => setContent(e.target.value)}
                placeholder="Paste the full news article text here (English or தமிழ்)…"
                className="w-full rounded-xl border border-slate-300 bg-white px-4 py-3 text-sm text-navy focus:border-navy focus:outline-none focus:ring-2 focus:ring-navy/20 dark:border-slate-600 dark:bg-slate-900 dark:text-white"
              />
            )}

            {tab === "url" && (
              <input
                type="url"
                value={content}
                onChange={(e) => setContent(e.target.value)}
                placeholder="https://example.com/news-article"
                className="w-full rounded-xl border border-slate-300 bg-white px-4 py-3 text-sm text-navy focus:border-navy focus:outline-none focus:ring-2 focus:ring-navy/20 dark:border-slate-600 dark:bg-slate-900 dark:text-white"
              />
            )}

            {tab === "upload" && (
              <input
                type="file"
                accept=".txt,.pdf,.docx"
                onChange={(e) => setFile(e.target.files?.[0] || null)}
                className="block w-full rounded-xl border border-dashed border-slate-300 bg-slate-50 px-4 py-6 text-sm text-slate-600 file:mr-4 file:rounded-lg file:border-0 file:bg-navy file:px-4 file:py-2 file:text-xs file:font-semibold file:text-white dark:border-slate-600 dark:bg-slate-900 dark:text-slate-300"
              />
            )}

            <p className="text-xs text-slate-500 dark:text-slate-400">
              {tab === "headline" && t.hintHeadline}
              {tab === "text" && t.hintArticle}
              {tab === "url" && t.hintUrl}
              {tab === "upload" && "TXT, PDF, DOCX · <= 5 MB"}
            </p>
          </div>

          {error && (
            <div className="mt-3 rounded-lg border border-red-200 bg-verdict-false-bg px-3 py-2 text-sm text-verdict-false" role="alert">
              {error}
            </div>
          )}

          {/* Footer actions */}
          <div className="mt-5 flex flex-wrap items-center justify-between gap-3">
            <div className="flex flex-wrap items-center gap-2 text-xs text-slate-500 dark:text-slate-400">
              <span>{t.trySample}</span>
              <button
                type="button"
                onClick={() => {
                  setTab("headline");
                  setContent("Central Bank announces 50% subsidy on all domestic electricity bills starting next week");
                }}
                className="rounded-md bg-slate-100 px-2.5 py-1 font-medium text-navy hover:bg-slate-200 dark:bg-slate-800 dark:text-slate-200"
              >
                English Headline
              </button>
              <button
                type="button"
                onClick={() => {
                  setTab("headline");
                  setContent("தமிழகத்தில் அனைத்து வீடுகளுக்கும் அடுத்த வாரம் முதல் 50% மின்சார மானியம் அறிவிப்பு");
                }}
                className="rounded-md bg-slate-100 px-2.5 py-1 font-medium text-navy hover:bg-slate-200 dark:bg-slate-800 dark:text-slate-200"
              >
                தமிழ் தலைப்பு
              </button>
            </div>

            <button
              type="submit"
              disabled={submitting}
              className="inline-flex items-center gap-2 rounded-xl bg-navy px-5 py-2.5 text-sm font-semibold text-white transition-colors hover:bg-navy/90 disabled:opacity-60 dark:bg-slate-100 dark:text-navy dark:hover:bg-white"
            >
              <Search className="h-4 w-4" aria-hidden="true" />
              {submitting ? t.submitting : t.detectBtn}
            </button>
          </div>
        </form>
      </section>

      {/* How it works 5-stage pipeline */}
      <section className="space-y-4">
        <div>
          <h2 className="text-xl font-bold text-navy dark:text-white">{t.howTitle}</h2>
          <p className="mt-1 text-sm text-slate-600 dark:text-slate-400">{t.howDesc}</p>
        </div>
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
          {t.stages.map((s, idx) => {
            const Icon = STAGE_ICONS[idx] || FileText;
            return (
              <div
                key={s.n}
                className="rounded-2xl border border-slate-200 bg-white p-5 dark:border-slate-700 dark:bg-card-dark"
              >
                <div className="mb-3 flex h-9 w-9 items-center justify-center rounded-lg bg-slate-100 text-navy dark:bg-slate-800 dark:text-slate-200">
                  <Icon className="h-4 w-4" aria-hidden="true" />
                </div>
                <h3 className="text-sm font-bold text-navy dark:text-white">{s.title}</h3>
                <p className="mt-1.5 text-xs leading-relaxed text-slate-600 dark:text-slate-400">{s.desc}</p>
              </div>
            );
          })}
        </div>
      </section>
    </div>
  );
}
