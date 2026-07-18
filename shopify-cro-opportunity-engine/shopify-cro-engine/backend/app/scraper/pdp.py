"""Parses a rendered product page for conversion-relevant DOM evidence that
/products.json can't tell us (galleries, reviews widgets, urgency copy,
sticky add-to-cart markup, trust badges near the buy box, upsells)."""
from __future__ import annotations

import re

from app.models.schemas import PDPEvidence, ScrapedProduct
from app.scraper.homepage import EXPRESS_CHECKOUT_SIGNATURES, REVIEW_APP_SIGNATURES, detect_signatures
from app.scraper.shopify_client import soupify

URGENCY_PATTERNS = [
    r"only \d+ left", r"low stock", r"selling fast", r"almost gone",
    r"\d+ (people|others) (are viewing|have this in their cart)", r"limited stock",
]

SIZE_GUIDE_PATTERNS = [r"size guide", r"size chart", r"fit guide"]

UPSELL_PATTERNS = [
    r"you may also like", r"frequently bought together", r"complete the (look|set)",
    r"pairs well with", r"customers also (bought|viewed)", r"recommended for you",
    r"add[- ]on", r"bundle (and save|&amp; save)",
]

STICKY_ATC_PATTERNS = [r"sticky[-_ ]?(add[-_ ]?to[-_ ]?cart|atc|bar)", r"sticky-cart", r"fixed-add-to-cart"]

SHIPPING_RETURNS_PATTERNS = [r"free (shipping|returns)", r"\d+[- ]day returns", r"hassle-free returns", r"easy returns"]


def parse_pdp(url: str, html: str, product: ScrapedProduct) -> PDPEvidence:
    soup = soupify(html)
    html_lower = html.lower()
    full_text = soup.get_text(" ", strip=True)

    # Gallery: count distinct product-image-like <img>/<source> in a media/gallery container,
    # fall back to the JSON image_count if DOM heuristics find nothing.
    gallery_container = soup.find(attrs={"class": re.compile(r"gallery|product-media|product__media|media-list", re.I)})
    image_count = 0
    if gallery_container:
        image_count = len(gallery_container.find_all(["img", "source"]))
    if image_count == 0:
        image_count = product.image_count

    has_video = bool(soup.find("video")) or bool(re.search(r"youtube\.com/embed|player\.vimeo\.com", html_lower))

    has_size_guide = any(re.search(p, html_lower) for p in SIZE_GUIDE_PATTERNS)

    reviews_apps = detect_signatures(html_lower, REVIEW_APP_SIGNATURES)
    has_reviews = bool(reviews_apps) or bool(re.search(r"star-rating|rating-star|review-count|reviews-count", html_lower))

    review_count_match = re.search(r"(\d[\d,]*)\s*review", full_text, re.I)
    review_count = int(review_count_match.group(1).replace(",", "")) if review_count_match else None

    rating_match = re.search(r"(\d(?:\.\d)?)\s*(?:out of 5|/\s*5|stars)", full_text, re.I)
    review_rating = float(rating_match.group(1)) if rating_match else None

    has_sticky_atc = any(re.search(p, html_lower) for p in STICKY_ATC_PATTERNS)

    buybox = soup.find(attrs={"class": re.compile(r"product-form|product__info|buy-box|product-details", re.I)})
    buybox_text = buybox.get_text(" ", strip=True).lower() if buybox else html_lower
    trust_words = ["guarantee", "secure checkout", "free shipping", "free returns", "in stock"]
    has_trust_near_buybox = any(w in buybox_text for w in trust_words)

    has_upsell = any(re.search(p, html_lower) for p in UPSELL_PATTERNS)

    urgency_examples = []
    for pattern in URGENCY_PATTERNS:
        m = re.search(pattern, full_text, re.I)
        if m:
            urgency_examples.append(m.group(0))
    has_urgency = bool(urgency_examples)

    has_shipping_info = any(re.search(p, html_lower) for p in SHIPPING_RETURNS_PATTERNS)

    has_breadcrumbs = bool(soup.find(attrs={"class": re.compile(r"breadcrumb", re.I)})) or bool(
        soup.find(attrs={"aria-label": re.compile(r"breadcrumb", re.I)})
    )

    detected_checkout = detect_signatures(html_lower, EXPRESS_CHECKOUT_SIGNATURES)

    return PDPEvidence(
        handle=product.handle,
        url=url,
        title=product.title,
        price=product.price_min,
        compare_at_price=product.compare_at_price_min,
        image_count=image_count,
        has_video=has_video,
        has_size_guide=has_size_guide,
        has_reviews_widget=has_reviews,
        review_count_visible=review_count,
        review_rating_visible=review_rating,
        has_sticky_add_to_cart_markup=has_sticky_atc,
        has_trust_badges_near_buybox=has_trust_near_buybox,
        has_upsell_or_cross_sell=has_upsell,
        has_stock_urgency_copy=has_urgency,
        urgency_copy_examples=urgency_examples[:3],
        has_shipping_returns_info_visible=has_shipping_info,
        has_breadcrumbs=has_breadcrumbs,
        variant_option_count=product.option_count,
        description_word_count=product.description_word_count,
        detected_express_checkout=detected_checkout,
    )
