"use client";

import { useMemo, useState } from "react";
import { Opportunity } from "@/lib/types";
import OpportunityCard from "./OpportunityCard";

const CATEGORY_LABELS: Record<string, string> = {
  homepage: "Homepage",
  catalog: "Catalog",
  collections: "Collections",
  pdp: "Product Pages",
  cart: "Cart & Checkout",
  merchandising: "Merchandising",
};

export default function OpportunityList({ opportunities }: { opportunities: Opportunity[] }) {
  const [filter, setFilter] = useState<string>("all");

  const categoriesPresent = useMemo(() => {
    const set = new Set(opportunities.map((o) => o.category));
    return Array.from(set);
  }, [opportunities]);

  const filtered = filter === "all" ? opportunities : opportunities.filter((o) => o.category === filter);

  return (
    <div>
      <div className="flex items-center justify-between mb-4">
        <h2 className="font-display font-semibold text-lg">Prioritized Opportunities</h2>
        <p className="text-xs font-mono text-ink-faint">ranked by (impact × confidence) / effort</p>
      </div>

      <div className="flex flex-wrap gap-2 mb-5">
        <button
          onClick={() => setFilter("all")}
          className={`text-xs px-3 py-1.5 rounded-full border transition-colors ${
            filter === "all" ? "bg-ink text-paper border-ink" : "border-line text-ink-muted hover:border-ink"
          }`}
        >
          All ({opportunities.length})
        </button>
        {categoriesPresent.map((cat) => {
          const count = opportunities.filter((o) => o.category === cat).length;
          return (
            <button
              key={cat}
              onClick={() => setFilter(cat)}
              className={`text-xs px-3 py-1.5 rounded-full border transition-colors ${
                filter === cat ? "bg-ink text-paper border-ink" : "border-line text-ink-muted hover:border-ink"
              }`}
            >
              {CATEGORY_LABELS[cat] ?? cat} ({count})
            </button>
          );
        })}
      </div>

      <div className="space-y-3">
        {filtered.map((opp) => (
          <OpportunityCard key={opp.id} opportunity={opp} rank={opportunities.indexOf(opp) + 1} />
        ))}
        {filtered.length === 0 && (
          <p className="text-sm text-ink-faint py-8 text-center">No opportunities in this category.</p>
        )}
      </div>
    </div>
  );
}
