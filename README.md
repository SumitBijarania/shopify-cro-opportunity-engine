# Shopify CRO Opportunity Engine

Enter a live Shopify store URL. This tool crawls the homepage, catalog, collections,
product pages, and cart/checkout signals, then produces a prioritized CRO audit —
every finding cited against evidence actually pulled from the site, scored by
**Impact / Confidence / Effort**, and rolled up into an overall CRO score. Optionally
compares against a competitor and drafts A/B test experiment briefs for the top
opportunities.

```
shopify-cro-engine/
├── backend/    FastAPI + scraper + LLM analysis engine
└── frontend/   Next.js dashboard
```

## Why this isn't generic advice

Most "AI website audit" tools summarize a homepage screenshot and hand back
boilerplate ("add trust badges", "use urgency"). This tool is built around one rule:
**every opportunity must cite a concrete fact pulled from the crawl.** Two things make
that possible:

1. **Shopify's public storefront JSON endpoints.** Nearly every default Shopify
   storefront exposes `/products.json`, `/collections.json`, and
   `/collections/<handle>/products.json` with no auth required. Instead of guessing
   catalog health from a few sampled pages, the backend pulls the real catalog and
   computes deterministic stats: % of products with only one image, % out of stock but
   still listed, thin collections, duplicate titles, description length, pricing
   pattern consistency, and more (see `backend/app/scraper/products.py`).
2. **A deterministic scoring rubric, separate from the LLM.** Category and overall CRO
   scores (`backend/app/analysis/scoring.py`) come from a fixed checklist evaluated in
   plain Python — reproducible given the same crawl, and defensible line-by-line. The
   LLM's job is layered on top: turning that same evidence packet into a prioritized,
   written-up, ICE-scored list of opportunities (`backend/app/analysis/audit_engine.py`),
   never inventing scores or facts the evidence doesn't support.

Priority scores, sample-size math for experiment briefs, and the overall/category
scores are **all computed in Python, not trusted from the model's output** — the LLM
writes the qualitative analysis; the numbers you can audit come from code.

## Architecture

```
URL in  →  Next.js dashboard  →  FastAPI /api/audit  →  background job:
                                                          1. crawl_site()      (scraper/orchestrator.py)
                                                          2. deterministic scoring (analysis/scoring.py)
                                                          3. LLM opportunity generation (analysis/audit_engine.py)
                                                          4. [optional] competitor crawl + comparison
                                                          5. [optional] experiment briefs
           ←  polls /api/audit/{job_id}  ←──────────────  job store (in-memory)
           ←  /api/audit/{job_id}/export.{md,pdf}
```

The crawl → analysis pipeline runs as a FastAPI background task; the frontend polls
for status every ~1.8s and renders progressive stages (crawling → analyzing →
comparing → done).

### Scraper (`backend/app/scraper/`)
- `shopify_client.py` — polite async HTTP client (rate-limited, one retry), Shopify
  fingerprinting (`cdn.shopify.com`, `shopify-checkout-api-token`, etc.)
- `homepage.py` — hero/CTA, nav, trust badges, social proof, announcement bar, review
  app + express checkout detection
- `products.py` — paginates `/products.json`, computes catalog-wide merchandising
  stats, and picks a *diverse* PDP sample (an on-sale item, a single-image item, an
  out-of-stock item, a high-variant item, then fills by recency) instead of just the
  first N products
- `collections.py` — `/collections.json` + per-collection product counts, filters,
  sort, pagination style, and product-card content
- `pdp.py` — per-product-page evidence: gallery size, video, size guide, reviews
  widget + count/rating, sticky add-to-cart markup, trust badges near the buy box,
  upsell/cross-sell modules, urgency copy, breadcrumbs
- `cart.py` — cart drawer vs. page, free-shipping progress bar, express checkout
  buttons, discount field, AJAX cart responsiveness. **Read-only**: it does not
  simulate add-to-cart against third-party stores (see "Responsible use" below)

### Analysis (`backend/app/analysis/`)
- `scoring.py` — the deterministic rubric (6 categories, ~35 total checks)
- `prompts.py` — builds a compact evidence packet + strict grounding instructions
- `llm_client.py` — provider-agnostic structured output: Anthropic (forced tool use),
  OpenAI (JSON mode + validation retry), Gemini (`response_schema`). Swap providers via
  `LLM_PROVIDER` in `.env`; nothing else changes.
- `audit_engine.py` — merges deterministic scores + LLM opportunities, computes
  priority scores (`(impact × confidence) / effort`, min-max normalized 0–100)
- `experiments.py` — A/B test briefs. Sample size uses a standard two-proportion
  z-test; the LLM only writes the qualitative hypothesis/variant/risk text
- `competitor.py` — runs the same pipeline on a second URL, asks the LLM for an
  evidence-grounded gap analysis

