"""Combines the deterministic rubric (scoring.py) with LLM-generated
opportunities into a single AuditReport. Priority scores are computed here,
not trusted from the model, so ranking behavior is consistent and auditable."""
from __future__ import annotations

import uuid

from app.analysis.llm_client import LLMProvider
from app.analysis.prompts import AUDIT_SYSTEM_PROMPT, build_audit_user_prompt
from app.analysis.scoring import compute_deterministic_scores
from app.models.schemas import AuditLLMResponse, AuditReport, Opportunity, ScrapedSite


def _compute_priority_scores(opportunities: list[Opportunity]) -> None:
    """priority = (impact * confidence) / effort, then min-max normalized to
    0-100 across this report's opportunities so the top item is always ~100
    and scores are comparable within a single audit."""
    if not opportunities:
        return
    raw = [(o.impact * o.confidence) / max(o.effort, 1) for o in opportunities]
    lo, hi = min(raw), max(raw)
    for opp, r in zip(opportunities, raw):
        opp.priority_score = 100.0 if hi == lo else round(100 * (r - lo) / (hi - lo), 1)
    opportunities.sort(key=lambda o: o.priority_score, reverse=True)


async def run_audit(site: ScrapedSite, llm: LLMProvider) -> AuditReport:
    category_scores, overall_score = compute_deterministic_scores(site)

    user_prompt = build_audit_user_prompt(site, category_scores)
    llm_response = await llm.generate(AUDIT_SYSTEM_PROMPT, user_prompt, AuditLLMResponse)

    opportunities = [
        Opportunity(id=str(uuid.uuid4())[:8], **item.model_dump())
        for item in llm_response.opportunities
    ]
    _compute_priority_scores(opportunities)

    top_ids = [o.id for o in opportunities[:5]]

    crawl_summary = {
        "products_sampled": site.merchandising.products_sampled if site.merchandising else 0,
        "collections_sampled": len(site.collections),
        "pdp_pages_sampled": len(site.pdp_samples),
        "shopify_confidence_signals": site.shopify_confidence_signals,
        "crawl_warnings": site.crawl_warnings,
    }

    return AuditReport(
        brand_domain=site.domain,
        overall_cro_score=overall_score,
        category_scores=category_scores,
        opportunities=opportunities,
        top_opportunity_ids=top_ids,
        crawl_summary=crawl_summary,
    )
