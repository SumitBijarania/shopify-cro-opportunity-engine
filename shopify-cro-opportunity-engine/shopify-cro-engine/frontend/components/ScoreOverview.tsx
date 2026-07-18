"use client";

import { CategoryScore } from "@/lib/types";

const CATEGORY_LABELS: Record<string, string> = {
  homepage: "Homepage",
  catalog: "Catalog",
  collections: "Collections",
  pdp: "Product Pages",
  cart: "Cart & Checkout",
  merchandising: "Merchandising",
};

const CATEGORY_COLORS: Record<string, string> = {
  homepage: "#5B6EE1",
  catalog: "#3F7A56",
  collections: "#B8862F",
  pdp: "#B44B3E",
  cart: "#7B4FA6",
  merchandising: "#2E8B9E",
};

function scoreColor(score: number): string {
  if (score >= 75) return "#3F7A56";
  if (score >= 50) return "#B8862F";
  return "#B44B3E";
}

export default function ScoreOverview({
  overallScore,
  categoryScores,
  domain,
}: {
  overallScore: number;
  categoryScores: CategoryScore[];
  domain: string;
}) {
  return (
    <div className="bg-card border border-line rounded-lg shadow-card p-6 sm:p-8">
      <div className="flex flex-col sm:flex-row gap-8 sm:gap-12 items-start sm:items-center">
        <div className="flex flex-col items-center shrink-0">
          <div
            className="stamp-ring w-32 h-32 rounded-full flex items-center justify-center"
            style={
              {
                "--stamp-pct": overallScore,
                "--stamp-color": scoreColor(overallScore),
              } as React.CSSProperties
            }
          >
            <div className="w-[104px] h-[104px] rounded-full bg-card flex flex-col items-center justify-center">
              <span className="font-mono text-3xl font-semibold" style={{ color: scoreColor(overallScore) }}>
                {Math.round(overallScore)}
              </span>
              <span className="text-[10px] uppercase tracking-wider text-ink-faint">/ 100</span>
            </div>
          </div>
          <p className="mt-3 text-xs uppercase tracking-[0.14em] text-ink-muted font-medium text-center">
            Overall CRO Score
          </p>
          <p className="text-xs font-mono text-ink-faint">{domain}</p>
        </div>

        <div className="flex-1 w-full grid grid-cols-1 sm:grid-cols-2 gap-x-8 gap-y-4">
          {categoryScores.map((cs) => (
            <div key={cs.category}>
              <div className="flex justify-between items-baseline mb-1">
                <span className="text-sm font-medium">{CATEGORY_LABELS[cs.category] ?? cs.category}</span>
                <span className="text-xs font-mono text-ink-muted">
                  {cs.checks_total > 0 ? `${Math.round(cs.score)}` : "n/a"}
                </span>
              </div>
              <div className="h-1.5 bg-paper rounded-full overflow-hidden border border-line">
                {cs.checks_total > 0 && (
                  <div
                    className="h-full rounded-full"
                    style={{
                      width: `${cs.score}%`,
                      backgroundColor: CATEGORY_COLORS[cs.category] ?? "#B8862F",
                    }}
                  />
                )}
              </div>
              <p className="text-[11px] text-ink-faint mt-1 font-mono">
                {cs.checks_total > 0 ? `${cs.checks_passed}/${cs.checks_total} checks passed` : "insufficient data"}
              </p>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
