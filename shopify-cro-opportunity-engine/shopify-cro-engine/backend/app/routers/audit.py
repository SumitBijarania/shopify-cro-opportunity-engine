from __future__ import annotations

import tempfile

from fastapi import APIRouter, BackgroundTasks, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse

from app import jobs
from app.export.markdown_export import render_markdown
from app.export.pdf_export import render_pdf
from app.models.schemas import AuditJob, AuditRequest

router = APIRouter(prefix="/api/audit", tags=["audit"])


@router.post("", response_model=AuditJob)
async def start_audit(request: AuditRequest, background_tasks: BackgroundTasks) -> AuditJob:
    if not request.url.strip():
        raise HTTPException(400, "A Shopify store URL is required.")
    job = jobs.create_job()
    background_tasks.add_task(jobs.run_pipeline, job.job_id, request)
    return job


@router.get("/{job_id}", response_model=AuditJob)
async def get_audit(job_id: str) -> AuditJob:
    job = jobs.get_job(job_id)
    if not job:
        raise HTTPException(404, "Job not found.")
    return job


@router.get("/{job_id}/export.md", response_class=PlainTextResponse)
async def export_markdown(job_id: str) -> str:
    job = jobs.get_job(job_id)
    if not job or not job.audit:
        raise HTTPException(404, "Audit not ready yet.")
    return render_markdown(job.audit, job.comparison, job.experiment_briefs)


@router.get("/{job_id}/export.pdf")
async def export_pdf(job_id: str) -> FileResponse:
    job = jobs.get_job(job_id)
    if not job or not job.audit:
        raise HTTPException(404, "Audit not ready yet.")
    tmp = tempfile.NamedTemporaryFile(suffix=".pdf", delete=False)
    try:
        render_pdf(job.audit, tmp.name, job.comparison, job.experiment_briefs)
    except RuntimeError as exc:
        raise HTTPException(500, str(exc)) from exc
    filename = f"cro-audit-{job.audit.brand_domain.replace('.', '-')}.pdf"
    return FileResponse(tmp.name, media_type="application/pdf", filename=filename)
