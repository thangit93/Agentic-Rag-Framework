"""
app/infrastructure/redis_client.py
────────────────────────────────────
Thin Redis connection wrapper.

Provides a lazily-initialised, application-scoped Redis client that can be
reused across the codebase without creating new connections on every call.

Usage
-----
    from app.infrastructure.redis_client import get_redis_client

    client = get_redis_client()
    client.ping()
"""

from __future__ import annotations

from functools import lru_cache

import redis

from app.core.config import get_settings
from app.infrastructure.logger import logger


@lru_cache(maxsize=1)
def get_redis_client() -> redis.Redis:
    """Return a cached, connection-pooled :class:`redis.Redis` instance.

    The client is configured from ``settings.redis_url`` and uses a
    connection pool so it is safe to share across async tasks.

    Raises
    ------
    redis.exceptions.ConnectionError
        If Redis is unreachable at startup.
    """
    settings = get_settings()
    client: redis.Redis = redis.Redis.from_url(
        settings.redis_url,
        decode_responses=True,
        socket_connect_timeout=5,
    )
    try:
        client.ping()
        logger.info("Redis connected | url={url}", url=settings.redis_url)
    except redis.exceptions.ConnectionError as exc:
        logger.error(
            "Redis connection failed | url={url} | error={err}",
            url=settings.redis_url,
            err=exc,
        )
        raise

    return client
