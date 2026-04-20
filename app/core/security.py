"""
app/core/security.py
────────────────────
Authentication layer — supports dual mode:

* **api_key** (legacy)  : Validates ``X-API-KEY`` header against env var.
* **sso**   (JWT-based) : Validates ``Authorization: Bearer <token>`` via
                          JWKS from an external SSO provider (Keycloak,
                          Auth0, Azure AD, etc.).

The public dependency ``get_current_user`` is auto-dispatched based on the
``AUTH_MODE`` setting.  Downstream code always receives an
:class:`~app.core.auth_context.AuthContext`.

Usage
-----
    from app.core.security import get_current_user
    from app.core.auth_context import AuthContext

    @router.post("/chat")
    async def chat(
        payload: ChatRequest,
        auth: AuthContext = Depends(get_current_user),
    ) -> ChatResponse:
        ...
"""

from __future__ import annotations

import json
from typing import Any

import jwt
from cachetools import TTLCache
from fastapi import Depends, HTTPException, Security, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from fastapi.security.api_key import APIKeyHeader

from app.core.auth_context import AuthContext
from app.core.config import Settings, get_settings
from app.infrastructure.logger import logger

# ---------------------------------------------------------------------------
# Header schemes
# ---------------------------------------------------------------------------

_API_KEY_HEADER = APIKeyHeader(name="X-API-KEY", auto_error=False)
_BEARER_SCHEME = HTTPBearer(auto_error=False)

# ---------------------------------------------------------------------------
# JWKS cache — avoids fetching keys on every request
# ---------------------------------------------------------------------------

_jwks_cache: TTLCache[str, dict[str, Any]] = TTLCache(maxsize=4, ttl=3600)


async def _get_jwks(jwks_url: str) -> dict[str, Any]:
    """Fetch the JSON Web Key Set from the SSO provider (cached for 1 h)."""
    if jwks_url in _jwks_cache:
        return _jwks_cache[jwks_url]

    import httpx  # noqa: PLC0415

    async with httpx.AsyncClient() as client:
        resp = await client.get(jwks_url, timeout=10)
        resp.raise_for_status()

    jwks_data = resp.json()
    _jwks_cache[jwks_url] = jwks_data
    logger.debug("JWKS fetched and cached | url={url}", url=jwks_url)
    return jwks_data


# ---------------------------------------------------------------------------
# Strategy 1: Legacy API-Key verification
# ---------------------------------------------------------------------------


async def _verify_api_key(
    api_key: str | None = Security(_API_KEY_HEADER),
    settings: Settings = Depends(get_settings),
) -> AuthContext:
    """Validate ``X-API-KEY`` header and return an anonymous AuthContext."""
    if not api_key or api_key not in settings.get_api_key_set():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing API key.",
            headers={"WWW-Authenticate": "ApiKey"},
        )
    return AuthContext()  # anonymous — user_id="anonymous"


# ---------------------------------------------------------------------------
# Strategy 2: JWT / SSO verification
# ---------------------------------------------------------------------------


async def _verify_jwt(
    credentials: HTTPAuthorizationCredentials | None = Security(_BEARER_SCHEME),
    settings: Settings = Depends(get_settings),
) -> AuthContext:
    """Decode and verify a JWT ``Authorization: Bearer`` token.

    The token is validated against the JWKS endpoint of the SSO provider.
    Claims are mapped to an :class:`AuthContext`.
    """
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing Authorization header.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = credentials.credentials

    # 1. Fetch JWKS
    if not settings.sso_jwks_url:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="SSO_JWKS_URL is not configured.",
        )

    try:
        jwks_data = await _get_jwks(settings.sso_jwks_url)
    except Exception as exc:
        logger.error("Failed to fetch JWKS | error={err}", err=exc)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Unable to reach SSO provider.",
        ) from exc

    # 2. Find the signing key
    try:
        unverified_header = jwt.get_unverified_header(token)
        kid = unverified_header.get("kid")

        public_keys = {
            k["kid"]: k for k in jwks_data.get("keys", [])
        }

        if kid not in public_keys:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="JWT signing key not found in JWKS.",
            )

        signing_key = jwt.algorithms.RSAAlgorithm.from_jwk(
            json.dumps(public_keys[kid])
        )
    except HTTPException:
        raise
    except Exception as exc:
        logger.error("JWKS key resolution failed | error={err}", err=exc)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid JWT header.",
        ) from exc

    # 3. Decode and verify
    try:
        payload = jwt.decode(
            token,
            key=signing_key,
            algorithms=[settings.sso_algorithm],
            issuer=settings.sso_issuer or None,
            audience=settings.sso_audience or None,
            options={
                "verify_iss": bool(settings.sso_issuer),
                "verify_aud": bool(settings.sso_audience),
            },
        )
    except jwt.ExpiredSignatureError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="JWT token has expired.",
        ) from exc
    except jwt.InvalidTokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid JWT token: {exc}",
        ) from exc

    # 4. Map claims → AuthContext
    # Standard OIDC claims; adapt to your SSO provider's claim structure.
    user_id = payload.get("sub", "unknown")
    email = payload.get("email")

    # Roles — support Keycloak, Auth0, and custom claim structures
    roles: list[str] = (
        payload.get("roles")
        or payload.get("realm_access", {}).get("roles")
        or payload.get("https://your-app.com/roles")
        or []
    )
    permissions: list[str] = payload.get("permissions", [])

    logger.info(
        "JWT verified | user_id={uid} | email={email} | roles={roles}",
        uid=user_id,
        email=email,
        roles=roles,
    )

    return AuthContext(
        user_id=user_id,
        email=email,
        roles=list(roles),
        permissions=list(permissions),
        metadata={
            k: v
            for k, v in payload.items()
            if k not in {"sub", "email", "roles", "permissions", "exp", "iat", "iss", "aud"}
        },
    )


# ---------------------------------------------------------------------------
# Public dependency — auto-dispatched by auth_mode
# ---------------------------------------------------------------------------


async def get_current_user(
    # Inject both header schemes — FastAPI will resolve whichever is present.
    api_key: str | None = Security(_API_KEY_HEADER),
    credentials: HTTPAuthorizationCredentials | None = Security(_BEARER_SCHEME),
    settings: Settings = Depends(get_settings),
) -> AuthContext:
    """Return an :class:`AuthContext` for the current request.

    Dispatches to the appropriate strategy based on ``AUTH_MODE``:
    * ``api_key`` → validates ``X-API-KEY`` header.
    * ``sso``     → validates ``Authorization: Bearer <JWT>`` header.
    """
    mode = settings.auth_mode.lower()

    if mode == "sso":
        return await _verify_jwt(credentials=credentials, settings=settings)

    # Default: legacy api_key mode
    return await _verify_api_key(api_key=api_key, settings=settings)


# ---------------------------------------------------------------------------
# Role-based access helper
# ---------------------------------------------------------------------------


def require_role(*roles: str):
    """FastAPI dependency factory that enforces at least one of the given roles.

    Usage::

        @router.post("/admin/reindex")
        async def reindex(
            auth: AuthContext = Depends(require_role("admin")),
        ):
            ...
    """

    async def _checker(
        auth: AuthContext = Depends(get_current_user),
    ) -> AuthContext:
        if auth.is_anonymous:
            # In api_key mode, skip role check (backward compat)
            return auth
        if not any(auth.has_role(r) for r in roles):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Requires one of roles: {list(roles)}",
            )
        return auth

    return Depends(_checker)
