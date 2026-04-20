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

    # ── Auth Mode ─────────────────────────────────────────────────────────
    auth_mode: str = Field(
        default="api_key",
        description="Auth mode: 'api_key' (legacy) or 'sso' (JWT-based).",
    )

    # Legacy API key (used when auth_mode == 'api_key')
    allowed_api_keys: str = Field(
        default="",
        description="Comma-separated list of valid API keys.",
    )

    # SSO / JWT settings (used when auth_mode == 'sso')
    sso_jwks_url: str = Field(
        default="",
        description="JWKS endpoint URL from SSO Provider.",
    )
    sso_issuer: str = Field(
        default="",
        description="Expected 'iss' claim in JWT.",
    )
    sso_audience: str = Field(
        default="",
        description="Expected 'aud' claim in JWT.",
    )
    sso_algorithm: str = Field(
        default="RS256",
        description="JWT signing algorithm.",
    )

    @field_validator("allowed_api_keys")
    @classmethod
    def _validate_api_keys(cls, v: str, info) -> str:
        """Only require API keys when auth_mode is 'api_key'."""
        # During validation we can't easily access other fields,
        # so we defer the "must have at least one key" check to runtime.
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

    # ── Database ──────────────────────────────────────────────────────────
    database_url: str = Field(
        default="sqlite+aiosqlite:///./agentic_rag.db",
        description="Async SQLAlchemy database URL.",
    )

    # ── Data / RAG ────────────────────────────────────────────────────────
    data_dir: Path = Field(default=Path("./data"))


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return a cached singleton of :class:`Settings`."""
    return Settings()
