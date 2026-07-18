"use client";

import { JobStatus } from "@/lib/types";

const STAGES: { key: JobStatus; label: string }[] = [
  { key: "crawling", label: "Crawling" },
  { key: "analyzing", label: "Analyzing" },
  { key: "comparing", label: "Comparing" },
  { key: "done", label: "Done" },
];

function stageIndex(status: JobStatus): number {
  if (status === "queued") return -1;
  const idx = STAGES.findIndex((s) => s.key === status);
  return idx === -1 ? STAGES.length - 1 : idx;
}

export default function ProgressStages({
  status,
  progressPct,
  message,
  hasCompetitor,
}: {
  status: JobStatus;
  progressPct: number;
  message: string;
  hasCompetitor: boolean;
}) {
  const stages = hasCompetitor ? STAGES : STAGES.filter((s) => s.key !== "comparing");
  const currentIdx = stageIndex(status);

  return (
    <div className="w-full max-w-2xl">
      <div className="flex items-center gap-2 mb-3">
        {stages.map((stage, i) => {
          const isActive = stage.key === status;
          const isPast = i < currentIdx || status === "done";
          return (
            <div key={stage.key} className="flex items-center gap-2 flex-1">
              <div
                className={`h-1.5 flex-1 rounded-full transition-colors ${
                  isPast || isActive ? "bg-brass" : "bg-line"
                }`}
              />
            </div>
          );
        })}
      </div>
      <div className="flex items-baseline justify-between">
        <p className="text-sm text-ink-muted font-mono">{message}</p>
        <p className="text-sm font-mono text-ink-faint">{progressPct}%</p>
      </div>
    </div>
  );
}
