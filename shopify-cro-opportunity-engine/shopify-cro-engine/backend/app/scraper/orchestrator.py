"""Ties every scraper module together into one `crawl_site()` call that
produces a fully-populated ScrapedSite evidence object."""
from __future__ import annotations

from typing import Awaitable, Callable, Optional

from app.config import Settings
from app.models.schemas import ScrapedSite
from app.scraper.cart import build_cart_evidence
from app.scraper.collections import enrich_collection, fetch_collections
from app.scraper.homepage import parse_homepage
from app.scraper.pdp import parse_pdp
from app.scraper.products import compute_merchandising_stats, fetch_products, select_pdp_sample
from app.scraper.shopify_client import ShopifyHTTPClient, detect_shopify_signals, normalize_store_url

ProgressCallback = Optional[Callable[[int, str], Awaitable[None]]]


async def _report(cb: ProgressCallback, pct: int, message: str):
    if cb:
        await cb(pct, message)


async def crawl_site(input_url: str, settings: Settings, progress_cb: ProgressCallback = None) -> ScrapedSite:
    base_url = normalize_store_url(input_url)
    client = ShopifyHTTPClient(settings)
    warnings: list[str] = []

    try:
        await _report(progress_cb, 5, f"Fetching homepage for {base_url}")
        home_result = await client.get_html(base_url)
        if not home_result.ok:
            raise RuntimeError(f"Could not reach {base_url}: {home_result.error}")

        shopify_signals = detect_shopify_signals(home_result.text, home_result.headers)
        homepage_evidence = parse_homepage(base_url, home_result.text)

        await _report(progress_cb, 20, "Pulling catalog via /products.json")
        products, product_warnings = await fetch_products(client, base_url, settings)
        warnings.extend(product_warnings)
        merchandising = compute_merchandising_stats(products)

        await _report(progress_cb, 40, "Reading collections")
        raw_collections, collection_warnings = await fetch_collections(client, base_url, settings)
        warnings.extend(collection_warnings)
        collections = []
        for rc in raw_collections:
            collections.append(await enrich_collection(client, base_url, rc))

        await _report(progress_cb, 60, "Sampling product pages for PDP evidence")
        pdp_sample_products = select_pdp_sample(products, settings.crawl_pdp_sample_size)
        pdp_samples = []
        pdp_html_blob = ""
        for prod in pdp_sample_products:
            page = await client.get_html(prod.url)
            if not page.ok:
                warnings.append(f"Could not fetch PDP {prod.url}: {page.error}")
                continue
            pdp_html_blob += page.text[:20000]  # cap what we retain for cart-evidence regex scanning
            pdp_samples.append(parse_pdp(prod.url, page.text, prod))

        await _report(progress_cb, 80, "Reading cart / checkout signals")
        cart_evidence = await build_cart_evidence(client, base_url, home_result.text, pdp_html_blob)

        if not products and not shopify_signals:
            warnings.append(
                "No Shopify signals detected and /products.json returned nothing. "
                "This may not be a Shopify store, or it may be password-protected / behind bot protection."
            )

        await _report(progress_cb, 95, "Finalizing evidence packet")

        return ScrapedSite(
            domain=base_url.replace("https://", "").replace("http://", ""),
            input_url=input_url,
            is_shopify=bool(shopify_signals) or bool(products),
            shopify_confidence_signals=shopify_signals,
            homepage=homepage_evidence,
            collections=collections,
            products=products,
            pdp_samples=pdp_samples,
            cart=cart_evidence,
            merchandising=merchandising,
            crawl_warnings=warnings,
            total_product_count_estimate=len(products) if len(products) < settings.crawl_max_products else None,
        )
    finally:
        await client.aclose()
