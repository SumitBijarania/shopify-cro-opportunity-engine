"""
Deterministic, checklist-based scoring. This is intentionally NOT delegated
to the LLM: category and overall scores should be reproducible given the
same crawl, and defensible in a client meeting ("here's exactly why you
scored 61 on PDP"). The LLM's job (see analysis/audit_engine.py) is to turn
this same evidence into prioritized, written-up opportunities with ICE
scores - a qualitative layer on top of this quantitative one.

Each check returns True (pass), False (fail), or None (not applicable /
insufficient data), and None checks are excluded from that category's
denominator rather than counted against the score.
"""
from __future__ import annotations

from app.models.schemas import CategoryScore, ScrapedSite

CheckResult = tuple[str, bool | None]


def _pct_true(values: list[bool | None], threshold: float = 0.5) -> bool | None:
    known = [v for v in values if v is not None]
    if not known:
        return None
    return (sum(known) / len(known)) >= threshold


def _score_category(category: str, checks: list[CheckResult]) -> CategoryScore:
    applicable = [(label, result) for label, result in checks if result is not None]
    total = len(applicable)
    passed = sum(1 for _, result in applicable if result)
    score = round(100 * passed / total, 1) if total else 0.0
    notes = [f"{'✓' if result else '✗'} {label}" for label, result in applicable]
    return CategoryScore(category=category, score=score, checks_passed=passed, checks_total=total, notes=notes)


def _homepage_checks(site: ScrapedSite) -> list[CheckResult]:
    h = site.homepage
    if not h:
        return [("Homepage evidence collected", None)]
    return [
        ("Hero has a clear headline", bool(h.hero_headline)),
        ("Hero pairs headline with a visible CTA", h.hero_has_cta),
        ("Site search is available", h.has_search),
        ("Primary nav isn't overloaded (\u22648 top-level items)", 0 < h.nav_top_level_count <= 8),
        ("At least one trust signal near the fold", len(h.trust_badge_signals) > 0),
        ("Social proof present on homepage", len(h.social_proof_signals) > 0),
        ("Shipping threshold or promo communicated up top", h.has_announcement_bar or bool(h.free_shipping_threshold_text)),
        ("Meta description present and substantive", len(h.meta_description) > 50),
    ]


def _catalog_checks(site: ScrapedSite) -> list[CheckResult]:
    m = site.merchandising
    if not m or m.products_sampled == 0:
        return [("Catalog data collected", None)]
    return [
        ("Missing-image products are rare (<5%)", m.pct_missing_images < 5),
        ("Single-image products are uncommon (<20%)", m.pct_single_image < 20),
        ("Average \u22653 images per product", m.avg_images_per_product >= 3),
        ("Thin product descriptions are uncommon (<25%)", m.pct_thin_description < 25),
        ("Product type populated (<10% missing)", m.pct_missing_product_type < 10),
        ("Tags populated (<20% missing)", m.pct_missing_tags < 20),
        ("No duplicate product titles", m.duplicate_title_groups == 0),
    ]


def _collections_checks(site: ScrapedSite) -> list[CheckResult]:
    cols = site.collections
    if not cols:
        return [("Collection data collected", None)]
    thin = [c for c in cols if c.product_count is not None and c.product_count < 4]
    thin_rate_ok = (len(thin) / len(cols)) < 0.2 if cols else None
    return [
        ("Faceted filtering available on most collections", _pct_true([c.has_filters for c in cols])),
        ("Sort control available on most collections", _pct_true([c.has_sort for c in cols])),
        ("Thin collections (<4 products) are uncommon", thin_rate_ok),
        ("Price visible on product cards", _pct_true([c.shows_price_on_card for c in cols])),
        ("Sale pricing visible on product cards", _pct_true([c.shows_compare_at_price_on_card for c in cols])),
        ("Breadcrumbs present on collection pages", _pct_true([c.has_breadcrumbs for c in cols])),
    ]


def _pdp_checks(site: ScrapedSite) -> list[CheckResult]:
    samples = site.pdp_samples
    if not samples:
        return [("PDP samples collected", None)]
    return [
        ("Average \u22654 gallery images on PDPs", (sum(p.image_count for p in samples) / len(samples)) >= 4),
        ("Reviews widget present", _pct_true([p.has_reviews_widget for p in samples])),
        ("Trust signals appear near the buy box", _pct_true([p.has_trust_badges_near_buybox for p in samples])),
        ("Shipping/returns info visible on PDP", _pct_true([p.has_shipping_returns_info_visible for p in samples])),
        ("Upsell / cross-sell module present", _pct_true([p.has_upsell_or_cross_sell for p in samples])),
        ("Breadcrumbs present on PDP", _pct_true([p.has_breadcrumbs for p in samples])),
        ("Size guide present where variants suggest sizing", _pct_true([p.has_size_guide for p in samples if p.variant_option_count > 0])),
    ]


def _cart_checks(site: ScrapedSite) -> list[CheckResult]:
    c = site.cart
    if not c:
        return [("Cart evidence collected", None)]
    return [
        ("Free shipping progress bar present", c.has_free_shipping_bar_markup),
        ("At least one express checkout option detected", len(c.detected_express_checkout) > 0),
        ("Discount code field present", c.has_discount_code_field_markup),
        ("AJAX cart endpoint responsive", c.ajax_cart_endpoint_responsive),
    ]


def _merchandising_checks(site: ScrapedSite) -> list[CheckResult]:
    m = site.merchandising
    cols = site.collections
    if not m or m.products_sampled == 0:
        return [("Merchandising data collected", None)]
    thin = [c for c in cols if c.product_count is not None and c.product_count < 4]
    thin_rate_ok = (len(thin) / len(cols)) < 0.2 if cols else None
    price_consistency = max(m.price_ending_99_pct, 100 - m.price_ending_99_pct) >= 70
    return [
        ("Out-of-stock products rarely left listed (<8%)", m.pct_out_of_stock < 8),
        ("Thin collections are uncommon", thin_rate_ok),
        ("Pricing convention looks intentional/consistent", price_consistency),
    ]


CATEGORY_BUILDERS = {
    "homepage": _homepage_checks,
    "catalog": _catalog_checks,
    "collections": _collections_checks,
    "pdp": _pdp_checks,
    "cart": _cart_checks,
    "merchandising": _merchandising_checks,
}


def compute_deterministic_scores(site: ScrapedSite) -> tuple[list[CategoryScore], float]:
    category_scores = [_score_category(cat, builder(site)) for cat, builder in CATEGORY_BUILDERS.items()]
    scored = [c for c in category_scores if c.checks_total > 0]
    overall = round(sum(c.score for c in scored) / len(scored), 1) if scored else 0.0
    return category_scores, overall
