"""Scrapes Shopify collections: metadata from /collections.json, then
product counts and on-page merchandising evidence per collection."""
from __future__ import annotations

import re
from urllib.parse import urljoin

from app.config import Settings
from app.models.schemas import ScrapedCollection
from app.scraper.shopify_client import ShopifyHTTPClient, soupify, visible_text_word_count


async def fetch_collections(client: ShopifyHTTPClient, base_url: str, settings: Settings) -> tuple[list[dict], list[str]]:
    warnings = []
    url = urljoin(base_url, f"/collections.json?limit=250")
    result = await client.get_json(url)
    if not result.ok:
        warnings.append(f"/collections.json unreachable ({result.error}); collection-level checks will be limited.")
        return [], warnings
    return (result.json_data or {}).get("collections", [])[: settings.crawl_max_collections], warnings


async def enrich_collection(client: ShopifyHTTPClient, base_url: str, collection: dict) -> ScrapedCollection:
    handle = collection.get("handle", "")
    url = urljoin(base_url, f"/collections/{handle}")

    # Product count via the collection's products.json (capped at 250 per Shopify's limit)
    count_result = await client.get_json(urljoin(base_url, f"/collections/{handle}/products.json?limit=250"))
    product_count = None
    is_floor = False
    if count_result.ok:
        products = (count_result.json_data or {}).get("products", [])
        product_count = len(products)
        is_floor = product_count == 250  # can't tell if there are more beyond the API cap

    # On-page evidence: filters, sort, pagination style, product-card content
    page_result = await client.get_html(url)
    has_filters = has_sort = shows_price = shows_compare = shows_stars = shows_swatches = has_breadcrumbs = None
    pagination_type = "unknown"

    if page_result.ok:
        soup = soupify(page_result.text)
        html_lower = page_result.text.lower()

        has_filters = bool(
            soup.find(attrs={"class": re.compile(r"facet|filter", re.I)})
            or soup.find(attrs={"data-facet": True})
        )
        sort_select = soup.find("select", attrs={"name": re.compile(r"sort", re.I)}) or soup.find(
            attrs={"class": re.compile(r"sort-by|sort-select", re.I)}
        )
        has_sort = bool(sort_select)

        card_container = soup.find(attrs={"class": re.compile(r"product-grid|collection-grid|product-list", re.I)}) or soup

        shows_price = bool(card_container.find(attrs={"class": re.compile(r"price", re.I)}))
        shows_compare = bool(card_container.find(attrs={"class": re.compile(r"compare[-_]?at|was-price|price--compare", re.I)}))
        shows_stars = bool(re.search(r"star-rating|rating-star|jdgm-star|stamped-star", html_lower))
        shows_swatches = bool(card_container.find(attrs={"class": re.compile(r"swatch", re.I)}))
        has_breadcrumbs = bool(soup.find(attrs={"class": re.compile(r"breadcrumb", re.I)}))

        if soup.find("a", attrs={"rel": "next"}) or soup.find(attrs={"class": re.compile(r"pagination", re.I)}):
            pagination_type = "paged"
        elif re.search(r"infinite[-_ ]?scroll", html_lower):
            pagination_type = "infinite_scroll"
        elif soup.find(string=re.compile(r"load more", re.I)):
            pagination_type = "load_more"
        elif product_count is not None and product_count <= 50:
            pagination_type = "single_page"

    description_words = 0
    if collection.get("body_html"):
        description_words = visible_text_word_count(collection["body_html"])

    return ScrapedCollection(
        handle=handle,
        title=collection.get("title", handle),
        url=url,
        product_count=product_count,
        product_count_is_floor=is_floor,
        description_word_count=description_words,
        has_filters=has_filters,
        has_sort=has_sort,
        pagination_type=pagination_type,
        shows_price_on_card=shows_price,
        shows_compare_at_price_on_card=shows_compare,
        shows_review_stars_on_card=shows_stars,
        shows_swatches_on_card=shows_swatches,
        has_breadcrumbs=has_breadcrumbs,
    )
