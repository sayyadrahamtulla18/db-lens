"""Global API Rate Limiting Middleware backed by Redis with in-memory fallback."""
import asyncio
import ipaddress
import logging
import os
import threading
import time
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple

from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

logger = logging.getLogger("dblens.rate_limit")

# Increments the counter and installs the window TTL atomically. The TTL check also
# repairs legacy keys that were created without an expiry.
INCREMENT_SCRIPT = """
local count = redis.call('INCR', KEYS[1])
if count == 1 or redis.call('TTL', KEYS[1]) < 0 then
    redis.call('EXPIRE', KEYS[1], ARGV[1])
end
return count
"""


class ApiRateLimitMiddleware(BaseHTTPMiddleware):
    """Enforces per-IP fixed-window rate limits across Python FastAPI endpoints."""

    def __init__(self, app, max_requests: int = 120, window_seconds: int = 60) -> None:
        super().__init__(app)
        self.max_requests = max(1, int(os.getenv("DBLENS_API_RATE_LIMIT", str(max_requests))))
        self.window_seconds = max(1, int(os.getenv("DBLENS_API_RATE_WINDOW", str(window_seconds))))
        self.fallback_capacity = max(
            1, int(os.getenv("DBLENS_RATE_LIMIT_FALLBACK_CAPACITY", "10000"))
        )
        self._redis_url = os.getenv("REDIS_URL", "redis://localhost:6379/0")
        self._redis_client = None
        self._redis_retry_at = 0.0
        self._redis_lock = asyncio.Lock()
        self._lock = threading.RLock()
        self._memory_windows: Dict[str, Tuple[int, float]] = {}
        self._trusted_networks = self._parse_trusted_networks(
            os.getenv("DBLENS_TRUSTED_PROXIES", "127.0.0.1,::1")
        )

    @staticmethod
    def _parse_trusted_networks(raw: str) -> List:
        networks: List = []
        for part in (raw or "").split(","):
            value = part.strip()
            if not value:
                continue
            try:
                networks.append(ipaddress.ip_network(value, strict=False))
            except ValueError:
                logger.warning("Ignoring invalid trusted proxy entry: %s", value)
        return networks

    def reset_limits(self) -> None:
        with self._lock:
            self._memory_windows.clear()

    async def dispatch(self, request: Request, call_next):
        path = request.url.path or ""
        if request.method == "OPTIONS" or path == "/api/health" or not path.startswith("/api/"):
            return await call_next(request)

        client_ip = self._resolve_client_ip(request)
        count, retry_after = await self._increment(f"py:rate_limit:{client_ip}")
        remaining = max(0, self.max_requests - count)

        if count > self.max_requests:
            return JSONResponse(
                status_code=429,
                content={
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "status": 429,
                    "error": "Too Many Requests",
                    "detail": "API rate limit exceeded. Please slow down.",
                    "message": "API rate limit exceeded. Please slow down.",
                },
                headers={
                    "Retry-After": str(retry_after),
                    "X-RateLimit-Limit": str(self.max_requests),
                    "X-RateLimit-Remaining": "0",
                },
            )

        response = await call_next(request)
        response.headers["X-RateLimit-Limit"] = str(self.max_requests)
        response.headers["X-RateLimit-Remaining"] = str(remaining)
        return response

    async def _get_redis(self):
        if self._redis_client is not None:
            return self._redis_client
        if time.monotonic() < self._redis_retry_at:
            return None

        async with self._redis_lock:
            if self._redis_client is not None:
                return self._redis_client
            if time.monotonic() < self._redis_retry_at:
                return None
            try:
                import redis.asyncio as redis_async  # type: ignore

                client = redis_async.Redis.from_url(
                    self._redis_url,
                    decode_responses=True,
                    socket_connect_timeout=0.2,
                    socket_timeout=0.2,
                )
                await client.ping()
                self._redis_client = client
                logger.info("Rate limiter connected to Redis at %s", self._redis_url)
            except Exception as exc:
                self._redis_retry_at = time.monotonic() + 30.0
                self._redis_client = None
                logger.debug("Redis rate limiter unavailable, using in-memory fallback: %s", exc)
            return self._redis_client

    async def _mark_redis_down(self, client) -> None:
        self._redis_client = None
        self._redis_retry_at = time.monotonic() + 30.0
        close = getattr(client, "aclose", None) or getattr(client, "close", None)
        if close is None:
            return
        try:
            result = close()
            if asyncio.iscoroutine(result):
                await result
        except Exception:
            pass

    async def _increment(self, key: str) -> Tuple[int, int]:
        client = await self._get_redis()
        if client is not None:
            try:
                count = await client.eval(INCREMENT_SCRIPT, 1, key, self.window_seconds)
                ttl = await client.ttl(key)
                retry_after = int(ttl) if isinstance(ttl, int) and ttl > 0 else self.window_seconds
                return int(count), max(1, retry_after)
            except Exception as exc:
                logger.debug("Redis rate limit fallback: %s", exc)
                await self._mark_redis_down(client)

        return self._memory_increment(key)

    def _memory_increment(self, key: str) -> Tuple[int, int]:
        now = time.monotonic()
        with self._lock:
            self._prune_memory(now)
            count, expires_at = self._memory_windows.get(key, (0, 0.0))
            if now >= expires_at:
                count = 1
                expires_at = now + self.window_seconds
            else:
                count += 1
            self._memory_windows[key] = (count, expires_at)
            return count, max(1, int(expires_at - now))

    def _prune_memory(self, now: float) -> None:
        if len(self._memory_windows) < self.fallback_capacity:
            return
        expired = [
            key for key, (_, expires_at) in self._memory_windows.items() if expires_at <= now
        ]
        for key in expired:
            del self._memory_windows[key]
        while len(self._memory_windows) >= self.fallback_capacity:
            self._memory_windows.pop(next(iter(self._memory_windows)), None)

    def _resolve_client_ip(self, request: Request) -> str:
        remote = request.client.host if request.client else "unknown"
        if not self._is_trusted(remote):
            return remote

        forwarded = request.headers.get("x-forwarded-for")
        if forwarded:
            hops = [hop.strip() for hop in forwarded.split(",") if hop.strip()]
            for candidate in reversed(hops):
                if not self._is_ip_literal(candidate):
                    continue
                if not self._is_trusted(candidate):
                    return candidate

        real_ip = request.headers.get("x-real-ip")
        if real_ip:
            candidate = real_ip.strip()
            if (
                candidate
                and self._is_ip_literal(candidate)
                and not self._is_trusted(candidate)
            ):
                return candidate

        return remote

    @staticmethod
    def _is_ip_literal(value: str) -> bool:
        try:
            ipaddress.ip_address(value)
            return True
        except ValueError:
            return False

    def _is_trusted(self, value: Optional[str]) -> bool:
        if not value:
            return False
        try:
            address = ipaddress.ip_address(value.strip())
        except ValueError:
            return False
        if isinstance(address, ipaddress.IPv6Address) and address.ipv4_mapped:
            address = address.ipv4_mapped
        for network in self._trusted_networks:
            if address.version == network.version and address in network:
                return True
        return False
