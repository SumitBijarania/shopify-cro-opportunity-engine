"""Extracts CRO-relevant evidence from the storefront homepage."""
from __future__ import annotations

import re

from bs4 import BeautifulSoup

from app.models.schemas import HomepageEvidence
from app.scraper.shopify_client import soupify

TRUST_BADGE_KEYWORDS = [
    "free shipping", "free returns", "money back", "money-back", "guarantee",
    "secure checkout", "ssl secure", "satisfaction guarantee", "b corp",
    "sustainably made", "carbon neutral", "cruelty free", "cruelty-free",
    "as seen in", "authenticity guarantee",
]

REVIEW_APP_SIGNATURES = {
    "judge.me": ["judge.me", "jdgm"],
    "okendo": ["okendo"],
    "yotpo": ["yotpo"],
    "loox": ["loox"],
    "stamped.io": ["stamped.io", "stamped-io"],
    "reviews.io": ["reviews.io"],
}

EXPRESS_CHECKOUT_SIGNATURES = {
    "Shop Pay": ["shop-pay", "shopify-payment-button"],
    "Apple Pay": ["apple-pay", "applepay"],
    "Google Pay": ["google-pay", "googlepay"],
    "PayPal": ["paypal"],
}

CART_DRAWER_SIGNATURES = ["cart-drawer", "cartdrawer", "mini-cart", "minicart", "cart__drawer", "drawer--cart"]


def _find_hero(soup: BeautifulSoup) -> tuple[str, bool, str]:
    """Best-effort: first prominent heading + whether a CTA link sits near it."""
    for tag_name in ("h1", "h2"):
        heading = soup.find(tag_name)
        if heading and heading.get_text(strip=True):
            headline = heading.get_text(" ", strip=True)
            cta_text = ""
            has_cta = False
            # Look for a nearby link/button within the same section-ish container
            container = heading.find_parent(["section", "div", "header"]) or heading.parent
            if container:
                for link in container.find_all("a", limit=15):
                    text = link.get_text(strip=True)
                    if text and 2 <= len(text) <= 30:
                        has_cta = True
                        cta_text = text
                        break
            return headline, has_cta, cta_text
    return "", False, ""


def _detect_announcement_bar(soup: BeautifulSoup) -> tuple[bool, str]:
    candidates = soup.find_all(attrs={"class": re.compile(r"announce|topbar|top-bar|utility-bar", re.I)})
    for c in candidates[:3]:
        text = c.get_text(" ", strip=True)
        if text and len(text) < 300:
            return True, text
    return False, ""


def _find_free_shipping_text(full_text: str) -> str:
    match = re.search(r"\bfree (ground )?shipping[^.]{0,60}", full_text, re.I)
    return match.group(0).strip() if match else ""


def detect_signatures(html_lower: str, signatures: dict[str, list[str]]) -> list[str]:
    found = []
    for label, needles in signatures.items():
        if any(n in html_lower for n in needles):
            found.append(label)
    return found


def parse_homepage(url: str, html: str) -> HomepageEvidence:
    soup = soupify(html)
    html_lower = html.lower()
    full_text = soup.get_text(" ", strip=True)

    title = soup.title.get_text(strip=True) if soup.title else ""
    meta_desc_tag = soup.find("meta", attrs={"name": "description"})
    meta_description = meta_desc_tag.get("content", "") if meta_desc_tag else ""

    hero_headline, hero_has_cta, hero_cta_text = _find_hero(soup)

    nav = soup.find("nav")
    nav_top_level_count = 0
    if nav:
        nav_top_level_count = len([a for a in nav.find_all("a") if a.get_text(strip=True)])

    has_search = bool(
        soup.find(attrs={"type": "search"})
        or soup.find(attrs={"class": re.compile(r"search", re.I)})
        or soup.find("a", href=re.compile(r"/search"))
    )

    has_announcement, announcement_text = _detect_announcement_bar(soup)
    free_shipping_text = _find_free_shipping_text(full_text)

    has_popup_markup = bool(
        re.search(r"klaviyo|mailchimp|newsletter[-_]?popup|omnisend|privy", html_lower)
    )

    trust_signals = [kw for kw in TRUST_BADGE_KEYWORDS if kw in html_lower]

    social_proof_signals = []
    if re.search(r"\b\d{2,3}[,.]?\d{0,3}\+?\s*(reviews|ratings)\b", full_text, re.I):
        social_proof_signals.append("Numeric review/rating count visible in page text")
    if re.search(r"as seen in|featured in", html_lower):
        social_proof_signals.append("'As seen in' press mentions section")
    if re.search(r"star-rating|rating-star|jdgm-star|stamped-star", html_lower):
        social_proof_signals.append("Star-rating widget markup detected on homepage")

    product_links = {a["href"] for a in soup.find_all("a", href=re.compile(r"/products/")) if a.get("href")}

    detected_reviews = detect_signatures(html_lower, REVIEW_APP_SIGNATURES)
    detected_checkout = detect_signatures(html_lower, EXPRESS_CHECKOUT_SIGNATURES)
    has_cart_drawer = any(sig in html_lower for sig in CART_DRAWER_SIGNATURES)

    return HomepageEvidence(
        url=url,
        title=title,
        meta_description=meta_description,
        hero_headline=hero_headline,
        hero_has_cta=hero_has_cta,
        hero_cta_text=hero_cta_text,
        nav_top_level_count=nav_top_level_count,
        has_search=has_search,
        has_announcement_bar=has_announcement,
        announcement_text=announcement_text[:200],
        free_shipping_threshold_text=free_shipping_text,
        has_newsletter_popup_markup=has_popup_markup,
        trust_badge_signals=trust_signals,
        social_proof_signals=social_proof_signals,
        product_links_above_fold_estimate=len(product_links),
        detected_review_apps=detected_reviews,
        detected_express_checkout=detected_checkout,
        has_cart_drawer_markup=has_cart_drawer,
    )
