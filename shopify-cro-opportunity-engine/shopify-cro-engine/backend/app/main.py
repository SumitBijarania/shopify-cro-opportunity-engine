from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.routers.audit import router as audit_router

settings = get_settings()

app = FastAPI(
    title="Shopify CRO Opportunity Engine",
    description="Evidence-grounded CRO audits for Shopify storefronts.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(audit_router)


@app.get("/api/health")
async def health() -> dict:
    return {"status": "ok", "llm_provider": settings.llm_provider}
