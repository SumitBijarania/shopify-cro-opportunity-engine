"""
Realistic Shopify-theme-shaped HTML fixtures (Dawn-theme-like markup
patterns) used to smoke-test the scraper's parsing functions without
hitting a live network. These aren't copied from any real site's source -
they're representative markup built from well-documented, common Shopify
theme conventions (class names like `product-grid`, `cart-drawer`,
`jdgm-star`, etc. that ship in Shopify's own reference themes and popular
apps like Judge.me).
"""

HOMEPAGE_HTML = """
<html>
<head>
<title>Trailhead: Comfortable Sustainable Trail Shoes</title>
<meta name="description" content="Trailhead makes wildly comfortable trail running shoes from recycled ocean plastic. Free shipping over $75.">
<meta name="shopify-checkout-api-token" content="abc123">
</head>
<body>
<div class="announcement-bar">Free ground shipping on orders over $75. Free returns within 30 days.</div>
<nav>
  <a href="/">Home</a>
  <a href="/collections/mens">Men's</a>
  <a href="/collections/womens">Women's</a>
  <a href="/collections/sale">Sale</a>
  <a href="/pages/about">About</a>
  <a href="/search" class="search-icon">Search</a>
</nav>
<section class="hero">
  <h1>Trail-Ready Comfort, Made From Ocean Plastic</h1>
  <a href="/collections/bestsellers" class="btn hero-cta">Shop Bestsellers</a>
</section>
<div class="trust-row">
  <span>Free shipping</span><span>Money back guarantee</span><span>As seen in Outside Magazine</span>
</div>
<div class="social-proof">
  <span class="jdgm-star" data-score="4.8"></span>
  <span>12,400+ reviews</span>
</div>
<footer>
  <div id="cart-drawer" class="cart-drawer" hidden>
    <div class="cart-drawer__free-shipping-bar">Spend $23 more for free shipping!</div>
  </div>
  <script src="https://cdn.judge.me/widget.js"></script>
</footer>
<script src="https://cdn.shopify.com/s/assets/theme.js"></script>
</body>
</html>
"""

COLLECTION_HTML = """
<html><body>
<nav class="breadcrumb"><a href="/">Home</a> / Men's Shoes</nav>
<div class="facets"><div data-facet="color">Color</div><div data-facet="size">Size</div></div>
<select name="sort_by" class="sort-select">
  <option>Featured</option><option>Price, low to high</option>
</select>
<div class="product-grid">
  <div class="product-card">
    <span class="price">$129.00</span>
    <span class="price--compare-at">$159.00</span>
    <div class="swatch-list"><span class="swatch"></span><span class="swatch"></span></div>
  </div>
</div>
</body></html>
"""

PDP_HTML = """
<html><body>
<nav class="breadcrumb"><a href="/">Home</a> / Men's / Trail Runner</nav>
<div class="product-media gallery">
  <img src="/a.jpg"><img src="/b.jpg"><img src="/c.jpg"><video src="/demo.mp4"></video>
</div>
<div class="product-form buy-box">
  <h1>Men's Trail Runner</h1>
  <span class="price">$129.00</span>
  <p>In stock. Free shipping and free returns within 30 days. Secure checkout guarantee.</p>
  <a class="size-guide-link" href="#">Size guide</a>
  <p class="stock-urgency">Only 3 left in stock</p>
  <button class="shopify-payment-button">Buy with Shop Pay</button>
  <div class="sticky-add-to-cart-bar">Add to cart - $129.00</div>
</div>
<div class="reviews jdgm-widget">
  <span class="jdgm-star"></span>
  <span>4.7 out of 5 based on 812 reviews</span>
</div>
<div class="you-may-also-like">
  <h2>Frequently bought together</h2>
</div>
</body></html>
"""

PRODUCTS_JSON = {
    "products": [
        {
            "id": 1,
            "handle": "mens-trail-runner",
            "title": "Men's Trail Runner",
            "product_type": "Shoes",
            "vendor": "Trailhead",
            "tags": ["bestseller", "trail"],
            "body_html": "<p>" + ("A wildly comfortable trail shoe built from recycled ocean plastic. " * 6) + "</p>",
            "images": [{"id": 1, "src": "/a.jpg"}, {"id": 2, "src": "/b.jpg"}, {"id": 3, "src": "/c.jpg"}],
            "options": [{"name": "Size"}, {"name": "Color"}],
            "variants": [
                {"id": 10, "title": "9 / Black", "price": "129.00", "compare_at_price": None, "available": True, "sku": "TR-9-BLK"},
                {"id": 11, "title": "10 / Black", "price": "129.00", "compare_at_price": None, "available": True, "sku": "TR-10-BLK"},
            ],
            "created_at": "2025-01-01T00:00:00-08:00",
            "updated_at": "2026-06-01T00:00:00-08:00",
        },
        {
            "id": 2,
            "handle": "clearance-sandal",
            "title": "Clearance Sandal",
            "product_type": "",
            "vendor": "Trailhead",
            "tags": [],
            "body_html": "<p>Sandal.</p>",
            "images": [{"id": 4, "src": "/d.jpg"}],
            "options": [{"name": "Size"}],
            "variants": [
                {"id": 12, "title": "9", "price": "19.99", "compare_at_price": "49.99", "available": False, "sku": "CS-9"},
            ],
            "created_at": "2024-01-01T00:00:00-08:00",
            "updated_at": "2024-02-01T00:00:00-08:00",
        },
        {
            "id": 3,
            "handle": "womens-trail-runner",
            "title": "Women's Trail Runner",
            "product_type": "Shoes",
            "vendor": "Trailhead",
            "tags": ["bestseller", "trail"],
            "body_html": "<p>" + ("A wildly comfortable trail shoe built for all-day wear. " * 6) + "</p>",
            "images": [{"id": 5, "src": "/e.jpg"}, {"id": 6, "src": "/f.jpg"}],
            "options": [{"name": "Size"}, {"name": "Color"}],
            "variants": [
                {"id": 13, "title": "8 / Grey", "price": "129.00", "compare_at_price": None, "available": True, "sku": "WTR-8-GRY"},
            ],
            "created_at": "2025-03-01T00:00:00-08:00",
            "updated_at": "2026-05-01T00:00:00-08:00",
        },
    ]
}
