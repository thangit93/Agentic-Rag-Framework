"""
app/core/security.py
────────────────────
Stateless API-Key authentication layer.

Valid keys are read exclusively from the ALLOWED_API_KEYS environment
variable (comma-separated).  No database is involved.

Usage
-----
    from app.core.security import verify_api_key

    @router.post("/chat")
    async def chat(
        payload: ChatRequest,
        _: None = Depends(verify_api_key),
    ) -> ChatResponse:
        ...
"""

from __future__ import annotations

from fastapi import Depends, HTTPException, Security, status
from fastapi.security.api_key import APIKeyHeader

from app.core.config import Settings, get_settings

# ---------------------------------------------------------------------------
# Header scheme
# ---------------------------------------------------------------------------

_API_KEY_HEADER = APIKeyHeader(name="X-API-KEY", auto_error=False)


# ---------------------------------------------------------------------------
# Dependency
# ---------------------------------------------------------------------------


async def verify_api_key(
    api_key: str | None = Security(_API_KEY_HEADER),
    settings: Settings = Depends(get_settings),
) -> None:
    """FastAPI dependency that validates the ``X-API-KEY`` request header.

    Raises
    ------
    HTTPException(401)
        When the header is missing or the key is not in the allowed set.
    """
    if not api_key or api_key not in settings.get_api_key_set():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing API key.",
            headers={"WWW-Authenticate": "ApiKey"},
        )
