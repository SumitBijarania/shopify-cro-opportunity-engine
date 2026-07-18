"""
Pulls the catalog via Shopify's public /products.json endpoint (present on
virtually every default Shopify storefront) and computes deterministic,
catalog-wide merchandising statistics from it. This is the backbone of the
"merchandising" audit category - it's math over real data, not an LLM guess.
"""
from __future__ import annotations

import re
from collections import Counter
from urllib.parse import urljoin

from app.config import Settings
from app.models.schemas import MerchandisingStats, ScrapedProduct
from app.scraper.shopify_client import ShopifyHTTPClient, visible_text_word_count


async def fetch_products(client: ShopifyHTTPClient, base_url: str, settings: Settings) -> tuple[list[ScrapedProduct], list[str]]:
    """Paginates /products.json up to settings.crawl_max_products."""
    warnings: list[str] = []
    products: list[ScrapedProduct] = []
    page = 1
    per_page = 250  # Shopify's max page size for this endpoint

    while len(products) < settings.crawl_max_products:
        url = urljoin(base_url, f"/products.json?limit={per_page}&page={page}")
        result = await client.get_json(url)
        if not result.ok:
            if page == 1:
                warnings.append(f"/products.json unreachable ({result.error}); catalog stats will be limited.")
            break
        raw_products = (result.json_data or {}).get("products", [])
        if not raw_products:
            break
        for p in raw_products:
            products.append(_parse_product(p, base_url))
            if len(products) >= settings.crawl_max_products:
                break
        if len(raw_products) < per_page:
            break  # last page
        page += 1

    return products, warnings


def _parse_product(p: dict, base_url: str) -> ScrapedProduct:
    variants = p.get("variants", []) or []
    prices = [float(v["price"]) for v in variants if v.get("price") is not None]
    compare_prices = [float(v["compare_at_price"]) for v in variants if v.get("compare_at_price")]
    images = p.get("images", []) or []
    options = p.get("options", []) or []
    available = any(v.get("available") for v in variants) if variants else True

    return ScrapedProduct(
        id=p.get("id", 0),
        handle=p.get("handle", ""),
        title=p.get("title", ""),
        product_type=p.get("product_type", "") or "",
        vendor=p.get("vendor", "") or "",
        tags=p.get("tags", []) if isinstance(p.get("tags"), list) else str(p.get("tags", "")).split(", ") if p.get("tags") else [],
        price_min=min(prices) if prices else 0.0,
        price_max=max(prices) if prices else 0.0,
        compare_at_price_min=min(compare_prices) if compare_prices else None,
        image_count=len(images),
        variant_count=len(variants),
        option_count=len(options),
        available=available,
        description_word_count=visible_text_word_count(p.get("body_html", "") or ""),
        created_at=p.get("created_at"),
        updated_at=p.get("updated_at"),
        url=urljoin(base_url, f"/products/{p.get('handle', '')}"),
    )


def compute_merchandising_stats(products: list[ScrapedProduct]) -> MerchandisingStats:
    n = len(products)
    if n == 0:
        return MerchandisingStats()

    def pct(count: int) -> float:
        return round(100 * count / n, 1)

    single_image = [p for p in products if p.image_count == 1]
    missing_images = [p for p in products if p.image_count == 0]
    out_of_stock = [p for p in products if not p.available]
    on_sale = [p for p in products if p.on_sale]
    missing_type = [p for p in products if not p.product_type.strip()]
    missing_tags = [p for p in products if not p.tags or all(not t.strip() for t in p.tags)]
    thin_desc = [p for p in products if p.description_word_count < 40]
    price_99 = [p for p in products if abs((p.price_min * 100) % 100 - 99) < 0.5]

    title_counts = Counter(p.title.strip().lower() for p in products if p.title.strip())
    duplicate_groups = sum(1 for count in title_counts.values() if count > 1)

    avg_images = round(sum(p.image_count for p in products) / n, 2)
    avg_variants = round(sum(p.variant_count for p in products) / n, 2)

    return MerchandisingStats(
        products_sampled=n,
        pct_single_image=pct(len(single_image)),
        pct_missing_images=pct(len(missing_images)),
        pct_out_of_stock=pct(len(out_of_stock)),
        pct_on_sale=pct(len(on_sale)),
        pct_missing_product_type=pct(len(missing_type)),
        pct_missing_tags=pct(len(missing_tags)),
        pct_thin_description=pct(len(thin_desc)),
        avg_images_per_product=avg_images,
        avg_variants_per_product=avg_variants,
        duplicate_title_groups=duplicate_groups,
        price_ending_99_pct=pct(len(price_99)),
        example_thin_description_handles=[p.handle for p in thin_desc[:5]],
        example_single_image_handles=[p.handle for p in single_image[:5]],
        example_out_of_stock_handles=[p.handle for p in out_of_stock[:5]],
    )


def select_pdp_sample(products: list[ScrapedProduct], sample_size: int) -> list[ScrapedProduct]:
    """Pick a diverse, evidence-maximizing sample rather than the first N:
    one on-sale item, one single-image item, one out-of-stock item if any
    exist, one high-variant item, then fill with the remainder by recency."""
    if not products:
        return []

    picked: list[ScrapedProduct] = []
    picked_ids: set[int] = set()

    def take(pred):
        for p in products:
            if p.id not in picked_ids and pred(p):
                picked.append(p)
                picked_ids.add(p.id)
                return

    take(lambda p: p.on_sale)
    take(lambda p: p.image_count <= 1)
    take(lambda p: not p.available)
    take(lambda p: p.variant_count >= 3)

    remaining = [p for p in products if p.id not in picked_ids]
    remaining.sort(key=lambda p: p.updated_at or "", reverse=True)
    for p in remaining:
        if len(picked) >= sample_size:
            break
        picked.append(p)
        picked_ids.add(p.id)

    return picked[:sample_size]
