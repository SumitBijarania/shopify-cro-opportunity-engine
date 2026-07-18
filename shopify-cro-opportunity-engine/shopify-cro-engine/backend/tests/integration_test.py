"""
Exercises app.jobs.run_pipeline end to end - status transitions, competitor
flow, experiment brief generation - with crawl_site() and the LLM provider
mocked out. This catches wiring bugs (wrong field names, await mismatches,
None-handling) that the pure-function smoke test above can't reach.
"""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import jobs
from app.models.schemas import (
    AuditLLMResponse,
    AuditRequest,
    ComparisonGap,
    ExperimentBriefLLM,
    ExperimentBriefLLMResponse,
    MerchandisingStats,
    OpportunityLLM,
    ScrapedSite,
)
from app.scraper.homepage import parse_homepage
from tests.fixtures import HOMEPAGE_HTML


class FakeLLM:
    """Returns a schema-appropriate canned response based on which pydantic
    model it's asked to produce, so one fake works for audit + comparison +
    experiment-brief calls without any real API key."""

    async def generate(self, system, user, schema_model):
        name = schema_model.__name__
        if name == "AuditLLMResponse":
            return AuditLLMResponse(
                opportunities=[
                    OpportunityLLM(
                        category="pdp",
                        title="Sampled PDPs under-use gallery imagery",
                        problem="Average PDP image count is low relative to best-practice.",
                        evidence=["avg_images_per_product below 3 in catalog_stats"],
                        recommendation="Add lifestyle + detail shots to reach 4+ images per PDP.",
                        impact=7, confidence=6, effort=4,
                        affected_urls=[],
                    ),
                    OpportunityLLM(
                        category="cart",
                        title="No express checkout detected",
                        problem="No Shop Pay / Apple Pay / PayPal button detected on sampled pages.",
                        evidence=["cart.detected_express_checkout is empty"],
                        recommendation="Enable Shopify accelerated checkout buttons.",
                        impact=8, confidence=8, effort=2,
                        affected_urls=[],
                    ),
                ]
            )
        if name == "_ComparisonLLMResponse" or "Comparison" in name:
            return schema_model(
                gaps=[
                    ComparisonGap(
                        topic="Express checkout",
                        brand_state="No express checkout detected",
                        competitor_state="Shop Pay detected on PDP",
                        who_is_better="competitor",
                        evidence=["brand cart.detected_express_checkout=[]", "competitor cart.detected_express_checkout=['Shop Pay']"],
                    )
                ],
                summary="Competitor edges ahead primarily on checkout friction; catalogs are comparable otherwise.",
            )
        if name == "ExperimentBriefLLMResponse":
            import json as _json
            real_id = "placeholder"
            marker = "OPPORTUNITIES:\n"
            if marker in user:
                try:
                    payload = _json.loads(user.split(marker, 1)[1])
                    real_id = payload[0]["id"]
                except Exception:
                    pass
            return ExperimentBriefLLMResponse(
                briefs=[
                    ExperimentBriefLLM(
                        opportunity_id=real_id,
                        title="Enable express checkout",
                        hypothesis="If we add Shop Pay and PayPal buttons to the PDP buy box, then add-to-cart-to-purchase rate will increase, because express checkout removes form-fill friction that sampled PDPs currently require.",
                        control_description="Current PDP with standard 'Add to cart' only.",
                        variant_description="Same PDP with Shop Pay + PayPal buttons rendered above the fold in the buy box.",
                        primary_metric="Checkout conversion rate",
                        guardrail_metrics=["Average order value", "Return rate"],
                        success_criteria="Statistically significant lift in checkout conversion rate at 95% confidence with no AOV regression.",
                        risks=["Express checkout fees", "Potential display issues on older mobile browsers"],
                        implementation_notes="Enable via Shopify admin > Payments; theme may need buy-box template update.",
                    )
                ]
            )
        raise AssertionError(f"FakeLLM got an unexpected schema: {name}")


async def fake_crawl_site(url, settings, progress_cb=None):
    if progress_cb:
        await progress_cb(50, f"(fake) crawling {url}")
    homepage = parse_homepage(f"https://{url}", HOMEPAGE_HTML)
    return ScrapedSite(
        domain=url,
        input_url=url,
        is_shopify=True,
        shopify_confidence_signals=["cdn.shopify.com asset host referenced"],
        homepage=homepage,
        collections=[],
        products=[],
        pdp_samples=[],
        cart=None,
        merchandising=MerchandisingStats(products_sampled=5, avg_images_per_product=1.5, pct_out_of_stock=2.0),
    )


async def main():
    jobs.crawl_site = fake_crawl_site  # patch the name used inside jobs.py's module namespace
    jobs.get_llm_provider = lambda settings: FakeLLM()

    print("== Case A: brand-only audit, with experiment briefs ==")
    job = jobs.create_job()
    request = AuditRequest(url="trailhead-demo.com", generate_experiment_briefs=True, daily_sessions_estimate=4000)
    await jobs.run_pipeline(job.job_id, request)

    assert job.status == "done", job.error
    assert job.audit is not None
    assert len(job.audit.opportunities) == 2
    assert job.audit.opportunities[0].priority_score >= job.audit.opportunities[1].priority_score
    assert job.comparison is None
    assert len(job.experiment_briefs) == 1
    eb = job.experiment_briefs[0]
    assert eb.estimated_sample_size_per_variant and eb.estimated_sample_size_per_variant > 0
    assert eb.estimated_duration_days and eb.estimated_duration_days > 0
    print(f"overall_cro_score={job.audit.overall_cro_score}")
    print(f"top opportunity: {job.audit.opportunities[0].title} (priority={job.audit.opportunities[0].priority_score})")
    print(f"experiment brief sample size/variant={eb.estimated_sample_size_per_variant}, duration_days={eb.estimated_duration_days}")
    print("PASS\n")

    print("== Case B: brand + competitor comparison ==")
    job2 = jobs.create_job()
    request2 = AuditRequest(
        url="trailhead-demo.com",
        competitor_url="rival-trail.com",
        generate_experiment_briefs=False,
    )
    await jobs.run_pipeline(job2.job_id, request2)

    assert job2.status == "done", job2.error
    assert job2.competitor_audit is not None
    assert job2.comparison is not None
    assert job2.comparison.brand_domain == "trailhead-demo.com"
    assert job2.comparison.competitor_domain == "rival-trail.com"
    assert len(job2.comparison.gaps) == 1
    assert job2.experiment_briefs == []
    print(f"comparison summary: {job2.comparison.summary}")
    print("PASS\n")

    print("== Case C: error handling (crawl raises) ==")

    async def broken_crawl(url, settings, progress_cb=None):
        raise RuntimeError("simulated network failure")

    jobs.crawl_site = broken_crawl
    job3 = jobs.create_job()
    await jobs.run_pipeline(job3.job_id, AuditRequest(url="unreachable-store.com"))
    assert job3.status == "error"
    assert "simulated network failure" in job3.error
    print(f"job3.status={job3.status}, error={job3.error}")
    print("PASS\n")

    print("ALL INTEGRATION TESTS PASSED")


if __name__ == "__main__":
    asyncio.run(main())
