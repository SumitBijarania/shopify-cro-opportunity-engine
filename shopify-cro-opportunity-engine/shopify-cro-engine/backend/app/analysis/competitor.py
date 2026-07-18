"""Runs the same crawl + deterministic scoring pipeline on a competitor URL,
then asks the LLM to produce a structured, evidence-grounded gap analysis
between the two evidence packets."""
from __future__ import annotations

from pydantic import BaseModel

from app.analysis.llm_client import LLMProvider
from app.analysis.prompts import COMPARISON_SYSTEM_PROMPT, build_comparison_user_prompt
from app.analysis.scoring import compute_deterministic_scores
from app.models.schemas import ComparisonGap, CompetitorComparison, ScrapedSite


class _ComparisonLLMResponse(BaseModel):
    gaps: list[ComparisonGap]
    summary: str


async def compare_sites(brand_site: ScrapedSite, competitor_site: ScrapedSite, llm: LLMProvider) -> CompetitorComparison:
    brand_scores, brand_overall = compute_deterministic_scores(brand_site)
    competitor_scores, competitor_overall = compute_deterministic_scores(competitor_site)

    user_prompt = build_comparison_user_prompt(brand_site, brand_scores, competitor_site, competitor_scores)
    llm_response = await llm.generate(COMPARISON_SYSTEM_PROMPT, user_prompt, _ComparisonLLMResponse)

    return CompetitorComparison(
        brand_domain=brand_site.domain,
        competitor_domain=competitor_site.domain,
        brand_overall_score=brand_overall,
        competitor_overall_score=competitor_overall,
        gaps=llm_response.gaps,
        summary=llm_response.summary,
    )
