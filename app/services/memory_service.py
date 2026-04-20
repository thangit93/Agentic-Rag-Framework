"""
app/services/memory_service.py
────────────────────────────────
Memory Layer — Redis-backed short-term conversation memory.

Uses ``RedisChatMessageHistory`` from ``langchain_community`` to persist
and retrieve per-session chat history in Redis.

The ``get_message_history`` factory is the callable expected by
``RunnableWithMessageHistory`` / ``ConversationBufferMemory``.

User isolation
--------------
When a ``user_id`` is provided, the Redis key is namespaced by user:
``ai_framework:chat_history:{user_id}:{session_id}``.
This ensures User A cannot read history belonging to User B.

Usage
-----
    from app.services.memory_service import get_message_history

    history = get_message_history("session-abc", user_id="user-42")
    history.add_user_message("Hello!")
    history.add_ai_message("Hi there!")
"""

from __future__ import annotations

from langchain_community.chat_message_histories import RedisChatMessageHistory

from app.core.config import get_settings
from app.infrastructure.logger import logger

# Key prefix used in Redis to namespace session keys.
_KEY_PREFIX = "ai_framework:chat_history:"

# TTL (seconds) for session history. 1 hour by default.
_SESSION_TTL_SECONDS = 3_600


def get_message_history(
    session_id: str,
    user_id: str = "anonymous",
) -> RedisChatMessageHistory:
    """Return a :class:`RedisChatMessageHistory` for the given *session_id*.

    Parameters
    ----------
    session_id:
        A unique identifier for the conversation session (provided by the
        API caller in the request payload).
    user_id:
        The authenticated user's ID.  Used to namespace the Redis key
        so that different users' histories are isolated.

    Returns
    -------
    RedisChatMessageHistory
        A LangChain chat-message-history object backed by Redis.
    """
    settings = get_settings()

    # Namespace: ai_framework:chat_history:{user_id}:{session_id}
    namespaced_session = f"{user_id}:{session_id}"

    history = RedisChatMessageHistory(
        session_id=namespaced_session,
        url=settings.redis_url,
        key_prefix=_KEY_PREFIX,
        ttl=_SESSION_TTL_SECONDS,
    )
    logger.debug(
        "Memory: retrieved history | user_id={uid} | session_id={sid} | messages={count}",
        uid=user_id,
        sid=session_id,
        count=len(history.messages),
    )
    return history
