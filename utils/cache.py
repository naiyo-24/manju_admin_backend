import json
import os
import time
from typing import Any, Optional

import redis

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
CIRCUIT_COOLDOWN_SECONDS = 20.0

_redis_client: Optional[redis.Redis] = None
_circuit_open_until: float = 0.0


def _trip_circuit() -> None:
    global _circuit_open_until
    _circuit_open_until = time.monotonic() + CIRCUIT_COOLDOWN_SECONDS


def get_redis_client() -> Optional[redis.Redis]:
    global _redis_client
    if time.monotonic() < _circuit_open_until:
        return None
    if _redis_client is None:
        try:
            _redis_client = redis.Redis.from_url(
                REDIS_URL,
                decode_responses=True,
                socket_connect_timeout=0.25,
                socket_timeout=0.25,
            )
        except Exception:
            _trip_circuit()
            return None
    return _redis_client


def get_cache(key: str) -> Optional[Any]:
    """Fetch JSON-serialized value from Redis; returns None on miss or error."""
    client = get_redis_client()
    if not client:
        return None
    try:
        raw = client.get(key)
        return json.loads(raw) if raw is not None else None
    except Exception:
        _trip_circuit()
        return None


def set_cache(key: str, value: Any, ttl: int = 86400) -> None:
    """Store JSON-serialized value in Redis with TTL (seconds); ignores errors."""
    client = get_redis_client()
    if not client:
        return
    try:
        client.setex(key, ttl, json.dumps(value, default=str))
    except Exception:
        _trip_circuit()


def delete_cache(*keys: str) -> None:
    """Delete one or more exact cache keys; ignores errors."""
    client = get_redis_client()
    if not client or not keys:
        return
    try:
        client.delete(*keys)
    except Exception:
        _trip_circuit()


def delete_cache_pattern(pattern: str) -> None:
    """Delete all cache keys matching a glob pattern (e.g. 'doctors:*'); ignores errors."""
    client = get_redis_client()
    if not client:
        return
    try:
        keys = list(client.scan_iter(match=pattern, count=100))
        if keys:
            client.delete(*keys)
    except Exception:
        _trip_circuit()


def get_version(namespace: str) -> Optional[str]:
    """Return current version for a namespace ('0' if missing, None if Redis is unavailable)."""
    client = get_redis_client()
    if not client:
        return None
    try:
        val = client.get(f"{namespace}:version")
        return str(val) if val is not None else "0"
    except Exception:
        _trip_circuit()
        return None


def bump_version(namespace: str) -> None:
    """Atomically increment the version counter for a cache namespace (O(1) invalidation)."""
    client = get_redis_client()
    if not client:
        return
    try:
        client.incr(f"{namespace}:version")
    except Exception:
        _trip_circuit()
