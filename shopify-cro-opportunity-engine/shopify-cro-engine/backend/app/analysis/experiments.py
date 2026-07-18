"""
Generates A/B test experiment briefs for the top-priority opportunities.

Sample size and duration are computed deterministically with a standard
two-proportion z-test formula - we do not ask the LLM to do arithmetic.
The LLM's job is the qualitative brief: hypothesis, control/variant
description, guardrails, risks, and success criteria, all grounded in the
same opportunity evidence used in the main audit.
"""
from __future__ import annotations

import math

from app.analysis.llm_client import LLMProvider
from app.analysis.prompts import EXPERIMENT_SYSTEM_PROMPT, build_experiment_user_prompt
from app.models.schemas import ExperimentBrief, ExperimentBriefLLMResponse, Opportunity

Z_ALPHA_95 = 1.959963985  # two-sided, alpha=0.05
Z_BETA_80 = 0.841621234  # power=0.80

# Rough, clearly-labeled default baseline rates per funnel stage, used only
# when the user doesn't supply real analytics. A real deployment should let
# the user override these per experiment.
DEFAULT_BASELINE_RATES = {
    "homepage": 0.40,       # homepage -> collection/PDP click-through
    "collections": 0.25,    # collection -> PDP click-through
    "pdp": 0.08,             # PDP -> add-to-cart
    "cart": 0.60,             # cart -> checkout started
    "catalog": 0.025,        # session -> purchase (catalog-wide issues)
    "merchandising": 0.025,  # session -> purchase (catalog-wide issues)
}


def sample_size_two_proportion(baseline_rate: float, relative_mde: float) -> int:
    p1 = baseline_rate
    p2 = min(baseline_rate * (1 + relative_mde), 0.999)
    denom = (p2 - p1) ** 2
    if denom <= 0:
        return 0
    numerator = (Z_ALPHA_95 + Z_BETA_80) ** 2 * (p1 * (1 - p1) + p2 * (1 - p2))
    return math.ceil(numerator / denom)


def _relative_mde_for_impact(impact: int) -> float:
    """Higher-impact hypotheses are assumed to target a larger detectable
    lift, which is both realistic (bigger changes -> bigger expected effect)
    and keeps sample sizes from exploding for every single opportunity."""
    return round(0.05 + (impact / 10) * 0.15, 3)  # ranges 6.5% - 20%


def estimate_duration_days(sample_size_per_variant: int, daily_sessions_estimate: int | None) -> int | None:
    if not daily_sessions_estimate or daily_sessions_estimate <= 0 or sample_size_per_variant <= 0:
        return None
    total_needed = sample_size_per_variant * 2  # control + variant
    return max(1, math.ceil(total_needed / daily_sessions_estimate))


def _compute_stats(opp: Opportunity, daily_sessions_estimate: int | None) -> dict:
    baseline = DEFAULT_BASELINE_RATES.get(opp.category, 0.03)
    mde = _relative_mde_for_impact(opp.impact)
    n = sample_size_two_proportion(baseline, mde)
    duration = estimate_duration_days(n, daily_sessions_estimate)
    return {
        "estimated_baseline_conversion_rate": baseline,
        "estimated_sample_size_per_variant": n,
        "estimated_duration_days": duration,
    }


async def generate_experiment_briefs(
    opportunities: list[Opportunity],
    llm: LLMProvider,
    daily_sessions_estimate: int | None = None,
    top_n: int = 5,
) -> list[ExperimentBrief]:
    top = opportunities[:top_n]
    if not top:
        return []

    payload = [o.model_dump() for o in top]
    user_prompt = build_experiment_user_prompt(payload, daily_sessions_estimate)
    llm_response = await llm.generate(EXPERIMENT_SYSTEM_PROMPT, user_prompt, ExperimentBriefLLMResponse)

    stats_by_id = {o.id: _compute_stats(o, daily_sessions_estimate) for o in top}

    briefs = []
    for brief in llm_response.briefs:
        stats = stats_by_id.get(brief.opportunity_id, {})
        briefs.append(
            ExperimentBrief(
                **brief.model_dump(),
                estimated_baseline_conversion_rate=stats.get("estimated_baseline_conversion_rate"),
                estimated_sample_size_per_variant=stats.get("estimated_sample_size_per_variant"),
                estimated_duration_days=stats.get("estimated_duration_days"),
            )
        )
    return briefs
