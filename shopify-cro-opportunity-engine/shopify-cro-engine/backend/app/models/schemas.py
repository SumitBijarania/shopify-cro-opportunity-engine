"""
Pydantic models shared across the scraper, analysis engine, export layer,
and the FastAPI routers. Two families of models live here:

1. Evidence models (Scraped*) - structured facts pulled directly off the
   target site. These are never invented by the LLM; they're the "ground
   truth" the LLM is required to cite against.
2. Audit models (Opportunity, AuditReport, ExperimentBrief, ...) - the
   output of the analysis engine, partly deterministic (category scores)
   and partly LLM-generated (opportunities), always traceable back to
   evidence.
"""
from __future__ import annotations

import time
from typing import Literal, Optional

from pydantic import BaseModel, Field

Category = Literal["homepage", "catalog", "collections", "pdp", "cart", "merchandising"]


# ---------------------------------------------------------------------------
# Evidence: catalog / products
# ---------------------------------------------------------------------------

class ProductVariant(BaseModel):
    id: int
    title: str
    price: float
    available: bool = True
    sku: Optional[str] = None


class ScrapedProduct(BaseModel):
    id: int
    handle: str
    title: str
    product_type: str = ""
    vendor: str = ""
    tags: list[str] = Field(default_factory=list)
    price_min: float = 0.0
    price_max: float = 0.0
    compare_at_price_min: Optional[float] = None
    currency: str = "USD"
    image_count: int = 0
    variant_count: int = 0
    option_count: int = 0
    available: bool = True
    description_word_count: int = 0
    created_at: Optional[str] = None
    updated_at: Optional[str] = None
    url: str = ""

    @property
    def on_sale(self) -> bool:
        return bool(self.compare_at_price_min and self.compare_at_price_min > self.price_min)


class MerchandisingStats(BaseModel):
    """Catalog-wide, deterministically computed stats. This is what makes
    the merchandising section evidence-based instead of generic advice."""
    products_sampled: int = 0
    pct_single_image: float = 0.0
    pct_missing_images: float = 0.0
    pct_out_of_stock: float = 0.0
    pct_on_sale: float = 0.0
    pct_missing_product_type: float = 0.0
    pct_missing_tags: float = 0.0
    pct_thin_description: float = 0.0  # < 40 words
    avg_images_per_product: float = 0.0
    avg_variants_per_product: float = 0.0
    duplicate_title_groups: int = 0
    price_ending_99_pct: float = 0.0
    example_thin_description_handles: list[str] = Field(default_factory=list)
    example_single_image_handles: list[str] = Field(default_factory=list)
    example_out_of_stock_handles: list[str] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Evidence: collections
# ---------------------------------------------------------------------------

class ScrapedCollection(BaseModel):
    handle: str
    title: str
    url: str
    product_count: Optional[int] = None  # None if uncertain (e.g. capped at API limit)
    product_count_is_floor: bool = False  # True if product_count hit the pagination cap
    description_word_count: int = 0
    has_filters: Optional[bool] = None
    has_sort: Optional[bool] = None
    pagination_type: Literal["paged", "infinite_scroll", "load_more", "unknown", "single_page"] = "unknown"
    shows_price_on_card: Optional[bool] = None
    shows_compare_at_price_on_card: Optional[bool] = None
    shows_review_stars_on_card: Optional[bool] = None
    shows_swatches_on_card: Optional[bool] = None
    has_breadcrumbs: Optional[bool] = None


# ---------------------------------------------------------------------------
# Evidence: homepage
# ---------------------------------------------------------------------------

class HomepageEvidence(BaseModel):
    url: str
    title: str = ""
    meta_description: str = ""
    hero_headline: str = ""
    hero_has_cta: bool = False
    hero_cta_text: str = ""
    nav_top_level_count: int = 0
    has_search: bool = False
    has_announcement_bar: bool = False
    announcement_text: str = ""
    free_shipping_threshold_text: str = ""
    has_newsletter_popup_markup: bool = False
    trust_badge_signals: list[str] = Field(default_factory=list)
    social_proof_signals: list[str] = Field(default_factory=list)
    product_links_above_fold_estimate: int = 0
    detected_review_apps: list[str] = Field(default_factory=list)
    detected_express_checkout: list[str] = Field(default_factory=list)
    has_cart_drawer_markup: bool = False


# ---------------------------------------------------------------------------
# Evidence: PDP
# ---------------------------------------------------------------------------

class PDPEvidence(BaseModel):
    handle: str
    url: str
    title: str = ""
    price: float = 0.0
    compare_at_price: Optional[float] = None
    image_count: int = 0
    has_video: bool = False
    has_size_guide: bool = False
    has_reviews_widget: bool = False
    review_count_visible: Optional[int] = None
    review_rating_visible: Optional[float] = None
    has_sticky_add_to_cart_markup: bool = False
    has_trust_badges_near_buybox: bool = False
    has_upsell_or_cross_sell: bool = False
    has_stock_urgency_copy: bool = False
    urgency_copy_examples: list[str] = Field(default_factory=list)
    has_shipping_returns_info_visible: bool = False
    has_breadcrumbs: bool = False
    variant_option_count: int = 0
    description_word_count: int = 0
    detected_express_checkout: list[str] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Evidence: cart
