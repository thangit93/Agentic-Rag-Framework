"""
app/schemas/chat.py
────────────────────
Pydantic DTOs (Data Transfer Objects) for the /api/v1/chat endpoint.

All public-facing request and response shapes are defined here so that
FastAPI can auto-generate accurate OpenAPI documentation and perform
strict input validation.
"""

from __future__ import annotations

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Request
# ---------------------------------------------------------------------------


class ChatRequest(BaseModel):
    """Payload sent by the client to the chat endpoint."""

    session_id: str = Field(
        ...,
        min_length=1,
        max_length=128,
        description=(
            "Unique identifier for the conversation session. "
            "Used to retrieve and persist short-term memory in Redis."
        ),
        examples=["user-42-session-abc"],
    )
    message: str = Field(
        ...,
        min_length=1,
        max_length=8_000,
        description="The user's input message.",
        examples=["What is our refund policy?"],
    )


# ---------------------------------------------------------------------------
# Response
# ---------------------------------------------------------------------------


class ChatResponse(BaseModel):
    """Payload returned by the chat endpoint."""

    session_id: str = Field(
        ...,
        description="Echo of the session ID from the request.",
    )
    answer: str = Field(
        ...,
        description="The agent's response to the user's message.",
    )
    trace_id: str | None = Field(
        default=None,
        description=(
            "Correlation ID injected by the MonitorMiddleware. "
            "Matches the X-Trace-Id response header."
        ),
    )
    user_id: str | None = Field(
        default=None,
        description=(
            "Authenticated user ID.  Populated from the SSO JWT 'sub' claim "
            "or 'anonymous' in legacy api_key mode."
        ),
    )


# ---------------------------------------------------------------------------
# Shared / Admin
# ---------------------------------------------------------------------------


class HealthResponse(BaseModel):
    """Simple health-check response."""

    status: str = Field(default="ok")
    version: str


class IndexRequest(BaseModel):
    """Admin payload to trigger (re-)indexing of the knowledge base."""

    source_dir: str | None = Field(
        default=None,
        description=(
            "Optional override for the directory to ingest documents from. "
            "Falls back to the DATA_DIR environment variable when omitted."
        ),
    )


class IndexResponse(BaseModel):
    """Response returned after a (re-)indexing operation."""

    indexed_documents: int = Field(
        ...,
        description="Number of documents that were indexed.",
    )
    message: str
