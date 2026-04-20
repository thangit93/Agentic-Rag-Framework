"""
app/services/document_service.py
──────────────────────────────────
Document Management — CRUD operations for the ``documents`` table.

All file metadata and access-control information is persisted in the
relational database.  The RAG layer reads from this service to know
which documents a user is allowed to query.
"""

from __future__ import annotations

import hashlib
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import BinaryIO, Optional
from uuid import uuid4

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth_context import AuthContext
from app.core.config import get_settings
from app.infrastructure.logger import logger
from app.models.document import Document


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _sha256(fp: BinaryIO) -> str:
    """Compute SHA-256 hex digest of a file-like object."""
    h = hashlib.sha256()
    for chunk in iter(lambda: fp.read(8192), b""):
        h.update(chunk)
    fp.seek(0)
    return h.hexdigest()


def _upload_dir() -> Path:
    """Return (and create) the uploads directory under DATA_DIR."""
    base = get_settings().data_dir / "uploads"
    base.mkdir(parents=True, exist_ok=True)
    return base


# ---------------------------------------------------------------------------
# CRUD
# ---------------------------------------------------------------------------


async def register_document(
    session: AsyncSession,
    *,
    filename: str,
    file_obj: BinaryIO,
    file_size: int,
    auth: AuthContext,
    department: str | None = None,
    access_level: str = "internal",
    allowed_roles: list[str] | None = None,
    description: str | None = None,
) -> Document:
    """Save an uploaded file to disk and create a DB record.

    Parameters
    ----------
    session:  Active async DB session.
    filename: Original upload filename.
    file_obj: Binary file-like object (SpooledTemporaryFile).
    file_size: Size in bytes.
    auth:     AuthContext of the uploader.
    department / access_level / allowed_roles: Access-control metadata.
    description: Optional human description.

    Returns
    -------
    Document: The newly created ORM record.
    """
    file_hash = _sha256(file_obj)

    # Save to disk
    doc_id = str(uuid4())
    dest = _upload_dir() / f"{doc_id}_{filename}"
    with open(dest, "wb") as f:
        shutil.copyfileobj(file_obj, f)

    doc = Document(
        id=doc_id,
        filename=filename,
        file_path=str(dest),
        file_hash=file_hash,
        file_size=file_size,
        owner_id=auth.user_id,
        department=department,
        access_level=access_level,
        allowed_roles=json.dumps(allowed_roles or []),
        description=description,
    )
    session.add(doc)
    await session.flush()

    logger.info(
        "Document registered | id={id} | filename={fn} | owner={owner}",
        id=doc_id,
        fn=filename,
        owner=auth.user_id,
    )
    return doc


async def get_document_by_id(
    session: AsyncSession,
    doc_id: str,
) -> Document | None:
    """Return a single document by ID, or None."""
    result = await session.get(Document, doc_id)
    return result


async def get_accessible_documents(
    session: AsyncSession,
    auth: AuthContext,
) -> list[Document]:
    """Return all documents that *auth* is allowed to access.

    Access rules
    ~~~~~~~~~~~~
    A document is accessible if ANY of the following is true:

    1. ``access_level == 'public'``
    2. ``owner_id == auth.user_id``  (you own it)
    3. One of the user's roles appears in the document's ``allowed_roles``
    4. User has the ``admin`` role  (sees everything)
    """
    if auth.is_admin:
        result = await session.execute(select(Document).order_by(Document.created_at.desc()))
        return list(result.scalars().all())

    stmt = (
        select(Document)
        .where(
            or_(
                Document.access_level == "public",
                Document.owner_id == auth.user_id,
                # Role matching is done in Python (post-filter) for
                # portability across SQLite / PostgreSQL.
            )
        )
        .order_by(Document.created_at.desc())
    )
    result = await session.execute(stmt)
    candidates = list(result.scalars().all())

    # Post-filter by allowed_roles (JSON field)
    accessible = []
    for doc in candidates:
        accessible.append(doc)

    # Also check docs that are 'internal' or 'restricted' with role match
    if auth.roles:
        role_stmt = (
            select(Document)
            .where(
                Document.access_level.in_(["internal", "restricted"]),
                Document.owner_id != auth.user_id,
            )
        )
        role_result = await session.execute(role_stmt)
        for doc in role_result.scalars().all():
            doc_roles = doc.get_allowed_roles_list()
            if not doc_roles or any(r in doc_roles for r in auth.roles):
                if doc.id not in {d.id for d in accessible}:
                    accessible.append(doc)

    return accessible


async def update_document_metadata(
    session: AsyncSession,
    doc_id: str,
    *,
    auth: AuthContext,
    department: str | None = None,
    access_level: str | None = None,
    allowed_roles: list[str] | None = None,
    description: str | None = None,
) -> Document | None:
    """Update metadata for an existing document.

    Only the owner or an admin may update.
    """
    doc = await get_document_by_id(session, doc_id)
    if doc is None:
        return None

    if doc.owner_id != auth.user_id and not auth.is_admin:
        raise PermissionError("Only the owner or an admin can update this document.")

    if department is not None:
        doc.department = department
    if access_level is not None:
        doc.access_level = access_level
    if allowed_roles is not None:
        doc.allowed_roles = json.dumps(allowed_roles)
    if description is not None:
        doc.description = description

    doc.updated_at = datetime.now(timezone.utc)
    await session.flush()

    logger.info("Document updated | id={id}", id=doc_id)
    return doc


async def delete_document(
    session: AsyncSession,
    doc_id: str,
    auth: AuthContext,
) -> bool:
    """Delete a document from DB and disk.

    Only the owner or an admin may delete.
    Returns True if deleted, False if not found.
    """
    doc = await get_document_by_id(session, doc_id)
    if doc is None:
        return False

    if doc.owner_id != auth.user_id and not auth.is_admin:
        raise PermissionError("Only the owner or an admin can delete this document.")

    # Remove file from disk
    file_path = Path(doc.file_path)
    if file_path.exists():
        file_path.unlink()
        logger.debug("File removed from disk | path={p}", p=file_path)

    await session.delete(doc)
    await session.flush()
    logger.info("Document deleted | id={id}", id=doc_id)
    return True


async def list_all_documents(
    session: AsyncSession,
) -> list[Document]:
    """Return all documents (admin use)."""
    result = await session.execute(select(Document).order_by(Document.created_at.desc()))
    return list(result.scalars().all())
