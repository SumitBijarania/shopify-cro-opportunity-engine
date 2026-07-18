"""
Builds the prompts sent to the LLM. The core design principle: the model
never sees the raw crawl - it sees a compact, structured evidence packet,
and is instructed (repeatedly, and via the schema itself) that every
opportunity's `evidence` field must reference concrete facts from that
packet. This is what keeps output from collapsing into generic "add trust
badges" advice that doesn't reference the actual site.
"""
from __future__ import annotations

import json

from app.models.schemas import CategoryScore, ScrapedSite

AUDIT_SYSTEM_PROMPT = """You are a senior conversion rate optimization (CRO) consultant who has audited \
hundreds of Shopify stores. You are meticulous, evidence-driven, and allergic to generic advice.

Rules you must follow:
1. Every opportunity must be grounded in the evidence packet you're given. The `evidence` field must cite \
specific facts, numbers, or observed states from the packet (e.g. "3 of 6 sampled PDPs have only 1 image" \
or "homepage has no visible trust badges"), never generic statements like "trust badges build confidence."
2. If the evidence packet doesn't support a claim, do not make it. Fewer, well-grounded opportunities beat \
a padded list of generic best practices.
3. Do not repeat the same underlying issue as multiple opportunities.
4. Score every opportunity on three independent 1-10 scales:
   - impact: how much this plausibly moves conversion rate or AOV if fixed, given the evidence
   - confidence: how sure you are, given the evidence quality, that this is really a problem and that the fix works
   - effort: how much engineering/design/content work the fix requires (1 = a copy or config change, \
10 = a major re-platforming effort)
5. Assign each opportunity to exactly one category: homepage, catalog, collections, pdp, cart, or merchandising.
6. Write recommendations that are specific and actionable, not "improve X."
7. Prioritize issues that are common across many pages/products (using the merchandising stats) over \
one-off issues on a single sampled page, unless the one-off is on a high-traffic page like the homepage.
"""

COMPARISON_SYSTEM_PROMPT = """You are a senior CRO consultant producing a competitive gap analysis between \
two Shopify stores using structured evidence packets for each. For every gap you identify, cite the specific \
evidence from each site's packet. Only report gaps you can support with evidence from both packets - if one \
site's evidence doesn't cover a topic, don't speculate about it. Rate each gap by who is ahead: "brand", \
"competitor", or "tie" (tie = both have/lack the feature equally)."""

EXPERIMENT_SYSTEM_PROMPT = """You are a senior CRO consultant writing A/B test experiment briefs for an \
engineering and growth team. Briefs must be specific, testable, and honest about assumptions. The hypothesis \
must follow the form: "If we [specific change], then [specific metric] will [specific direction/magnitude], \
because [evidence-based reasoning]." Do not propose vague variants like "improve the design" - describe \
exactly what changes between control and variant."""


def _product_summary(site: ScrapedSite) -> dict:
    m = site.merchandising
    return {
        "products_sampled": m.products_sampled if m else 0,
        "pct_single_image": m.pct_single_image if m else None,
        "pct_missing_images": m.pct_missing_images if m else None,
        "pct_out_of_stock_but_listed": m.pct_out_of_stock if m else None,
        "pct_on_sale": m.pct_on_sale if m else None,
        "pct_missing_product_type": m.pct_missing_product_type if m else None,
        "pct_missing_tags": m.pct_missing_tags if m else None,
        "pct_thin_description_under_40_words": m.pct_thin_description if m else None,
        "avg_images_per_product": m.avg_images_per_product if m else None,
        "avg_variants_per_product": m.avg_variants_per_product if m else None,
        "duplicate_title_groups": m.duplicate_title_groups if m else None,
        "price_ending_in_99_pct": m.price_ending_99_pct if m else None,
        "example_thin_description_handles": m.example_thin_description_handles if m else [],
        "example_single_image_handles": m.example_single_image_handles if m else [],
        "example_out_of_stock_handles": m.example_out_of_stock_handles if m else [],
    }


def build_evidence_packet(site: ScrapedSite, category_scores: list[CategoryScore]) -> dict:
    """Compact, LLM-friendly evidence packet. Deliberately summarizes rather
    than dumping the full catalog to keep token usage sane on large stores."""
    return {
        "domain": site.domain,
        "is_shopify": site.is_shopify,
        "shopify_signals": site.shopify_confidence_signals,
        "crawl_warnings": site.crawl_warnings,
        "deterministic_category_scores": [
            {"category": c.category, "score": c.score, "checks": c.notes} for c in category_scores
        ],
        "homepage": site.homepage.model_dump() if site.homepage else None,
        "catalog_stats": _product_summary(site),
        "collections": [
            {
                "title": c.title,
                "url": c.url,
                "product_count": c.product_count,
                "product_count_is_floor": c.product_count_is_floor,
                "has_filters": c.has_filters,
                "has_sort": c.has_sort,
                "pagination_type": c.pagination_type,
                "shows_price_on_card": c.shows_price_on_card,
                "shows_compare_at_price_on_card": c.shows_compare_at_price_on_card,
                "shows_review_stars_on_card": c.shows_review_stars_on_card,
                "shows_swatches_on_card": c.shows_swatches_on_card,
                "has_breadcrumbs": c.has_breadcrumbs,
            }
            for c in site.collections
        ],
        "pdp_samples": [p.model_dump() for p in site.pdp_samples],
        "cart": site.cart.model_dump() if site.cart else None,
    }


def build_audit_user_prompt(site: ScrapedSite, category_scores: list[CategoryScore]) -> str:
    packet = build_evidence_packet(site, category_scores)
    return (
        "Here is the evidence packet collected from a live crawl of this Shopify store. "
        "Generate a prioritized list of CRO opportunities (aim for 10-18 opportunities spread across "
        "categories, but only as many as the evidence genuinely supports).\n\n"
        f"EVIDENCE PACKET:\n{json.dumps(packet, indent=2, default=str)}"
    )


def build_comparison_user_prompt(
    brand_site: ScrapedSite,
    brand_scores: list[CategoryScore],
    competitor_site: ScrapedSite,
    competitor_scores: list[CategoryScore],
) -> str:
    brand_packet = build_evidence_packet(brand_site, brand_scores)
    competitor_packet = build_evidence_packet(competitor_site, competitor_scores)
    return (
        "Compare these two evidence packets and identify concrete, evidence-backed gaps between the brand "
        "and its competitor. Focus on differences that plausibly affect conversion rate.\n\n"
        f"BRAND ({brand_site.domain}) EVIDENCE PACKET:\n{json.dumps(brand_packet, indent=2, default=str)}\n\n"
        f"COMPETITOR ({competitor_site.domain}) EVIDENCE PACKET:\n{json.dumps(competitor_packet, indent=2, default=str)}"
    )


def build_experiment_user_prompt(opportunities: list[dict], daily_sessions_estimate: int | None) -> str:
    traffic_note = (
        f"Assume roughly {daily_sessions_estimate} daily sessions to the relevant page(s) when estimating "
        "test duration." if daily_sessions_estimate else
        "No traffic estimate was provided - state sample size assumptions clearly and give a qualitative "
        "duration estimate (e.g. 'typically 2-4 weeks for a PDP-level test') instead of a false-precision number."
    )
    return (
        "For each of the following prioritized CRO opportunities, write a complete A/B test experiment brief.\n"
        f"{traffic_note}\n\n"
        f"OPPORTUNITIES:\n{json.dumps(opportunities, indent=2, default=str)}"
    )
