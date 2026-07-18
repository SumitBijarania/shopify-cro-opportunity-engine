"use client";

import { CompetitorComparison } from "@/lib/types";

function WhoIsBetterBadge({ who }: { who: "brand" | "competitor" | "tie" }) {
  const styles =
    who === "brand"
      ? "bg-pass-bg text-pass"
      : who === "competitor"
      ? "bg-risk-bg text-risk"
      : "bg-paper text-ink-muted border border-line";
  const label = who === "brand" ? "You're ahead" : who === "competitor" ? "Competitor ahead" : "Tie";
  return <span className={`text-[10px] uppercase tracking-wider font-medium px-2 py-0.5 rounded-full ${styles}`}>{label}</span>;
}

export default function CompetitorPanel({ comparison }: { comparison: CompetitorComparison }) {
  return (
    <div className="bg-card border border-line rounded-lg shadow-card p-6 sm:p-8">
      <h2 className="font-display font-semibold text-lg mb-1">Competitive Gap Analysis</h2>
      <p className="text-sm text-ink-muted mb-5">{comparison.summary}</p>

      <div className="flex gap-6 mb-6">
        <div className="flex-1 bg-paper border border-line rounded-md p-4 text-center">
          <p className="text-[10px] uppercase tracking-wider text-ink-faint mb-1">{comparison.brand_domain}</p>
          <p className="font-mono text-3xl font-semibold">{Math.round(comparison.brand_overall_score)}</p>
        </div>
        <div className="flex-1 bg-paper border border-line rounded-md p-4 text-center">
          <p className="text-[10px] uppercase tracking-wider text-ink-faint mb-1">{comparison.competitor_domain}</p>
          <p className="font-mono text-3xl font-semibold">{Math.round(comparison.competitor_overall_score)}</p>
        </div>
      </div>

      <div className="space-y-4">
        {comparison.gaps.map((gap, i) => (
          <div key={i} className="border-t border-line pt-4 first:border-t-0 first:pt-0">
            <div className="flex items-center justify-between gap-3 mb-2">
              <h3 className="font-medium text-sm">{gap.topic}</h3>
              <WhoIsBetterBadge who={gap.who_is_better} />
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
              <div>
                <p className="text-ink-faint uppercase tracking-wider text-[10px] mb-1">{comparison.brand_domain}</p>
                <p className="text-ink-muted">{gap.brand_state}</p>
              </div>
              <div>
                <p className="text-ink-faint uppercase tracking-wider text-[10px] mb-1">{comparison.competitor_domain}</p>
                <p className="text-ink-muted">{gap.competitor_state}</p>
              </div>
            </div>
            {gap.evidence.length > 0 && (
              <ul className="mt-2 space-y-1">
                {gap.evidence.map((e, j) => (
                  <li key={j} className="evidence-pin text-[11px] font-mono text-ink-faint">
                    {e}
                  </li>
                ))}
              </ul>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}
