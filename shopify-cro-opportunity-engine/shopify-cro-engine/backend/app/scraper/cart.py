"""
Cart evidence. We deliberately do NOT simulate add-to-cart actions against
third-party stores (that would create real cart sessions on infrastructure
we don't own). Instead we detect cart behavior from theme markup that
Shopify themes render globally (cart drawer templates, free-shipping-bar
widgets, express checkout buttons) plus the read-only /cart.js endpoint,
which every visitor's browser calls anyway and returns only the current
(empty, for us) session's cart state.
"""
from __future__ import annotations

import re
from urllib.parse import urljoin

from app.models.schemas import CartEvidence
from app.scraper.homepage import CART_DRAWER_SIGNATURES, EXPRESS_CHECKOUT_SIGNATURES, detect_signatures
from app.scraper.shopify_client import ShopifyHTTPClient


async def build_cart_evidence(client: ShopifyHTTPClient, base_url: str, homepage_html: str, pdp_html_blob: str) -> CartEvidence:
    combined_lower = (homepage_html + pdp_html_blob).lower()

    has_drawer = any(sig in combined_lower for sig in CART_DRAWER_SIGNATURES)
    has_cart_page_only_hint = "/cart" in combined_lower and not has_drawer
    cart_type = "drawer" if has_drawer else ("page" if has_cart_page_only_hint else "unknown")

    shipping_bar_match = re.search(r"\bfree shipping[^.]{0,60}", combined_lower)
    has_shipping_bar_markup = bool(re.search(r"free[-_ ]?shipping[-_ ]?(bar|progress|threshold)", combined_lower)) or bool(
        shipping_bar_match
    )

    has_upsell_markup = bool(re.search(r"cart[-_ ]?(upsell|recommendation|cross[-_ ]?sell)|add-on", combined_lower))

    detected_checkout = detect_signatures(combined_lower, EXPRESS_CHECKOUT_SIGNATURES)

    has_discount_field = bool(re.search(r"discount code|promo code|coupon code", combined_lower))

    cart_js = await client.get_json(urljoin(base_url, "/cart.js"))
    ajax_responsive = cart_js.ok

    return CartEvidence(
        cart_type=cart_type,
        has_free_shipping_bar_markup=has_shipping_bar_markup,
        free_shipping_threshold_text=shipping_bar_match.group(0).strip() if shipping_bar_match else "",
        has_upsell_markup=has_upsell_markup,
        detected_express_checkout=detected_checkout,
        has_discount_code_field_markup=has_discount_field,
        ajax_cart_endpoint_responsive=ajax_responsive,
    )
