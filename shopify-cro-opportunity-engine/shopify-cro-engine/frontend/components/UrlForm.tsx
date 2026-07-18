"use client";

import { FormEvent, useState } from "react";

interface Props {
  onSubmit: (values: { url: string; competitorUrl: string; dailySessions: string }) => void;
  disabled: boolean;
}

export default function UrlForm({ onSubmit, disabled }: Props) {
  const [url, setUrl] = useState("");
  const [competitorUrl, setCompetitorUrl] = useState("");
  const [showCompetitor, setShowCompetitor] = useState(false);
  const [dailySessions, setDailySessions] = useState("");

  function handleSubmit(e: FormEvent) {
    e.preventDefault();
    if (!url.trim()) return;
    onSubmit({ url: url.trim(), competitorUrl: competitorUrl.trim(), dailySessions: dailySessions.trim() });
  }

  return (
    <form onSubmit={handleSubmit} className="w-full max-w-2xl">
      <label className="block text-xs uppercase tracking-[0.14em] text-ink-muted font-medium mb-2">
        Shopify store URL
      </label>
      <div className="flex flex-col sm:flex-row gap-3">
        <input
          type="text"
          required
          placeholder="allbirds.com"
          value={url}
          onChange={(e) => setUrl(e.target.value)}
          disabled={disabled}
          className="flex-1 font-mono text-sm bg-card border border-line rounded-md px-4 py-3 outline-none focus:ring-2 focus:ring-brass/40 focus:border-brass placeholder:text-ink-faint disabled:opacity-60"
        />
        <button
          type="submit"
          disabled={disabled || !url.trim()}
          className="shrink-0 bg-ink text-paper font-display font-semibold text-sm px-6 py-3 rounded-md hover:bg-brass-dark transition-colors disabled:opacity-40 disabled:cursor-not-allowed"
        >
          Run audit
        </button>
      </div>

      <button
        type="button"
        onClick={() => setShowCompetitor((s) => !s)}
        className="mt-4 text-xs font-medium text-ink-muted hover:text-ink underline decoration-line underline-offset-4"
      >
        {showCompetitor ? "− Remove competitor comparison" : "+ Compare against a competitor"}
      </button>

      {showCompetitor && (
        <div className="mt-3">
          <label className="block text-xs uppercase tracking-[0.14em] text-ink-muted font-medium mb-2">
            Competitor Shopify URL
          </label>
          <input
            type="text"
            placeholder="rival-brand.com"
            value={competitorUrl}
            onChange={(e) => setCompetitorUrl(e.target.value)}
            disabled={disabled}
            className="w-full font-mono text-sm bg-card border border-line rounded-md px-4 py-3 outline-none focus:ring-2 focus:ring-brass/40 focus:border-brass placeholder:text-ink-faint disabled:opacity-60"
          />
        </div>
      )}

      <div className="mt-3">
        <label className="block text-xs uppercase tracking-[0.14em] text-ink-muted font-medium mb-2">
          Daily sessions (optional — sharpens experiment duration estimates)
        </label>
        <input
          type="number"
          min="0"
          placeholder="e.g. 4000"
          value={dailySessions}
          onChange={(e) => setDailySessions(e.target.value)}
          disabled={disabled}
          className="w-full sm:w-64 font-mono text-sm bg-card border border-line rounded-md px-4 py-3 outline-none focus:ring-2 focus:ring-brass/40 focus:border-brass placeholder:text-ink-faint disabled:opacity-60"
        />
      </div>
    </form>
  );
}
