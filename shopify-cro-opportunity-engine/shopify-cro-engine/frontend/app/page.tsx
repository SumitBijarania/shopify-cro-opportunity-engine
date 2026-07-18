"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import UrlForm from "@/components/UrlForm";
import ProgressStages from "@/components/ProgressStages";
import ScoreOverview from "@/components/ScoreOverview";
import OpportunityList from "@/components/OpportunityList";
import CompetitorPanel from "@/components/CompetitorPanel";
import ExperimentBriefs from "@/components/ExperimentBriefs";
import ExportBar from "@/components/ExportBar";
import { getAudit, startAudit } from "@/lib/api";
import { AuditJob } from "@/lib/types";

type ViewState = "idle" | "running" | "done" | "error";

export default function Home() {
  const [job, setJob] = useState<AuditJob | null>(null);
  const [viewState, setViewState] = useState<ViewState>("idle");
  const [errorMessage, setErrorMessage] = useState<string>("");
  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);

  const stopPolling = useCallback(() => {
    if (pollRef.current) {
      clearInterval(pollRef.current);
      pollRef.current = null;
    }
  }, []);

  useEffect(() => stopPolling, [stopPolling]);

  async function handleSubmit(values: { url: string; competitorUrl: string; dailySessions: string }) {
    setViewState("running");
    setErrorMessage("");
    setJob(null);
    try {
      const newJob = await startAudit({
        url: values.url,
        competitor_url: values.competitorUrl || undefined,
        generate_experiment_briefs: true,
        daily_sessions_estimate: values.dailySessions ? parseInt(values.dailySessions, 10) : undefined,
      });
      setJob(newJob);

      pollRef.current = setInterval(async () => {
        try {
          const updated = await getAudit(newJob.job_id);
          setJob(updated);
          if (updated.status === "done") {
            stopPolling();
            setViewState("done");
          } else if (updated.status === "error") {
            stopPolling();
            setViewState("error");
            setErrorMessage(updated.error || "The audit failed.");
          }
        } catch (err) {
          stopPolling();
          setViewState("error");
          setErrorMessage(err instanceof Error ? err.message : "Lost connection to the audit engine.");
        }
      }, 1800);
    } catch (err) {
      setViewState("error");
      setErrorMessage(err instanceof Error ? err.message : "Could not start the audit.");
    }
  }

  function reset() {
    stopPolling();
    setJob(null);
    setViewState("idle");
    setErrorMessage("");
  }

  return (
    <main className="min-h-screen">
      <header className="border-b border-line bg-card">
        <div className="max-w-5xl mx-auto px-6 py-10">
          <p className="text-xs uppercase tracking-[0.18em] text-brass-dark font-medium mb-2">
            Shopify CRO Opportunity Engine
          </p>
          <h1 className="font-display font-semibold text-2xl sm:text-3xl leading-tight max-w-xl">
            Evidence-grounded conversion audits, not generic advice.
          </h1>
          <p className="text-sm text-ink-muted mt-3 max-w-xl leading-relaxed">
            Enter a live Shopify store. We crawl the catalog, collections, product pages, and cart, then
            rank every finding by impact, confidence, and effort — cited against the actual site.
          </p>
        </div>
      </header>

      <div className="max-w-5xl mx-auto px-6 py-10">
        {viewState === "idle" && <UrlForm onSubmit={handleSubmit} disabled={false} />}

        {viewState === "running" && job && (
          <div className="space-y-4">
            <UrlForm onSubmit={handleSubmit} disabled={true} />
            <div className="pt-4">
              <ProgressStages
                status={job.status}
                progressPct={job.progress_pct}
                message={job.message}
                hasCompetitor={!!job.competitor_audit || job.status === "comparing"}
              />
            </div>
          </div>
        )}

        {viewState === "error" && (
          <div className="space-y-4">
            <div className="bg-risk-bg border border-risk/30 rounded-lg p-5">
              <p className="text-sm text-risk font-medium mb-1">The audit couldn&apos;t finish.</p>
              <p className="text-sm text-ink-muted">{errorMessage}</p>
            </div>
            <button
              onClick={reset}
              className="text-sm font-medium px-4 py-2 rounded-md border border-line hover:border-ink transition-colors"
            >
              Try again
            </button>
          </div>
        )}

        {viewState === "done" && job?.audit && (
          <div className="space-y-10">
            <div className="flex items-center justify-between flex-wrap gap-3">
              <button onClick={reset} className="text-xs font-mono text-ink-faint hover:text-ink underline underline-offset-4">
                ← run a new audit
              </button>
              <ExportBar jobId={job.job_id} />
            </div>

            <ScoreOverview
              overallScore={job.audit.overall_cro_score}
              categoryScores={job.audit.category_scores}
              domain={job.audit.brand_domain}
            />

            <OpportunityList opportunities={job.audit.opportunities} />

            {job.comparison && <CompetitorPanel comparison={job.comparison} />}

            {job.experiment_briefs.length > 0 && <ExperimentBriefs briefs={job.experiment_briefs} />}
          </div>
        )}
      </div>

      <footer className="max-w-5xl mx-auto px-6 py-10 text-xs text-ink-faint">
        Read-only crawl of publicly served pages and Shopify&apos;s public storefront JSON endpoints. Check a
        store&apos;s robots.txt and terms before auditing a site you don&apos;t own.
      </footer>
    </main>
  );
}
