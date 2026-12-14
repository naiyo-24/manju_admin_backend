import json
import os
from typing import Any, Optional

import redis

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")

_redis_client: Optional[redis.Redis] = None


def get_redis_client() -> Optional[redis.Redis]:
    global _redis_client
    if _redis_client is None:
        try:
            _redis_client = redis.Redis.from_url(
                REDIS_URL,
                decode_responses=True,
                socket_connect_timeout=1.0,
                socket_timeout=1.0,
            )
        except Exception:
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
        return None


def set_cache(key: str, value: Any, ttl: int = 300) -> None:
    """Store JSON-serialized value in Redis with TTL (seconds); ignores errors."""
    client = get_redis_client()
    if not client:
        return
    try:
        client.setex(key, ttl, json.dumps(value, default=str))
    except Exception:
        pass


def delete_cache(*keys: str) -> None:
    """Delete one or more exact cache keys; ignores errors."""
    client = get_redis_client()
    if not client or not keys:
        return
    try:
        client.delete(*keys)
    except Exception:
        pass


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
        pass


def get_version(namespace: str) -> str:
    """Return the current integer version for a cache namespace, defaulting to '1'."""
    client = get_redis_client()
    if not client:
        return "1"
    try:
        key = f"{namespace}:version"
        val = client.get(key)
        if val is None:
            client.setnx(key, "1")
            return "1"
        return str(val)
    except Exception:
        return "1"


def bump_version(namespace: str) -> None:
    """Atomically increment the version counter for a cache namespace (O(1) invalidation)."""
    client = get_redis_client()
    if not client:
        return
    try:
        client.incr(f"{namespace}:version")
    except Exception:
        pass
