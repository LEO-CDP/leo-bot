"""Tenant-scoped Redis cache for executive chat responses."""

from __future__ import annotations

import asyncio
import hashlib
import json
from typing import Any

from redis import Redis

from leobot_apps.main_config import REDIS_HOST, REDIS_PORT, REDIS_USER_SESSION_DB

ENTERPRISE_CHAT_CACHE_TTL_SECONDS = 300
ENTERPRISE_CHAT_CACHE_VERSION = "v9"
ENTERPRISE_QUESTION_PREFERENCE_VERSION = "v1"

STORE_SCRIPT = """
if (redis.call('GET', KEYS[1]) or '0') ~= ARGV[1] then
    return 0
end
redis.call('SET', KEYS[2], ARGV[2], 'EX', ARGV[3])
return 1
"""


class EnterpriseChatCache:
    def __init__(
        self,
        client: Redis | None = None,
        *,
        ttl_seconds: int = ENTERPRISE_CHAT_CACHE_TTL_SECONDS,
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
    def revision_key(cls, tenant_id: str) -> str:
        return (
            f"enterprise-chat:{ENTERPRISE_CHAT_CACHE_VERSION}:"
            f"{cls.tenant_digest(tenant_id)}:revision"
        )

    @classmethod
    def response_key(cls, tenant_id: str, payload: dict[str, Any]) -> str:
        encoded = json.dumps(
            payload,
            sort_keys=True,
            ensure_ascii=False,
            separators=(",", ":"),
            allow_nan=False,
        )
        digest = hashlib.sha256(encoded.encode("utf-8")).hexdigest()
        return (
            f"enterprise-chat:{ENTERPRISE_CHAT_CACHE_VERSION}:"
            f"{cls.tenant_digest(tenant_id)}:response:{digest}"
        )

    async def get(
        self, tenant_id: str, payload: dict[str, Any]
    ) -> dict[str, Any] | None:
        revision_key = self.revision_key(tenant_id)
        response_key = self.response_key(tenant_id, payload)
        revision, stored = await asyncio.to_thread(
            self.client.mget, revision_key, response_key
        )
        if stored is None:
            return None
        entry = json.loads(stored)
        if not isinstance(entry, dict):
            raise ValueError("Invalid enterprise chat cache entry.")
        current_revision = (
            revision.decode("utf-8") if isinstance(revision, bytes) else revision
        ) or "0"
        if entry.get("revision") != current_revision:
            return None
        response = entry.get("response")
        if (
            not isinstance(response, dict)
            or response.get("tenant_id") != tenant_id
            or not isinstance(response.get("answer"), str)
            or not response["answer"].strip()
        ):
            raise ValueError("Invalid cached enterprise chat response.")
        return response

    async def set(
        self,
        tenant_id: str,
        payload: dict[str, Any],
        response: dict[str, Any],
    ) -> bool:
        revision_key = self.revision_key(tenant_id)
        response_key = self.response_key(tenant_id, payload)
        revision = await asyncio.to_thread(self.client.get, revision_key)
        current_revision = (
            revision.decode("utf-8") if isinstance(revision, bytes) else revision
        ) or "0"
        encoded = json.dumps(
            {"revision": current_revision, "response": response},
            ensure_ascii=False,
            separators=(",", ":"),
            allow_nan=False,
        )
        return bool(
            await asyncio.to_thread(
                self.client.eval,
                STORE_SCRIPT,
                2,
                revision_key,
                response_key,
                current_revision,
                encoded,
                self.ttl_seconds,
            )
        )

    async def invalidate_tenant(self, tenant_id: str) -> None:
        await asyncio.to_thread(self.client.incr, self.revision_key(tenant_id))

    @classmethod
    def preference_key(
        cls, tenant_id: str, subject: str, role: str
    ) -> str:
        scope = hashlib.sha256(
            f"{tenant_id}\0{subject}\0{role}".encode("utf-8")
        ).hexdigest()
        return (
            "enterprise-questions:"
            f"{ENTERPRISE_QUESTION_PREFERENCE_VERSION}:"
            f"{scope}"
        )

    async def get_preferences(
        self, tenant_id: str, subject: str, role: str
    ) -> dict[str, Any]:
        stored = await asyncio.to_thread(
            self.client.get,
            self.preference_key(tenant_id, subject, role),
        )
        if stored is None:
            return {}
        value = json.loads(stored)
        if not isinstance(value, dict):
            raise ValueError("Invalid enterprise question preferences.")
        return value

    async def set_preferences(
        self,
        tenant_id: str,
        subject: str,
        role: str,
        preferences: dict[str, Any],
    ) -> None:
        await asyncio.to_thread(
            self.client.set,
            self.preference_key(tenant_id, subject, role),
            json.dumps(
                preferences,
                ensure_ascii=False,
                separators=(",", ":"),
                allow_nan=False,
            ),
        )
