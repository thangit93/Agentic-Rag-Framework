"""
app/models/document.py
───────────────────────
SQLAlchemy ORM model for the ``documents`` table.

Each row represents a file that has been registered in the system,
along with its ownership, access-control metadata, and RAG indexing state.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import DateTime, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.infrastructure.database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Document(Base):
    """Persistent record of a document registered for RAG indexing."""

    __tablename__ = "documents"

    # ── Primary Key ───────────────────────────────────────────────────────
    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid.uuid4()),
    )

    # ── File Information ──────────────────────────────────────────────────
    filename: Mapped[str] = mapped_column(
        String(512),
        nullable=False,
        comment="Original filename as uploaded.",
    )
    file_path: Mapped[str] = mapped_column(
        String(1024),
        nullable=False,
        comment="Absolute or relative path to the stored file.",
    )
    file_hash: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment="SHA-256 hash of the file content — detects duplicates/changes.",
    )
    file_size: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        comment="File size in bytes.",
    )

    # ── Ownership & Access Control ────────────────────────────────────────
    owner_id: Mapped[str] = mapped_column(
        String(256),
        nullable=False,
        index=True,
        comment="user_id of the uploader (from AuthContext.user_id).",
    )
    department: Mapped[Optional[str]] = mapped_column(
        String(128),
        nullable=True,
        index=True,
        comment="Department that owns this document (e.g. 'accounting').",
    )
    access_level: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="internal",
        index=True,
        comment="Access level: 'public' | 'internal' | 'restricted'.",
    )
    allowed_roles: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="JSON-encoded list of roles that may access this document.",
    )
    description: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Human-readable description of the document.",
    )

    # ── RAG Index State ───────────────────────────────────────────────────
    indexed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="When the document was last indexed into the vector store.",
    )
    node_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        comment="Number of LlamaIndex nodes created from this document.",
    )

    # ── Timestamps ────────────────────────────────────────────────────────
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utcnow,
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utcnow,
        onupdate=_utcnow,
        server_default=func.now(),
    )

    def __repr__(self) -> str:
        return (
            f"<Document id={self.id!r} filename={self.filename!r} "
            f"owner={self.owner_id!r} access={self.access_level!r}>"
        )

    # ── Helpers ───────────────────────────────────────────────────────────

    def get_allowed_roles_list(self) -> list[str]:
        """Decode the ``allowed_roles`` JSON string into a Python list."""
        import json  # noqa: PLC0415

        if not self.allowed_roles:
            return []
        try:
            return json.loads(self.allowed_roles)
        except (json.JSONDecodeError, TypeError):
            return []

    def to_rag_metadata(self) -> dict[str, str]:
        """Return metadata dict suitable for injection into LlamaIndex Nodes."""
        return {
            "doc_id": self.id,
            "owner_id": self.owner_id,
            "department": self.department or "",
            "access_level": self.access_level,
            "allowed_roles": self.allowed_roles or "[]",
            "filename": self.filename,
        }
