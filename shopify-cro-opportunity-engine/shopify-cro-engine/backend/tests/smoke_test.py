"""
Smoke test: runs every parsing/scoring/export function against the
fixtures with no network calls and no LLM API key required. This is not a
full pytest suite (see tests/ for that structure to extend) - it's a fast
correctness check that the scraper -> scoring -> prompt-building -> export
pipeline holds together end to end, run during development.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.analysis.prompts import build_audit_user_prompt
from app.analysis.scoring import compute_deterministic_scores
from app.export.markdown_export import render_markdown
from app.models.schemas import (
    AuditLLMResponse,
    AuditReport,
    CategoryScore,
    Opportunity,
    ScrapedProduct,
    ScrapedSite,
)
from app.scraper.cart import CART_DRAWER_SIGNATURES  # noqa: F401 (import check)
from app.scraper.collections import ScrapedCollection
from app.scraper.homepage import parse_homepage
from app.scraper.pdp import parse_pdp
from app.scraper.products import compute_merchandising_stats, select_pdp_sample
from tests.fixtures import COLLECTION_HTML, HOMEPAGE_HTML, PDP_HTML, PRODUCTS_JSON


def _parse_products():
    from app.scraper.products import _parse_product

    return [_parse_product(p, "https://trailhead-demo.com") for p in PRODUCTS_JSON["products"]]


def main():
    print("== 1. Homepage parsing ==")
    homepage = parse_homepage("https://trailhead-demo.com", HOMEPAGE_HTML)
    print(homepage.model_dump_json(indent=2))
    assert homepage.hero_headline, "hero headline should be extracted"
    assert homepage.hero_has_cta, "hero CTA should be detected"
    assert homepage.has_announcement_bar, "announcement bar should be detected"
    assert "free shipping" in [s.lower() for s in homepage.trust_badge_signals] or homepage.trust_badge_signals
    assert homepage.has_cart_drawer_markup, "cart drawer markup should be detected"
    assert "judge.me" in homepage.detected_review_apps
    print("PASS\n")

    print("== 2. Catalog parsing + merchandising stats ==")
    products = _parse_products()
    assert len(products) == 3
    assert products[0].image_count == 3
    assert products[1].on_sale is True, "clearance sandal should be flagged on_sale"
    stats = compute_merchandising_stats(products)
    print(stats.model_dump_json(indent=2))
    assert stats.products_sampled == 3
    assert stats.pct_out_of_stock == round(100 / 3, 1)
    assert stats.pct_single_image == round(100 / 3, 1)
    print("PASS\n")

    print("== 3. PDP sample selection (should prioritize sale / single-image / OOS diversity) ==")
    sample = select_pdp_sample(products, 3)
    handles = [p.handle for p in sample]
    print(handles)
    assert "clearance-sandal" in handles, "on-sale + single-image + OOS product should be prioritized into the sample"
    print("PASS\n")

    print("== 4. PDP HTML evidence parsing ==")
    pdp_evidence = parse_pdp("https://trailhead-demo.com/products/mens-trail-runner", PDP_HTML, products[0])
    print(pdp_evidence.model_dump_json(indent=2))
    assert pdp_evidence.has_video
    assert pdp_evidence.has_size_guide
    assert pdp_evidence.has_reviews_widget
    assert pdp_evidence.review_count_visible == 812
    assert pdp_evidence.review_rating_visible == 4.7
    assert pdp_evidence.has_sticky_add_to_cart_markup
    assert pdp_evidence.has_upsell_or_cross_sell
    assert pdp_evidence.has_stock_urgency_copy
    assert "Shop Pay" in pdp_evidence.detected_express_checkout
    assert pdp_evidence.has_breadcrumbs
    print("PASS\n")

    print("== 5. Deterministic scoring rubric ==")
    site = ScrapedSite(
        domain="trailhead-demo.com",
        input_url="trailhead-demo.com",
        is_shopify=True,
        shopify_confidence_signals=["cdn.shopify.com asset host referenced"],
        homepage=homepage,
        collections=[
            ScrapedCollection(
                handle="mens", title="Men's", url="https://trailhead-demo.com/collections/mens",
                product_count=42, has_filters=True, has_sort=True, pagination_type="paged",
                shows_price_on_card=True, shows_compare_at_price_on_card=True,
                shows_review_stars_on_card=False, shows_swatches_on_card=True, has_breadcrumbs=True,
            ),
            ScrapedCollection(
                handle="clearance", title="Clearance", url="https://trailhead-demo.com/collections/clearance",
                product_count=2, has_filters=False, has_sort=False, pagination_type="single_page",
                shows_price_on_card=True, shows_compare_at_price_on_card=True,
                shows_review_stars_on_card=False, shows_swatches_on_card=False, has_breadcrumbs=True,
            ),
        ],
        products=products,
        pdp_samples=[pdp_evidence],
        cart=None,
        merchandising=stats,
    )
    from app.scraper.cart import build_cart_evidence  # ensure import path is valid

    category_scores, overall = compute_deterministic_scores(site)
    for cs in category_scores:
        print(f"{cs.category:15s} {cs.score:6.1f}  ({cs.checks_passed}/{cs.checks_total})")
    print(f"OVERALL: {overall}")
    assert 0 <= overall <= 100
    print("PASS\n")

    print("== 6. Prompt packet builds without error and stays reasonably sized ==")
    prompt = build_audit_user_prompt(site, category_scores)
    print(f"Prompt length: {len(prompt)} chars")
    assert len(prompt) < 20000, "evidence packet should stay compact even with more products"
    print("PASS\n")

    print("== 6b. Gemini schema inliner: $ref/$defs resolution + required/properties consistency ==")
    from app.analysis.llm_client import _inline_and_uppercase_schema
    from app.analysis.competitor import _ComparisonLLMResponse
    from app.models.schemas import ExperimentBriefLLMResponse

    def _assert_required_matches_properties(node, path="root"):
        """Recursively assert every required[] entry exists in that same
        node's properties{}. Regression guard for a real bug: OpportunityLLM
        has a field literally named `title`, which collides with the JSON
        Schema metadata key "title" - an earlier version of the inliner
        stripped it unconditionally and broke this exact invariant."""
        if isinstance(node, dict):
            if "required" in node and "properties" in node:
                for r in node["required"]:
                    assert r in node["properties"], f"{path}: required references missing property '{r}'"
            for k, v in node.items():
                _assert_required_matches_properties(v, f"{path}.{k}")
        elif isinstance(node, list):
            for i, item in enumerate(node):
                _assert_required_matches_properties(item, f"{path}[{i}]")

    for model in [AuditLLMResponse, ExperimentBriefLLMResponse, _ComparisonLLMResponse]:
        schema = _inline_and_uppercase_schema(model)
        assert "$defs" not in schema, f"{model.__name__}: $defs leaked into inlined schema"
        assert "$ref" not in json.dumps(schema), f"{model.__name__}: $ref leaked into inlined schema"
        _assert_required_matches_properties(schema, model.__name__)

    opp_item_schema = _inline_and_uppercase_schema(AuditLLMResponse)["properties"]["opportunities"]["items"]
    assert "title" in opp_item_schema["properties"], "OpportunityLLM.title field was incorrectly stripped"
    assert opp_item_schema["properties"]["title"] == {"type": "STRING"}
    assert "title" in opp_item_schema["required"]
    print("PASS\n")

    print("== 7. Markdown export renders with a fabricated LLM-shaped report ==")
    fake_report = AuditReport(
        brand_domain=site.domain,
        overall_cro_score=overall,
        category_scores=category_scores,
        opportunities=[
            Opportunity(
                id="abc123",
                category="pdp",
                title="Add urgency-free stock messaging consistently",
                problem="Sampled PDP shows scarcity copy ('Only 3 left in stock') without site-wide consistency signals.",
                evidence=["PDP evidence: has_stock_urgency_copy=True, example='Only 3 left in stock'"],
                recommendation="Standardize low-stock messaging across all PDPs once inventory drops below a fixed threshold.",
                impact=6, confidence=7, effort=3,
                affected_urls=["https://trailhead-demo.com/products/mens-trail-runner"],
                priority_score=88.0,
            )
        ],
        top_opportunity_ids=["abc123"],
        crawl_summary={"products_sampled": 3, "collections_sampled": 2, "pdp_pages_sampled": 1},
    )
    md = render_markdown(fake_report)
    assert "Trailhead" not in md  # domain used is trailhead-demo.com, sanity check content presence instead
    assert "Add urgency-free stock messaging consistently" in md
    assert "Priority score:" in md
    print(md[:800])
    print("...\nPASS\n")

    print("ALL SMOKE TESTS PASSED")


if __name__ == "__main__":
    main()
