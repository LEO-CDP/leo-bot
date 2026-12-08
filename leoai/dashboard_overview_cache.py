"""Tenant-scoped Redis cache for dashboard overview aggregates."""

from __future__ import annotations

import asyncio
import hashlib
import json
from typing import Any

from redis import Redis

from main_config import REDIS_HOST, REDIS_PORT, REDIS_USER_SESSION_DB

DASHBOARD_OVERVIEW_CACHE_TTL_SECONDS = 180
DASHBOARD_OVERVIEW_CACHE_VERSION = "v2"


class DashboardOverviewCache:
    def __init__(
        self,
        client: Redis | None = None,
        *,
        ttl_seconds: int = DASHBOARD_OVERVIEW_CACHE_TTL_SECONDS,
    ):
        self.client = client if client is not None else Redis(
            host=REDIS_HOST,
            port=REDIS_PORT,
            db=REDIS_USER_SESSION_DB,
            decode_responses=True,
            socket_connect_timeout=1,
            socket_timeout=1,
        )
        self.ttl_seconds = ttl_seconds

    @staticmethod
    def tenant_digest(tenant_id: str) -> str:
        return hashlib.sha256(tenant_id.encode("utf-8")).hexdigest()

    @classmethod
    def key(cls, tenant_id: str) -> str:
        return (
            f"dashboard-overview:{DASHBOARD_OVERVIEW_CACHE_VERSION}:"
            f"{cls.tenant_digest(tenant_id)}"
        )

    async def get(self, tenant_id: str) -> dict[str, Any] | None:
        stored = await asyncio.to_thread(self.client.get, self.key(tenant_id))
        if stored is None:
            return None
        entry = json.loads(stored)
        if not isinstance(entry, dict) or entry.get("tenant_id") != tenant_id:
            raise ValueError("Invalid dashboard overview cache entry.")
        return entry

    async def set(self, tenant_id: str, overview: dict[str, Any]) -> None:
        if overview.get("tenant_id") != tenant_id:
            raise ValueError("Dashboard overview tenant does not match cache key.")
        encoded = json.dumps(
            overview,
            ensure_ascii=False,
            separators=(",", ":"),
            allow_nan=False,
        )
        await asyncio.to_thread(
            self.client.set,
            self.key(tenant_id),
            encoded,
            ex=self.ttl_seconds,
        )

    async def invalidate_tenant(self, tenant_id: str) -> None:
        await asyncio.to_thread(self.client.delete, self.key(tenant_id))
