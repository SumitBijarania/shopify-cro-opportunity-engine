"use client";

import { useState } from "react";
import { Opportunity } from "@/lib/types";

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

function IceMeter({ label, value }: { label: string; value: number }) {
  return (
    <div className="flex items-center gap-1.5">
      <span className="text-[10px] uppercase tracking-wider text-ink-faint w-5">{label}</span>
      <div className="flex gap-[2px]">
        {Array.from({ length: 10 }).map((_, i) => (
          <span
            key={i}
            className={`w-[3px] h-3 rounded-sm ${i < value ? "bg-ink" : "bg-line"}`}
          />
        ))}
      </div>
      <span className="text-[10px] font-mono text-ink-muted">{value}</span>
    </div>
  );
}

export default function OpportunityCard({ opportunity, rank }: { opportunity: Opportunity; rank: number }) {
  const [expanded, setExpanded] = useState(rank <= 3);
  const color = CATEGORY_COLORS[opportunity.category] ?? "#B8862F";

  return (
    <div className="bg-card border border-line rounded-lg shadow-card overflow-hidden">
      <div className="flex">
        <div className="w-1.5 shrink-0" style={{ backgroundColor: color }} />
        <div className="flex-1 p-5">
          <div className="flex items-start justify-between gap-4">
            <div className="flex items-start gap-3">
              <span className="font-mono text-xs text-ink-faint pt-1">#{rank}</span>
              <div>
                <div className="flex items-center gap-2 flex-wrap">
                  <span
                    className="text-[10px] uppercase tracking-wider font-medium px-2 py-0.5 rounded-full"
                    style={{ backgroundColor: `${color}1A`, color }}
                  >
                    {CATEGORY_LABELS[opportunity.category] ?? opportunity.category}
                  </span>
                </div>
                <button
                  onClick={() => setExpanded((e) => !e)}
                  className="text-left font-display font-semibold text-base mt-1 hover:text-brass-dark transition-colors"
                >
                  {opportunity.title}
                </button>
              </div>
            </div>
            <div className="shrink-0 text-right">
              <div className="font-mono text-2xl font-semibold text-brass-dark leading-none">
                {Math.round(opportunity.priority_score)}
              </div>
              <div className="text-[9px] uppercase tracking-wider text-ink-faint">priority</div>
            </div>
          </div>

          <div className="mt-3 flex flex-wrap gap-x-5 gap-y-1.5">
            <IceMeter label="IMP" value={opportunity.impact} />
            <IceMeter label="CNF" value={opportunity.confidence} />
            <IceMeter label="EFF" value={opportunity.effort} />
          </div>

          {expanded && (
            <div className="mt-4 space-y-3">
              <p className="text-sm text-ink-muted leading-relaxed">{opportunity.problem}</p>

              {opportunity.evidence.length > 0 && (
                <div>
                  <p className="text-[10px] uppercase tracking-wider text-ink-faint mb-1.5">Evidence</p>
                  <ul className="space-y-1">
                    {opportunity.evidence.map((e, i) => (
                      <li key={i} className="evidence-pin text-xs font-mono text-ink-muted leading-relaxed">
                        {e}
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              <div className="bg-paper border border-line rounded-md p-3">
                <p className="text-[10px] uppercase tracking-wider text-ink-faint mb-1">Recommendation</p>
                <p className="text-sm text-ink leading-relaxed">{opportunity.recommendation}</p>
              </div>

              {opportunity.affected_urls.length > 0 && (
                <div className="flex flex-wrap gap-2">
                  {opportunity.affected_urls.slice(0, 4).map((url) => (
                    <a
                      key={url}
                      href={url}
                      target="_blank"
                      rel="noreferrer"
                      className="text-[11px] font-mono text-ink-faint hover:text-brass-dark underline decoration-line underline-offset-2 truncate max-w-[220px]"
                    >
                      {url.replace(/^https?:\/\//, "")}
                    </a>
                  ))}
                </div>
              )}
            </div>
          )}

          {!expanded && <p className="mt-2 text-sm text-ink-muted line-clamp-1">{opportunity.problem}</p>}
        </div>
      </div>
    </div>
  );
}
