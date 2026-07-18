"use client";

import { exportMarkdownUrl, exportPdfUrl } from "@/lib/api";

export default function ExportBar({ jobId }: { jobId: string }) {
  return (
    <div className="flex gap-3">
      <a
        href={exportPdfUrl(jobId)}
        className="text-xs font-medium px-3 py-2 rounded-md border border-line hover:border-ink transition-colors"
      >
        Export PDF
      </a>
      <a
        href={exportMarkdownUrl(jobId)}
        download
        className="text-xs font-medium px-3 py-2 rounded-md border border-line hover:border-ink transition-colors"
      >
        Export Markdown
      </a>
    </div>
  );
}
