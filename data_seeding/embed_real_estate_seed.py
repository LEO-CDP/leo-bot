#!/usr/bin/env python3
"""Replace deterministic demo vectors with real semantic embeddings."""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Sequence
from uuid import UUID

import numpy as np
from redis.exceptions import RedisError

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from leoai.ai.client import get_embedding_model
from leoai.infrastructure.database import (
    DEFAULT_EMBED_DIM,
    get_async_pg_conn,
    to_pgvector,
    validate_embedding,
)
from leoai.enterprise.cache import EnterpriseChatCache

DEFAULT_TENANT_ID = "enterprise_demo"
DEFAULT_BATCH_SIZE = 16


async def embed_pending_chunks(
    *,
    tenant_id: str,
    embedding_model: Any,
    batch_size: int = DEFAULT_BATCH_SIZE,
    connection_factory=get_async_pg_conn,
) -> int:
    if embedding_model.dimensions != DEFAULT_EMBED_DIM:
        raise RuntimeError(
            f"knowledge_chunks requires {DEFAULT_EMBED_DIM}-dimensional "
            f"embeddings; {embedding_model.model_name} returns "
            f"{embedding_model.dimensions}."
        )
    async with connection_factory(tenant_id) as conn:
        rows = await conn.fetch(
            """
            SELECT kc.id, kc.source_id, kc.content
            FROM knowledge_chunks AS kc
            JOIN knowledge_sources AS ks
              ON ks.tenant_id = kc.tenant_id
             AND ks.id = kc.source_id
            WHERE kc.tenant_id = $1
              AND ks.tenant_id = $1
              AND ks.metadata->>'synthetic' = 'true'
              AND (
                  kc.metadata->>'embedding_seed' = 'deterministic'
                  OR ks.metadata->>'embedding_status' = 'pending_semantic'
                  OR (
                      kc.metadata->>'embedding_provider' IS NULL
                      AND kc.metadata->>'embedding_generated_at' IS NULL
                  )
              )
            ORDER BY ks.id, kc.chunk_sequence, kc.id;
            """,
            tenant_id,
        )
        if not rows:
            return 0

        generated_at = datetime.now(timezone.utc).isoformat()
        chunk_metadata = {
            "embedding_provider": embedding_model.provider,
            "embedding_model": embedding_model.model_name,
            "embedding_dimensions": DEFAULT_EMBED_DIM,
            "embedding_generated_at": generated_at,
        }
        source_ids: set[UUID] = set()
        updates: list[tuple[str, str, UUID]] = []
        for offset in range(0, len(rows), batch_size):
            batch = rows[offset:offset + batch_size]
            raw = await asyncio.to_thread(
                embedding_model.encode,
                [row["content"] for row in batch],
                batch_size=batch_size,
                normalize_embeddings=True,
            )
            vectors = np.asarray(raw, dtype=np.float32)
            if vectors.shape != (len(batch), DEFAULT_EMBED_DIM):
                raise RuntimeError(
                    "Embedding provider returned an invalid shape: "
                    f"expected {(len(batch), DEFAULT_EMBED_DIM)}, "
                    f"got {vectors.shape}."
                )
            for row, vector in zip(batch, vectors):
                values = validate_embedding(vector, DEFAULT_EMBED_DIM)
                updates.append(
                    (to_pgvector(values), json.dumps(chunk_metadata), row["id"])
                )
                source_ids.add(row["source_id"])

        async with conn.transaction():
            await conn.executemany(
                """
                UPDATE knowledge_chunks
                SET embedding = $1::vector,
                    metadata = (
                        COALESCE(metadata, '{}'::jsonb) - 'embedding_seed'
                    ) || $2::jsonb
                WHERE tenant_id = $3 AND id = $4;
                """,
                [
                    (vector, metadata, tenant_id, chunk_id)
                    for vector, metadata, chunk_id in updates
                ],
            )
            if source_ids:
                await conn.executemany(
                    """
                    UPDATE knowledge_sources
                    SET metadata = (
                            COALESCE(metadata, '{}'::jsonb) - 'embedding_status'
                        ) || $2::jsonb,
                        updated_at = NOW()
                    WHERE tenant_id = $3 AND id = $1;
                    """,
                    [
                        (source_id, json.dumps(chunk_metadata), tenant_id)
                        for source_id in sorted(source_ids)
                    ],
                )
        try:
            await EnterpriseChatCache().invalidate_tenant(tenant_id)
        except RedisError as exc:
            print(f"Warning: enterprise chat cache invalidation failed: {exc}")
        return len(updates)


async def run(tenant_id: str, batch_size: int) -> int:
    model = get_embedding_model()
    count = await embed_pending_chunks(
        tenant_id=tenant_id,
        embedding_model=model,
        batch_size=batch_size,
    )
    print(
        f"Embedded {count} pending knowledge chunk(s) for tenant "
        f"'{tenant_id}' with {model.provider}/{model.model_name}."
    )
    return count


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Generate semantic embeddings for seeded real-estate knowledge."
    )
    parser.add_argument(
        "--tenant",
        default=os.getenv("LEO_DEFAULT_TENANT_ID", DEFAULT_TENANT_ID),
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=DEFAULT_BATCH_SIZE,
    )
    args = parser.parse_args(argv)
    if not args.tenant.strip() or len(args.tenant) > 50:
        parser.error("--tenant must contain 1 to 50 characters.")
    if args.batch_size < 1 or args.batch_size > 100:
        parser.error("--batch-size must be between 1 and 100.")
    return args


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    asyncio.run(run(args.tenant.strip(), args.batch_size))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
