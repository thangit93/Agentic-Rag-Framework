"""
app/api/v1/admin.py
─────────────────────
Admin router — management endpoints (e.g. triggering knowledge-base re-indexing).

Routes
------
POST /api/v1/admin/reindex
    Triggers a full re-index of all documents in the configured DATA_DIR.
    Protected by the ``verify_api_key`` dependency.

GET /api/v1/admin/health
    Public health-check endpoint (no auth required).
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status

from app.core.config import get_settings
from app.core.security import verify_api_key
from app.infrastructure.logger import logger
from app.schemas.chat import HealthResponse, IndexRequest, IndexResponse
from app.services.rag_service import reindex

router = APIRouter(prefix="/admin", tags=["Admin"])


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
    _: None = Depends(verify_api_key),
) -> IndexResponse:
    """Force a full re-index of the knowledge base.

    Parameters
    ----------
    payload:
        Optional ``source_dir`` override.  Falls back to ``DATA_DIR`` env var.
    _:
        Auth dependency.
    """
    from pathlib import Path  # noqa: PLC0415 – local import for optional override

    logger.info("Admin: re-index triggered | source_dir={d}", d=payload.source_dir)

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
