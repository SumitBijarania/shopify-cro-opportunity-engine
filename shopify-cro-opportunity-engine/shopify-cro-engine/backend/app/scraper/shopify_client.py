"""
Thin async HTTP client used by every scraper module. Centralizes:
- politeness (delay between requests, timeout, one retry on transient errors)
- Shopify storefront detection
- JSON vs HTML fetch helpers

This tool only ever issues GET requests against publicly served pages and
Shopify's public storefront JSON endpoints (`/products.json`,
`/collections.json`, `/collections/<handle>/products.json`). It never logs
in, never submits forms, and never bypasses paywalls or bot protection.
Before pointing this at a store you don't own, check that store's
robots.txt and terms of service.
"""
from __future__ import annotations

import asyncio
import re
from dataclasses import dataclass, field
from urllib.parse import urljoin, urlparse

import httpx
from bs4 import BeautifulSoup
from tenacity import retry, stop_after_attempt, wait_fixed, retry_if_exception_type

from app.config import Settings

SHOPIFY_SIGNAL_PATTERNS = [
    ("cdn.shopify.com", "cdn.shopify.com asset host referenced"),
    ("cdn/shop/", "/cdn/shop/ asset path referenced"),
    ("shopify-checkout-api-token", "shopify-checkout-api-token meta tag present"),
    ("Shopify.theme", "window.Shopify.theme JS object present"),
    ("shopify-digital-wallet", "shopify-digital-wallet meta tag present"),
    ("myshopify.com", "myshopify.com referenced in page source"),
]


@dataclass
class FetchResult:
    url: str
    status_code: int
    text: str = ""
    json_data: object = None
    ok: bool = True
    error: str | None = None
    headers: dict = field(default_factory=dict)


class ShopifyHTTPClient:
    def __init__(self, settings: Settings):
        self.settings = settings
        self._client = httpx.AsyncClient(
            timeout=settings.crawl_timeout_seconds,
            follow_redirects=True,
            headers={
                "User-Agent": settings.crawl_user_agent,
                "Accept-Language": "en-US,en;q=0.9",
            },
        )
        self._last_request_ts = 0.0

    async def aclose(self):
        await self._client.aclose()

    async def _throttle(self):
        elapsed = asyncio.get_event_loop().time() - self._last_request_ts
        wait = self.settings.crawl_request_delay_seconds - elapsed
        if wait > 0:
            await asyncio.sleep(wait)
        self._last_request_ts = asyncio.get_event_loop().time()

    @retry(
        stop=stop_after_attempt(2),
        wait=wait_fixed(1.5),
        retry=retry_if_exception_type((httpx.TransportError, httpx.TimeoutException)),
        reraise=True,
    )
    async def _get(self, url: str) -> httpx.Response:
        await self._throttle()
        return await self._client.get(url)

    async def get_html(self, url: str) -> FetchResult:
        try:
            resp = await self._get(url)
        except Exception as exc:  # noqa: BLE001
            return FetchResult(url=url, status_code=0, ok=False, error=str(exc))
        return FetchResult(
            url=url,
            status_code=resp.status_code,
            text=resp.text if resp.status_code < 400 else "",
            ok=resp.status_code < 400,
            error=None if resp.status_code < 400 else f"HTTP {resp.status_code}",
            headers=dict(resp.headers),
        )

    async def get_json(self, url: str) -> FetchResult:
        try:
            resp = await self._get(url)
        except Exception as exc:  # noqa: BLE001
            return FetchResult(url=url, status_code=0, ok=False, error=str(exc))
        if resp.status_code >= 400:
            return FetchResult(url=url, status_code=resp.status_code, ok=False, error=f"HTTP {resp.status_code}")
        try:
            data = resp.json()
        except Exception as exc:  # noqa: BLE001
            return FetchResult(url=url, status_code=resp.status_code, ok=False, error=f"Invalid JSON: {exc}")
        return FetchResult(url=url, status_code=resp.status_code, json_data=data, ok=True, headers=dict(resp.headers))

    async def get_robots_txt(self, base_url: str) -> str:
        result = await self.get_html(urljoin(base_url, "/robots.txt"))
        return result.text if result.ok else ""


def normalize_store_url(raw_url: str) -> str:
    """Accepts things like 'allbirds.com', 'www.allbirds.com', a full URL
    with a path, etc. Returns a clean https://domain root URL."""
    raw_url = raw_url.strip()
    if not re.match(r"^https?://", raw_url, re.I):
        raw_url = f"https://{raw_url}"
    parsed = urlparse(raw_url)
    return f"{parsed.scheme}://{parsed.netloc}"


def detect_shopify_signals(html: str, headers: dict) -> list[str]:
    signals = []
    lowered_headers = {k.lower(): v for k, v in headers.items()}
    if "x-shopid" in lowered_headers:
        signals.append("X-ShopId response header present")
    if "powered-by" in lowered_headers and "shopify" in lowered_headers.get("powered-by", "").lower():
        signals.append("Powered-By: Shopify response header present")
    for needle, label in SHOPIFY_SIGNAL_PATTERNS:
        if needle.lower() in html.lower():
            signals.append(label)
    return signals


def soupify(html: str) -> BeautifulSoup:
    return BeautifulSoup(html, "lxml")


def visible_text_word_count(html_fragment: str) -> int:
    if not html_fragment:
        return 0
    soup = soupify(html_fragment)
    text = soup.get_text(" ", strip=True)
    return len(text.split())
