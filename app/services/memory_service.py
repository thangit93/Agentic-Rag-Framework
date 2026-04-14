"""
app/services/memory_service.py
────────────────────────────────
Memory Layer — Redis-backed short-term conversation memory.

Uses ``RedisChatMessageHistory`` from ``langchain_community`` to persist
and retrieve per-session chat history in Redis.

The ``get_message_history`` factory is the callable expected by
``RunnableWithMessageHistory`` / ``ConversationBufferMemory``.

Usage
-----
    from app.services.memory_service import get_message_history

    history = get_message_history("user-42-session-abc")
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


def get_message_history(session_id: str) -> RedisChatMessageHistory:
    """Return a :class:`RedisChatMessageHistory` for the given *session_id*.

    Parameters
    ----------
    session_id:
        A unique identifier for the conversation session (provided by the
        API caller in the request payload).

    Returns
    -------
    RedisChatMessageHistory
        A LangChain chat-message-history object backed by Redis.
    """
    settings = get_settings()
    history = RedisChatMessageHistory(
        session_id=session_id,
        url=settings.redis_url,
        key_prefix=_KEY_PREFIX,
        ttl=_SESSION_TTL_SECONDS,
    )
    logger.debug(
        "Memory: retrieved history | session_id={sid} | messages={count}",
        sid=session_id,
        count=len(history.messages),
    )
    return history
