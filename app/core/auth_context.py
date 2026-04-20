"""
app/core/auth_context.py
─────────────────────────
Portable user identity extracted from the authentication layer.

``AuthContext`` is the single source of truth for "who is this user"
throughout the framework — Agent, RAG, Memory, and API layers all
receive an ``AuthContext`` instead of raw tokens or API keys.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class AuthContext:
    """Immutable identity object created by the auth layer.

    Attributes
    ----------
    user_id:
        Unique user identifier.  In SSO mode this is the JWT ``sub``
        claim.  In api_key mode this defaults to ``"anonymous"``.
    email:
        User email address (optional).
    roles:
        High-level role names from the identity provider
        (e.g. ``["admin", "analyst"]``).
    permissions:
        Fine-grained permission strings
        (e.g. ``["docs:read", "docs:accounting"]``).
    metadata:
        Any extra claims from the JWT that downstream logic may need.
    """

    user_id: str = "anonymous"
    email: str | None = None
    roles: list[str] = field(default_factory=list)
    permissions: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    # ── Convenience helpers ───────────────────────────────────────────────

    def has_role(self, role: str) -> bool:
        """Check whether this user has the given *role*."""
        return role in self.roles

    def has_permission(self, perm: str) -> bool:
        """Check whether this user has the given *permission*."""
        return perm in self.permissions

    @property
    def is_admin(self) -> bool:
        """Shortcut: does this user carry the ``admin`` role?"""
        return self.has_role("admin")

    @property
    def is_anonymous(self) -> bool:
        """Return ``True`` when running in legacy api_key mode."""
        return self.user_id == "anonymous"
