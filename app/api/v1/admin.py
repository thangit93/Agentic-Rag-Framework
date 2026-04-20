"""
app/api/v1/admin.py
─────────────────────
Admin router — management endpoints.

Routes
------
POST   /api/v1/admin/reindex            — Trigger knowledge-base re-indexing.
GET    /api/v1/admin/health              — Public health-check.
POST   /api/v1/admin/documents/upload    — Upload a document with metadata.
GET    /api/v1/admin/documents           — List documents.
PATCH  /api/v1/admin/documents/{doc_id}  — Update document metadata.
DELETE /api/v1/admin/documents/{doc_id}  — Delete a document.
"""

from __future__ import annotations

import json

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth_context import AuthContext
from app.core.config import get_settings
from app.core.security import get_current_user, require_role
from app.infrastructure.database import get_db_session
from app.infrastructure.logger import logger
from app.schemas.chat import HealthResponse, IndexRequest, IndexResponse
from app.schemas.document import (
    DocumentListResponse,
    DocumentResponse,
    DocumentUpdateRequest,
)
from app.services import document_service
from app.services.rag_service import reindex

router = APIRouter(prefix="/admin", tags=["Admin"])


# ---------------------------------------------------------------------------
# Health (public)
# ---------------------------------------------------------------------------


@router.get(
    "/health",
    response_model=HealthResponse,
    status_code=status.HTTP_200_OK,
    summary="Health check",
    description="Returns 200 OK when the application is running.",
)
async def health_check() -> HealthResponse:
    """Public liveness probe — no authentication required."""
    settings = get_settings()
    return HealthResponse(status="ok", version=settings.app_version)


# ---------------------------------------------------------------------------
# Re-index (requires auth)
# ---------------------------------------------------------------------------


@router.post(
    "/reindex",
    response_model=IndexResponse,
    status_code=status.HTTP_200_OK,
    summary="Trigger knowledge-base re-indexing",
    description=(
        "Drops the cached VectorStoreIndex and rebuilds it from the source "
        "documents directory.  This operation may take several minutes for "
        "large document sets."
    ),
)
async def trigger_reindex(
    payload: IndexRequest,
    auth: AuthContext = Depends(get_current_user),
) -> IndexResponse:
    """Force a full re-index of the knowledge base.

    Parameters
    ----------
    payload:
        Optional ``source_dir`` override.  Falls back to ``DATA_DIR`` env var.
    auth:
        Auth context — admin role recommended but not enforced for
        backward compatibility with api_key mode.
    """
    from pathlib import Path  # noqa: PLC0415 – local import for optional override

    logger.info(
        "Admin: re-index triggered | source_dir={d} | user={u}",
        d=payload.source_dir,
        u=auth.user_id,
    )

    try:
        data_dir = Path(payload.source_dir) if payload.source_dir else None
        count = reindex(data_dir=data_dir)
    except Exception as exc:
        logger.exception("Admin: re-index failed | error={err}", err=exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Re-indexing failed: {exc}",
        ) from exc

    return IndexResponse(
        indexed_documents=count,
        message=f"Successfully indexed {count} document(s).",
    )


# ---------------------------------------------------------------------------
# Document Management
# ---------------------------------------------------------------------------


def _doc_to_response(doc) -> DocumentResponse:
    """Convert an ORM Document to a Pydantic response."""
    return DocumentResponse(
        id=doc.id,
        filename=doc.filename,
        file_size=doc.file_size,
        owner_id=doc.owner_id,
        department=doc.department,
        access_level=doc.access_level,
        allowed_roles=doc.get_allowed_roles_list(),
        description=doc.description,
        indexed_at=doc.indexed_at,
        node_count=doc.node_count,
        created_at=doc.created_at,
        updated_at=doc.updated_at,
    )


@router.post(
    "/documents/upload",
    response_model=DocumentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload a document with metadata",
    description=(
        "Upload a file (.pdf, .txt, .md, .csv, etc.) along with access-control "
        "metadata.  The document is saved to disk and registered in the database."
    ),
)
async def upload_document(
    file: UploadFile = File(...),
    department: str | None = Form(default=None),
    access_level: str = Form(default="internal"),
    allowed_roles: str = Form(default="[]"),
    description: str | None = Form(default=None),
    auth: AuthContext = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> DocumentResponse:
    """Upload and register a new document."""
    if not file.filename:
        raise HTTPException(status_code=400, detail="Filename is required.")

    try:
        roles_list = json.loads(allowed_roles)
    except json.JSONDecodeError:
        roles_list = []

    doc = await document_service.register_document(
        session,
        filename=file.filename,
        file_obj=file.file,
        file_size=file.size or 0,
        auth=auth,
        department=department,
        access_level=access_level,
        allowed_roles=roles_list,
        description=description,
    )
    return _doc_to_response(doc)


@router.get(
    "/documents",
    response_model=DocumentListResponse,
    summary="List documents",
    description="List all documents accessible to the current user.",
)
async def list_documents(
    auth: AuthContext = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> DocumentListResponse:
    """Return a list of documents based on the user's access rights."""
    docs = await document_service.get_accessible_documents(session, auth)
    return DocumentListResponse(
        total=len(docs),
        documents=[_doc_to_response(d) for d in docs],
    )


@router.patch(
    "/documents/{doc_id}",
    response_model=DocumentResponse,
    summary="Update document metadata",
    description="Update department, access_level, allowed_roles, or description.",
)
async def update_document(
    doc_id: str,
    payload: DocumentUpdateRequest,
    auth: AuthContext = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> DocumentResponse:
    """Update metadata for an existing document."""
    try:
        doc = await document_service.update_document_metadata(
            session,
            doc_id,
            auth=auth,
            department=payload.department,
            access_level=payload.access_level,
            allowed_roles=payload.allowed_roles,
            description=payload.description,
        )
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc

    if doc is None:
        raise HTTPException(status_code=404, detail="Document not found.")

    return _doc_to_response(doc)


@router.delete(
    "/documents/{doc_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a document",
    description="Remove a document from the database and disk.",
)
async def delete_document(
    doc_id: str,
    auth: AuthContext = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> None:
    """Delete a document."""
    try:
        deleted = await document_service.delete_document(session, doc_id, auth)
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc

    if not deleted:
        raise HTTPException(status_code=404, detail="Document not found.")
