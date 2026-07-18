"""Centralized settings, loaded from environment / .env file."""
from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # --- LLM provider ---
    llm_provider: Literal["openai", "anthropic", "gemini"] = "anthropic"

    openai_api_key: str = ""
    openai_model: str = "gpt-4o"

    anthropic_api_key: str = ""
    anthropic_model: str = "claude-sonnet-4-6"

    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-pro"

    # --- Crawl behavior ---
    crawl_max_products: int = 250
    crawl_max_collections: int = 20
    crawl_pdp_sample_size: int = 6
    crawl_request_delay_seconds: float = 0.6
    crawl_timeout_seconds: int = 20
    crawl_user_agent: str = "CRO-Opportunity-Engine/1.0 (+https://example.com/bot-info)"

    # --- API ---
    frontend_origin: str = "http://localhost:3000"


@lru_cache
def get_settings() -> Settings:
    return Settings()
