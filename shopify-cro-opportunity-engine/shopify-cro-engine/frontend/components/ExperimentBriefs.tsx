"use client";

import { ExperimentBrief } from "@/lib/types";

export default function ExperimentBriefs({ briefs }: { briefs: ExperimentBrief[] }) {
  if (briefs.length === 0) return null;

  return (
    <div>
      <div className="flex items-center justify-between mb-4">
        <h2 className="font-display font-semibold text-lg">Experiment Briefs</h2>
        <p className="text-xs font-mono text-ink-faint">for the top {briefs.length} opportunities</p>
      </div>
      <div className="space-y-4">
        {briefs.map((eb) => (
          <div key={eb.opportunity_id} className="bg-card border border-line rounded-lg shadow-card p-5">
            <h3 className="font-display font-semibold text-base mb-2">{eb.title}</h3>
            <p className="text-sm text-ink leading-relaxed bg-paper border-l-2 border-brass px-3 py-2 rounded-r-md mb-4">
              {eb.hypothesis}
            </p>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 mb-4">
              <div>
                <p className="text-[10px] uppercase tracking-wider text-ink-faint mb-1">Control</p>
                <p className="text-sm text-ink-muted">{eb.control_description}</p>
              </div>
              <div>
                <p className="text-[10px] uppercase tracking-wider text-ink-faint mb-1">Variant</p>
                <p className="text-sm text-ink-muted">{eb.variant_description}</p>
              </div>
            </div>

            <div className="flex flex-wrap gap-x-6 gap-y-2 text-xs font-mono text-ink-muted mb-4 border-y border-line py-3">
              <span>
                <span className="text-ink-faint">metric:</span> {eb.primary_metric}
              </span>
              {eb.estimated_baseline_conversion_rate != null && (
                <span>
                  <span className="text-ink-faint">baseline:</span>{" "}
                  {(eb.estimated_baseline_conversion_rate * 100).toFixed(1)}%
                </span>
              )}
              {eb.estimated_sample_size_per_variant != null && (
                <span>
                  <span className="text-ink-faint">n/variant:</span>{" "}
                  {eb.estimated_sample_size_per_variant.toLocaleString()}
                </span>
              )}
              {eb.estimated_duration_days != null && (
                <span>
                  <span className="text-ink-faint">duration:</span> ~{eb.estimated_duration_days}d
                </span>
              )}
            </div>

            {eb.guardrail_metrics.length > 0 && (
              <p className="text-xs text-ink-muted mb-2">
                <span className="text-ink-faint uppercase tracking-wider text-[10px] mr-2">Guardrails</span>
                {eb.guardrail_metrics.join(", ")}
              </p>
            )}
            <p className="text-xs text-ink-muted mb-2">
              <span className="text-ink-faint uppercase tracking-wider text-[10px] mr-2">Success criteria</span>
              {eb.success_criteria}
            </p>
            {eb.risks.length > 0 && (
              <p className="text-xs text-ink-muted">
                <span className="text-ink-faint uppercase tracking-wider text-[10px] mr-2">Risks</span>
                {eb.risks.join(", ")}
              </p>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}
