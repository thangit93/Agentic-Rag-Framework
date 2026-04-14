"""
app/core/config.py
──────────────────
Centralised settings loader using pydantic-settings.
All environment variables are read from the .env file (or the real environment).
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application-wide configuration loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    # ── Application ───────────────────────────────────────────────────────
    app_name: str = Field(default="Agentic Rag Framework")
    app_version: str = Field(default="0.1.0")
    log_level: str = Field(default="INFO")

    # ── Auth ──────────────────────────────────────────────────────────────
    allowed_api_keys: str = Field(
        default="",
        description="Comma-separated list of valid API keys.",
    )

    @field_validator("allowed_api_keys")
    @classmethod
    def _must_have_at_least_one_key(cls, v: str) -> str:
        if not v.strip():
            raise ValueError(
                "ALLOWED_API_KEYS must contain at least one API key."
            )
        return v

    def get_api_key_set(self) -> frozenset[str]:
        """Return a frozenset of trimmed, non-empty API keys."""
        return frozenset(k.strip() for k in self.allowed_api_keys.split(",") if k.strip())

    # ── LLM & Embedding Settings ──────────────────────────────────────────
    llm_provider: str = Field(default="openai", description="Supported: openai, anthropic, google")
    llm_model: str = Field(default="gpt-4o")
    llm_api_key: str = Field(default="")

    embedding_provider: str = Field(default="openai", description="Supported: openai, google")
    embedding_model: str = Field(default="text-embedding-3-small")
    embedding_api_key: str = Field(default="")

    # ── Redis ─────────────────────────────────────────────────────────────
    redis_url: str = Field(default="redis://localhost:6379/0")

    # ── Data / RAG ────────────────────────────────────────────────────────
    data_dir: Path = Field(default=Path("./data"))


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return a cached singleton of :class:`Settings`."""
    return Settings()
