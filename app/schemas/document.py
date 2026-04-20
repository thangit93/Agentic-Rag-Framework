"""
app/schemas/document.py
────────────────────────
Pydantic DTOs for document management endpoints.
"""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Upload / Create
# ---------------------------------------------------------------------------


class DocumentUploadMeta(BaseModel):
    """Metadata submitted alongside a file upload."""

    department: str | None = Field(
        default=None,
        description="Department that owns this document.",
        examples=["accounting", "hr", "engineering"],
    )
    access_level: str = Field(
        default="internal",
        description="Access level: 'public', 'internal', or 'restricted'.",
    )
    allowed_roles: list[str] = Field(
        default_factory=list,
        description="Roles that may access this document (empty = no role restriction).",
    )
    description: str | None = Field(
        default=None,
        description="Human-readable description of the document.",
    )


# ---------------------------------------------------------------------------
# Response
# ---------------------------------------------------------------------------


class DocumentResponse(BaseModel):
    """Public representation of a document record."""

    id: str
    filename: str
    file_size: int
    owner_id: str
    department: str | None
    access_level: str
    allowed_roles: list[str]
    description: str | None
    indexed_at: datetime | None
    node_count: int
    created_at: datetime
    updated_at: datetime


class DocumentListResponse(BaseModel):
    """Paginated list of documents."""

    total: int
    documents: list[DocumentResponse]


# ---------------------------------------------------------------------------
# Update
# ---------------------------------------------------------------------------


class DocumentUpdateRequest(BaseModel):
    """Fields that can be updated on an existing document."""

    department: str | None = None
    access_level: str | None = None
    allowed_roles: list[str] | None = None
    description: str | None = None
