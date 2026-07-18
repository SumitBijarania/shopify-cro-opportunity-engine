"""
In-memory job store + the background pipeline that ties crawling, scoring,
LLM analysis, competitor comparison, and experiment briefs together.

This is intentionally simple (a process-local dict, an asyncio background
task) rather than Redis/Celery, since this is a single-instance dev/demo
tool. Swap `JOBS` for a real queue + store before running this multi-worker
or in production.
"""
from __future__ import annotations

import uuid

from app.analysis.audit_engine import run_audit
from app.analysis.competitor import compare_sites
from app.analysis.experiments import generate_experiment_briefs
from app.analysis.llm_client import get_llm_provider
from app.config import Settings, get_settings
from app.models.schemas import AuditJob, AuditRequest
from app.scraper.orchestrator import crawl_site

JOBS: dict[str, AuditJob] = {}


def create_job() -> AuditJob:
    job = AuditJob(job_id=str(uuid.uuid4()))
    JOBS[job.job_id] = job
    return job


def get_job(job_id: str) -> AuditJob | None:
    return JOBS.get(job_id)


async def run_pipeline(job_id: str, request: AuditRequest) -> None:
    job = JOBS[job_id]
    settings: Settings = get_settings()

    try:
        llm = get_llm_provider(settings)

        job.status = "crawling"

        async def brand_progress(pct: int, message: str):
            job.progress_pct = int(pct * 0.45) if not request.competitor_url else int(pct * 0.3)
            job.message = message

        brand_site = await crawl_site(request.url, settings, brand_progress)

        job.status = "analyzing"
        job.message = "Running CRO analysis"
        job.progress_pct = 50 if not request.competitor_url else 35
        job.audit = await run_audit(brand_site, llm)

        if request.competitor_url:
            job.status = "crawling"
            job.message = f"Crawling competitor {request.competitor_url}"

            async def competitor_progress(pct: int, message: str):
                job.progress_pct = 45 + int(pct * 0.25)
                job.message = f"Competitor: {message}"

            competitor_site = await crawl_site(request.competitor_url, settings, competitor_progress)

            job.status = "analyzing"
            job.message = "Analyzing competitor"
            job.progress_pct = 75
            job.competitor_audit = await run_audit(competitor_site, llm)

            job.status = "comparing"
            job.message = "Building competitive gap analysis"
            job.progress_pct = 85
            job.comparison = await compare_sites(brand_site, competitor_site, llm)

        if request.generate_experiment_briefs and job.audit and job.audit.opportunities:
            job.status = "analyzing"
            job.message = "Drafting experiment briefs for top opportunities"
            job.progress_pct = 92
            job.experiment_briefs = await generate_experiment_briefs(
                job.audit.opportunities, llm, request.daily_sessions_estimate
            )

        job.status = "done"
        job.progress_pct = 100
        job.message = "Audit complete"

    except Exception as exc:  # noqa: BLE001
        job.status = "error"
        job.error = str(exc)
        job.message = f"Failed: {exc}"
