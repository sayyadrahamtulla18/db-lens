"""Shared, thread-safe Redis client provider with graceful offline fallback."""
import logging
import os
import threading
from typing import Any, Optional

logger = logging.getLogger("dblens.redis")

_lock = threading.Lock()
_cached_client: Any = None
_initialized: bool = False


def get_redis_client(redis_url: Optional[str] = None) -> Optional[Any]:
    """
    Returns a shared Redis client if reachable, or None when Redis is offline.
    Avoids duplicating connection pools across auth, rate limiting, and job state.
    """
    global _cached_client, _initialized
    if _initialized and redis_url is None:
        return _cached_client

    with _lock:
        if _initialized and redis_url is None:
            return _cached_client

        target_url = redis_url or os.getenv("REDIS_URL", "redis://localhost:6379/0")
        try:
            import redis  # type: ignore

            client = redis.Redis.from_url(
                target_url,
                decode_responses=True,
                socket_connect_timeout=0.5,
                socket_timeout=1.0,
            )
            client.ping()
            if redis_url is None:
                _cached_client = client
                _initialized = True
            return client
        except Exception as exc:
            logger.info("Redis unavailable (%s); using in-memory fallback", exc)
            if redis_url is None:
                _cached_client = None
                _initialized = True
            return None
