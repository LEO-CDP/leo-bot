"""Persisted Redis notifications for asynchronous knowledge ingestion."""

import json
from contextlib import asynccontextmanager
from typing import Any, AsyncGenerator

from redis import Redis
from redis.asyncio import Redis as AsyncRedis
from redis.asyncio.client import PubSub
from redis.maint_notifications import MaintNotificationsConfig

from leoai.infrastructure.cache.chat import CHAT_CACHE_REVISION_KEY
from leoai.enterprise.cache import EnterpriseChatCache
from leobot_apps.main_config import REDIS_HOST, REDIS_PORT, REDIS_USER_SESSION_DB

EVENT_TTL_SECONDS = 3600
TERMINAL_STATUSES = {"active", "failed"}
MAINTENANCE_NOTIFICATIONS_DISABLED = MaintNotificationsConfig(enabled=False)


def knowledge_ingestion_source_event_key(source_id: str) -> str:
    return f"knowledge-ingestion:source:{source_id}"


def knowledge_ingestion_run_event_key(work_run_id: str) -> str:
    return f"knowledge-ingestion:run:{work_run_id}"


def publish_knowledge_ingestion_event(
    *,
    tenant_id: str,
    source_id: str,
    work_run_id: str,
    status: str,
    dagster_run_id: str | None = None,
    chunk_count: int | None = None,
    progress: int | None = None,
    phase: str | None = None,
    error: str | None = None,
) -> dict[str, Any]:
    event: dict[str, Any] = {
        "source_id": source_id,
        "work_run_id": work_run_id,
        "status": status,
    }
    if dagster_run_id:
        event["dagster_run_id"] = dagster_run_id
    if chunk_count is not None:
        event["chunk_count"] = chunk_count
    if progress is not None:
        event["progress"] = max(0, min(100, int(progress)))
    if phase:
        event["phase"] = phase
    if error:
        event["error"] = error
    encoded = json.dumps(event, separators=(",", ":"))
    keys = (
        knowledge_ingestion_source_event_key(source_id),
        knowledge_ingestion_run_event_key(work_run_id),
    )
    with Redis(
        host=REDIS_HOST,
        port=REDIS_PORT,
        db=REDIS_USER_SESSION_DB,
        decode_responses=True,
        socket_connect_timeout=2,
        socket_timeout=2,
        maint_notifications_config=MAINTENANCE_NOTIFICATIONS_DISABLED,
    ) as client:
        with client.pipeline(transaction=True) as transaction:
            transaction.incr(CHAT_CACHE_REVISION_KEY)
            transaction.incr(EnterpriseChatCache.revision_key(tenant_id))
            for key in keys:
                transaction.set(key, encoded, ex=EVENT_TTL_SECONDS)
                transaction.publish(key, encoded)
            transaction.execute()
    return event


async def get_knowledge_ingestion_event(source_id: str) -> dict[str, Any] | None:
    async with AsyncRedis(
        host=REDIS_HOST,
        port=REDIS_PORT,
        db=REDIS_USER_SESSION_DB,
        decode_responses=True,
        socket_connect_timeout=2,
        socket_timeout=2,
        maint_notifications_config=MAINTENANCE_NOTIFICATIONS_DISABLED,
    ) as client:
        value = await client.get(knowledge_ingestion_source_event_key(source_id))
    return decode_knowledge_ingestion_event(value, source_id) if value else None


@asynccontextmanager
async def subscribe_knowledge_ingestion_events(
    source_id: str,
) -> AsyncGenerator[tuple[AsyncRedis, PubSub], None]:
    async with AsyncRedis(
        host=REDIS_HOST,
        port=REDIS_PORT,
        db=REDIS_USER_SESSION_DB,
        decode_responses=True,
        socket_connect_timeout=2,
        socket_timeout=2,
        maint_notifications_config=MAINTENANCE_NOTIFICATIONS_DISABLED,
    ) as client:
        async with client.pubsub(ignore_subscribe_messages=True) as subscription:
            await subscription.subscribe(
                knowledge_ingestion_source_event_key(source_id)
            )
            yield client, subscription


def decode_knowledge_ingestion_event(
    data: str | bytes, source_id: str
) -> dict[str, Any]:
    event = json.loads(data)
    if (
        not isinstance(event, dict)
        or event.get("source_id") != source_id
        or event.get("status") not in {"processing", *TERMINAL_STATUSES}
        or not isinstance(event.get("work_run_id"), str)
    ):
        raise ValueError("Invalid knowledge ingestion event")
    return event
