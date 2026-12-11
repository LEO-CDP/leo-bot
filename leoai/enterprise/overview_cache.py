"""Process-local cache for tenant-scoped dashboard overview aggregates."""

from __future__ import annotations

import copy
import time
from typing import Any


DASHBOARD_OVERVIEW_CACHE_TTL_SECONDS = 180


class DashboardOverviewCache:
    def __init__(
        self,
        *,
        ttl_seconds: int = DASHBOARD_OVERVIEW_CACHE_TTL_SECONDS,
        clock=time.monotonic,
    ):
        self.ttl_seconds = ttl_seconds
        self._clock = clock
        self._entries: dict[str, tuple[float, dict[str, Any]]] = {}

    async def get(self, tenant_id: str) -> dict[str, Any] | None:
        entry = self._entries.get(tenant_id)
        if entry is None:
            return None
        expires_at, overview = entry
        if self._clock() >= expires_at:
            self._entries.pop(tenant_id, None)
            return None
        return copy.deepcopy(overview)

    async def set(self, tenant_id: str, overview: dict[str, Any]) -> None:
        if overview.get("tenant_id") != tenant_id:
            raise ValueError("Dashboard overview tenant does not match cache key.")
        self._entries[tenant_id] = (
            self._clock() + self.ttl_seconds,
            copy.deepcopy(overview),
        )

    async def invalidate_tenant(self, tenant_id: str) -> None:
        self._entries.pop(tenant_id, None)