# ---------------------------------------------------------------------------

class CartEvidence(BaseModel):
    cart_type: Literal["drawer", "page", "unknown"] = "unknown"
    has_free_shipping_bar_markup: bool = False
    free_shipping_threshold_text: str = ""
    has_upsell_markup: bool = False
    detected_express_checkout: list[str] = Field(default_factory=list)
    has_discount_code_field_markup: bool = False
    ajax_cart_endpoint_responsive: bool = False


# ---------------------------------------------------------------------------
# Full site snapshot
# ---------------------------------------------------------------------------

class ScrapedSite(BaseModel):
    domain: str
    input_url: str
    is_shopify: bool = True
    shopify_confidence_signals: list[str] = Field(default_factory=list)
    theme_hint: Optional[str] = None
    homepage: Optional[HomepageEvidence] = None
    collections: list[ScrapedCollection] = Field(default_factory=list)
    products: list[ScrapedProduct] = Field(default_factory=list)
    pdp_samples: list[PDPEvidence] = Field(default_factory=list)
    cart: Optional[CartEvidence] = None
    merchandising: Optional[MerchandisingStats] = None
    crawl_warnings: list[str] = Field(default_factory=list)
    crawled_at: float = Field(default_factory=time.time)
    total_product_count_estimate: Optional[int] = None


# ---------------------------------------------------------------------------
# Audit output
# ---------------------------------------------------------------------------

class OpportunityLLM(BaseModel):
    """Shape the LLM is asked to produce. No id / priority_score - those
    are assigned deterministically by our own code, not trusted from the model."""
    category: Category
    title: str
    problem: str
    evidence: list[str] = Field(default_factory=list, description="Specific facts pulled from the evidence packet, not generic claims")
    recommendation: str
    impact: int = Field(ge=1, le=10)
    confidence: int = Field(ge=1, le=10)
    effort: int = Field(ge=1, le=10)
    affected_urls: list[str] = Field(default_factory=list)


class AuditLLMResponse(BaseModel):
    opportunities: list[OpportunityLLM]


class Opportunity(OpportunityLLM):
    id: str
    priority_score: float = 0.0


class CategoryScore(BaseModel):
    category: Category
    score: float  # 0-100, deterministic rubric
    checks_passed: int
    checks_total: int
    notes: list[str] = Field(default_factory=list)


class AuditReport(BaseModel):
    brand_domain: str
    overall_cro_score: float
    category_scores: list[CategoryScore]
    opportunities: list[Opportunity]
    top_opportunity_ids: list[str]
    crawl_summary: dict = Field(default_factory=dict)
    generated_at: float = Field(default_factory=time.time)


class ExperimentBriefLLM(BaseModel):
    opportunity_id: str
    title: str
    hypothesis: str
    control_description: str
    variant_description: str
    primary_metric: str
    guardrail_metrics: list[str] = Field(default_factory=list)
    success_criteria: str
    risks: list[str] = Field(default_factory=list)
    implementation_notes: str = ""


class ExperimentBriefLLMResponse(BaseModel):
    briefs: list[ExperimentBriefLLM]


class ExperimentBrief(BaseModel):
    opportunity_id: str
    title: str
    hypothesis: str  # "If we [change], then [metric] will [effect], because [evidence/reasoning]"
    control_description: str
    variant_description: str
    primary_metric: str
    guardrail_metrics: list[str] = Field(default_factory=list)
    estimated_baseline_conversion_rate: Optional[float] = None
    estimated_sample_size_per_variant: Optional[int] = None
    estimated_duration_days: Optional[int] = None
    success_criteria: str
    risks: list[str] = Field(default_factory=list)
    implementation_notes: str = ""


class ComparisonGap(BaseModel):
    topic: str
    brand_state: str
    competitor_state: str
    who_is_better: Literal["brand", "competitor", "tie"]
    evidence: list[str] = Field(default_factory=list)


class CompetitorComparison(BaseModel):
    brand_domain: str
    competitor_domain: str
    brand_overall_score: float
    competitor_overall_score: float
    gaps: list[ComparisonGap]
    summary: str


# ---------------------------------------------------------------------------
# API job models
# ---------------------------------------------------------------------------

class AuditRequest(BaseModel):
    url: str
    competitor_url: Optional[str] = None
    generate_experiment_briefs: bool = True
    daily_sessions_estimate: Optional[int] = Field(
        default=None, description="Optional traffic estimate to compute experiment test duration"
    )


JobStatus = Literal["queued", "crawling", "analyzing", "comparing", "done", "error"]


class AuditJob(BaseModel):
    job_id: str
    status: JobStatus = "queued"
    progress_pct: int = 0
    message: str = "Queued"
    audit: Optional[AuditReport] = None
    competitor_audit: Optional[AuditReport] = None
    comparison: Optional[CompetitorComparison] = None
    experiment_briefs: list[ExperimentBrief] = Field(default_factory=list)
    error: Optional[str] = None
    created_at: float = Field(default_factory=time.time)