### Export (`backend/app/export/`)
Markdown and PDF (via WeasyPrint, rendered from the same Markdown so they never drift
apart). PDF import is deferred so the API still works without WeasyPrint's system
libraries installed — only PDF export will 500 with a clear message until you install
them.

## Setup

### Backend

```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# edit .env: set LLM_PROVIDER and the matching API key
uvicorn app.main:app --reload --port 8000
```

**PDF export** needs WeasyPrint's system libraries:
- macOS: `brew install pango gdk-pixbuf libffi`
- Debian/Ubuntu: `sudo apt-get install libpango-1.0-0 libpangocairo-1.0-0 libgdk-pixbuf2.0-0 libffi-dev`
- Everything else (crawling, scoring, the LLM audit, Markdown export) works without it.

### Frontend

```bash
cd frontend
npm install
cp .env.local.example .env.local   # NEXT_PUBLIC_API_BASE=http://localhost:8000
npm run dev
```

Open `http://localhost:3000`, enter a Shopify store URL, and run an audit.

### Choosing an LLM provider

Set `LLM_PROVIDER` in `backend/.env` to `anthropic`, `openai`, or `gemini`, and fill in
the matching API key. Only the SDK for your chosen provider needs to actually work at
runtime — the other two are imported lazily inside their provider classes.

## API reference

| Method | Path | Description |
|---|---|---|
| POST | `/api/audit` | Start a job. Body: `{url, competitor_url?, generate_experiment_briefs?, daily_sessions_estimate?}` → `{job_id, status, ...}` |
| GET | `/api/audit/{job_id}` | Poll job status/result (`AuditJob`) |
| GET | `/api/audit/{job_id}/export.md` | Markdown export (plain text) |
| GET | `/api/audit/{job_id}/export.pdf` | PDF export |
| GET | `/api/health` | Health check + active LLM provider |

## Testing

There's no live-network test suite (would make CI flaky and hit real stores on every
run). Instead:

- `backend/tests/fixtures.py` — realistic, hand-built Shopify-theme-shaped HTML/JSON
  fixtures (Dawn-theme-like markup: `cart-drawer`, `jdgm-star`, `product-grid`, etc.)
- `backend/tests/smoke_test.py` — runs every parser + the scoring rubric + prompt
  building + Markdown export against those fixtures, no network/API key needed
- `backend/tests/integration_test.py` — runs the *entire* async job pipeline
  (`app/jobs.py`) with `crawl_site` and the LLM provider mocked out, covering the
  brand-only path, the competitor-comparison path, and the error path

```bash
cd backend
python3 tests/smoke_test.py
python3 tests/integration_test.py
```

Both were run against this exact codebase before delivery, including a real HTTP pass
through FastAPI's `TestClient` (start job → poll → export Markdown → export PDF →
verify a 404 on an unknown job).

## Responsible use

This tool only ever issues **GET requests** against publicly served pages and
Shopify's public storefront JSON endpoints — it never logs in, submits forms, or
simulates add-to-cart against a store it doesn't control. Even so:

- Check the target store's `robots.txt` and terms of service before auditing a site
  you don't own. Many storefronts' ToS boilerplate restricts automated access; this is
  standard for most e-commerce sites and worth being deliberate about, the same way
  you would be with any competitive-research tool.
- The default crawl is politeness-throttled (`CRAWL_REQUEST_DELAY_SECONDS`,
  `CRAWL_MAX_PRODUCTS`, `CRAWL_MAX_COLLECTIONS`) and identifies itself via a
  descriptive `User-Agent` — update it to point at your own contact info before
  running this against anyone else's store.
- This is most defensible run against **your own store**, or a competitor's fully
  public pages for legitimate competitive/market research, at a low, respectful
  request rate.

## Known limitations / future enhancements

- **Sticky add-to-cart, cart-drawer contents, and other JS-driven behavior** are
  detected via static markup heuristics (class/id name patterns), not a rendered
  DOM — a theme that renders these dynamically without matching markup names will be
  under-detected. `playwright` is listed in `requirements.txt` but **not wired in**;
  the natural extension point is `scraper/orchestrator.py`, adding a Playwright-backed
  page fetch (and optionally, screenshots fed to a vision-capable LLM call for
  above-the-fold hero analysis).
- The in-memory job store (`app/jobs.py`) is process-local — fine for a single dev
  instance, not for multi-worker/production deployment. Swap in Redis + a real task
  queue (Celery/RQ/arq) before deploying for real traffic.
- Experiment brief baseline conversion rates are clearly-labeled defaults per funnel
  stage (see `DEFAULT_BASELINE_RATES` in `analysis/experiments.py`), not your actual
  analytics — treat sample-size/duration numbers as planning estimates, not guarantees.
- Large catalogs are capped (`CRAWL_MAX_PRODUCTS`, default 250) to keep crawl time and
  LLM token usage reasonable; raise the cap in `.env` for a more exhaustive audit of
  bigger stores.
