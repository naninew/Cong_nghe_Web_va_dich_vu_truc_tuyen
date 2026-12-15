"""
Redis Cache & Shared Job/Session Store.

Provides an async JSON cache and cross-worker state store backed by Redis when
``REDIS_URL`` is configured, with automatic fallback to an in-process memory
store so unit tests and local single-process runs work with zero external
dependencies.
"""

import json
import time
from typing import Any, Dict, Optional

from .config import settings


class CacheStore:
    """Async Redis wrapper with graceful in-memory fallback."""

    def __init__(self) -> None:
        self._client = None
        self._init_attempted = False
        self._memory: Dict[str, tuple[float, str]] = {}

    async def _get_redis(self):
        if not settings.REDIS_URL:
            return None
        if self._client is not None:
            return self._client
        if self._init_attempted:
            return None
        self._init_attempted = True
        try:
            import redis.asyncio as aioredis

            client = aioredis.from_url(
                settings.REDIS_URL,
                encoding="utf-8",
                decode_responses=True,
                socket_connect_timeout=1.5,
                socket_timeout=1.5,
            )
            await client.ping()
            self._client = client
            return self._client
        except Exception:
            self._client = None
            return None

    async def ping(self) -> str:
        """Return health status of Redis backend ('ok', 'disabled', or 'error')."""
        if not settings.REDIS_URL:
            return "disabled"
        try:
            client = await self._get_redis()
            if client is None:
                # Retry once in case Redis booted just after backend
                self._init_attempted = False
                client = await self._get_redis()
            if client is None:
                return "error"
            await client.ping()
            return "ok"
        except Exception:
            return "error"

    async def get_json(self, key: str) -> Optional[Any]:
        client = await self._get_redis()
        if client is not None:
            try:
                raw = await client.get(key)
                return json.loads(raw) if raw is not None else None
            except Exception:
                pass

        entry = self._memory.get(key)
        if not entry:
            return None
        expires_at, raw = entry
        if expires_at and time.time() > expires_at:
            self._memory.pop(key, None)
            return None
        return json.loads(raw)

    async def set_json(self, key: str, value: Any, ttl_seconds: int = 3600) -> None:
        payload = json.dumps(value, default=str)
        client = await self._get_redis()
        if client is not None:
            try:
                await client.set(key, payload, ex=ttl_seconds)
                return
            except Exception:
                pass

        expires_at = (time.time() + ttl_seconds) if ttl_seconds > 0 else 0.0
        self._memory[key] = (expires_at, payload)

    async def pop_json(self, key: str) -> Optional[Any]:
        val = await self.get_json(key)
        await self.delete(key)
        return val

    async def delete(self, key: str) -> None:
        self._memory.pop(key, None)
        client = await self._get_redis()
        if client is not None:
            try:
                await client.delete(key)
            except Exception:
                pass

    async def delete_prefix(self, prefix: str) -> None:
        for k in list(self._memory.keys()):
            if k.startswith(prefix):
                self._memory.pop(k, None)
        client = await self._get_redis()
        if client is not None:
            try:
                keys = [k async for k in client.scan_iter(match=f"{prefix}*")]
                if keys:
                    await client.delete(*keys)
            except Exception:
                pass


cache_store = CacheStore()
