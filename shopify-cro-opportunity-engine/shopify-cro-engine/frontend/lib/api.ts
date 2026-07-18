import { AuditJob, AuditRequest } from "./types";

export const API_BASE = process.env.NEXT_PUBLIC_API_BASE || "http://localhost:8000";

export async function startAudit(request: AuditRequest): Promise<AuditJob> {
  const res = await fetch(`${API_BASE}/api/audit`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(request),
  });
  if (!res.ok) {
    const detail = await res.text();
    throw new Error(`Failed to start audit: ${detail}`);
  }
  return res.json();
}

export async function getAudit(jobId: string): Promise<AuditJob> {
  const res = await fetch(`${API_BASE}/api/audit/${jobId}`);
  if (!res.ok) {
    throw new Error(`Failed to fetch audit status (${res.status})`);
  }
  return res.json();
}

export function exportMarkdownUrl(jobId: string): string {
  return `${API_BASE}/api/audit/${jobId}/export.md`;
}

export function exportPdfUrl(jobId: string): string {
  return `${API_BASE}/api/audit/${jobId}/export.pdf`;
}
