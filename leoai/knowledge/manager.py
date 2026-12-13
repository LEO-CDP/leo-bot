# leoai/knowledge_manager.py
"""
Knowledge management for LEO CDP Assistant RAG.

Features:
- Pydantic models for KnowledgeSource and KnowledgeChunk (mirrors SQL schema)
- Async KnowledgeManager with CRUD for sources and chunks
- Batch chunk insertion (efficient)
- Vector similarity search using pgvector cosine distance
- Simple text chunker utility
- EmbeddingProvider protocol (abstracts actual embedding implementation)
- Defensive logging and clear error handling

Assumptions:
- A function `get_async_pg_conn()` exists and returns an asyncpg-compatible connection
  that supports `async with get_async_pg_conn() as conn:` and `await conn.fetch(...)`.
- Postgres has pgvector extension installed and `knowledge_chunks.embedding` is of type VECTOR(768).
- You may need to adapt some SQL parameter binding based on your async driver.
"""

from __future__ import annotations

import asyncio
import json
import logging

from typing import Any, Dict, Iterable, List, Optional, Protocol, Tuple, Union
from uuid import UUID
from uuid6 import uuid7
from datetime import datetime, timezone


# Import your project's DB connection helper
from leoai.ai.client import GeminiClient
from leoai.knowledge.models import DEFAULT_MAX_TOKENS, DEFAULT_OVERLAP_TOKENS, KnowledgeChunk, KnowledgeSource, KnowledgeSourceType, ProcessingStatus, tokenized_chunk_text
from leoai.infrastructure.database import DEFAULT_EMBED_DIM, get_async_pg_conn, parse_embedding, parse_metadata, to_pgvector

logger = logging.getLogger(__name__)
logger.addHandler(logging.NullHandler())

# ---------------------------------------------------------------------
# Constants & Limits
# ---------------------------------------------------------------------
MAX_DOC_TEXT_LENGTH = 100_000
BATCH_INSERT_SIZE = 256  # number of chunks to insert in one transaction

# ---------------------------------------------------------------------
# Embedding Provider Protocol (abstract)
# ---------------------------------------------------------------------


class EmbeddingProvider(Protocol):
    """
    Minimal interface for an embedding provider.
    Implement this protocol with your actual embedding client (OpenAI, Cohere, local, etc.)
    """

    async def embed_texts(self, texts: Iterable[str]) -> List[List[float]]:
        ...


def _ensure_embedding_shape(embedding: List[float], dim: int = DEFAULT_EMBED_DIM) -> None:
    if not isinstance(embedding, list):
        raise ValueError("embedding must be a list of floats")
    if len(embedding) != dim:
        raise ValueError(
            f"embedding must be of length {dim}; got {len(embedding)}")


# ---------------------------------------------------------------------
# KnowledgeManager
# ---------------------------------------------------------------------
class KnowledgeManager:
    """
    Async manager for knowledge sources and chunks.
    Works with Postgres + pgvector assumed for similarity search.
    """

    def __init__(self, embedding_dim: int = DEFAULT_EMBED_DIM, batch_size: int = BATCH_INSERT_SIZE):
        self.embedding_dim = embedding_dim
        self.batch_size = batch_size

    # ---------------------------
    # Sources CRUD
    # ---------------------------
    async def create_source(self, source: KnowledgeSource) -> KnowledgeSource:
        """
        Insert a new knowledge source into DB and return the saved object with timestamps.
        """
        sql = """
        INSERT INTO knowledge_sources
            (
                id, user_id, tenant_id, source_type, name, code_name, uri, status,
                visibility_scope, approval_status, owner_unit, content_version,
                chunk_count,
                logical_source_id, supersedes_source_id, is_current,
                effective_from, effective_until, approved_by, approved_at,
                source_record_id, legal_entity_code, project_id, opportunity_id,
                checksum_sha256, metadata, created_at, updated_at
            )
        VALUES (
            $1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14,
            $15, $16, $17, $18, $19, $20, $21, $22, $23, $24, $25,
            $26, NOW(), NOW()
        )
        RETURNING id, created_at, updated_at;
        """
        try:
            # Ensure enums are passed as strings
            source_type = getattr(source.source_type, "value", source.source_type)
            status_value = getattr(source.status, "value", source.status)
            #
            async with get_async_pg_conn(source.tenant_id) as conn:
                row = await conn.fetchrow(
                    sql,
                    str(source.id),
                    source.user_id,
                    source.tenant_id,
                    source_type,
                    source.name,
                    source.code_name or "",
                    source.uri,
                    status_value,
                    source.visibility_scope,
                    source.approval_status,
                    source.owner_unit,
                    source.content_version,
                    source.chunk_count,
                    source.logical_source_id,
                    source.supersedes_source_id,
                    source.is_current,
                    source.effective_from,
                    source.effective_until,
                    source.approved_by,
                    source.approved_at,
                    source.source_record_id,
                    source.legal_entity_code,
                    str(source.project_id) if source.project_id else None,
                    str(source.opportunity_id) if source.opportunity_id else None,
                    source.checksum_sha256,
                    json.dumps(source.metadata) if source.metadata else None,
                )
                if not row:
                    raise RuntimeError("Failed to create knowledge source.")
                source.id = str(row["id"])
                source.created_at = row["created_at"]
                source.updated_at = row["updated_at"]
                logger.info("Created knowledge source %s", source.id)
                return source
        except Exception as exc:
            logger.exception("Error creating knowledge source: %s", exc)
            raise

    async def get_source(
        self, source_id: Union[UUID, str], *, tenant_id: str
    ) -> Optional[KnowledgeSource]:
        sql = """
        SELECT
            id, user_id, tenant_id, source_type, name, code_name, uri, status,
            visibility_scope, approval_status, owner_unit, content_version,
            chunk_count,
            logical_source_id, supersedes_source_id, is_current,
            effective_from, effective_until, approved_by, approved_at,
            source_record_id, legal_entity_code, project_id, opportunity_id,
            checksum_sha256, metadata, created_at, updated_at
        FROM knowledge_sources
        WHERE id = $1 AND tenant_id = $2;
        """
        try:
            async with get_async_pg_conn(tenant_id) as conn:
                row = await conn.fetchrow(sql, str(source_id), tenant_id)
                if not row:
                    return None
                src = KnowledgeSource(
                    id=UUID(str(row["id"])),
                    user_id=row["user_id"],
                    tenant_id=row["tenant_id"],
                    source_type=KnowledgeSourceType(row["source_type"]),
                    name=row["name"],
                    code_name=row.get("code_name"),
                    uri=row.get("uri"),
                    status=ProcessingStatus(row["status"]),
                    visibility_scope=row["visibility_scope"],
                    approval_status=row["approval_status"],
                    owner_unit=row.get("owner_unit"),
                    content_version=row["content_version"],
                    chunk_count=row["chunk_count"],
                    logical_source_id=row.get("logical_source_id"),
                    supersedes_source_id=row.get("supersedes_source_id"),
                    is_current=row["is_current"],
                    effective_from=row.get("effective_from"),
                    effective_until=row.get("effective_until"),
                    approved_by=row.get("approved_by"),
                    approved_at=row.get("approved_at"),
                    source_record_id=row.get("source_record_id"),
                    legal_entity_code=row.get("legal_entity_code"),
                    project_id=row.get("project_id"),
                    opportunity_id=row.get("opportunity_id"),
                    checksum_sha256=row.get("checksum_sha256"),
                    metadata=row.get("metadata"),
                    created_at=row["created_at"],
                    updated_at=row["updated_at"],
                )
                return src
        except Exception as exc:
            logger.exception(
                "Error fetching knowledge source %s: %s", source_id, exc)
            raise

    async def list_sources(
        self,
        user_id: str,
        tenant_id: str,
        source_type: Optional[KnowledgeSourceType] = None,
        status: Optional[ProcessingStatus] = None,
        limit: int = 50,
        offset: int = 0,
        cursor_updated_at: datetime | None = None,
        cursor_id: Union[UUID, str] | None = None,
    ) -> List[KnowledgeSource]:
        limit = max(1, min(limit, 500))
        base = """
        SELECT
            id, user_id, tenant_id, source_type, name, code_name, uri, status,
            visibility_scope, approval_status, owner_unit, content_version,
            chunk_count,
            logical_source_id, supersedes_source_id, is_current,
            effective_from, effective_until, approved_by, approved_at,
            source_record_id, legal_entity_code, project_id, opportunity_id,
            checksum_sha256, metadata, created_at, updated_at
        FROM knowledge_sources
        WHERE user_id = $1 AND tenant_id = $2
        """
        params: List[Any] = [user_id, tenant_id]
        idx = 3
        if source_type:
            base += f" AND source_type = ${idx}"
            params.append(source_type.value)
            idx += 1
        if status:
            base += f" AND status = ${idx}"
            params.append(status.value)
            idx += 1
        use_cursor = cursor_updated_at is not None and cursor_id is not None
        if (cursor_updated_at is None) != (cursor_id is None):
            raise ValueError("Both cursor_updated_at and cursor_id are required.")
        if use_cursor:
            base += (
                f" AND (updated_at, id) < (${idx}::timestamptz, ${idx + 1}::uuid)"
                f" ORDER BY updated_at DESC, id DESC LIMIT ${idx + 2};"
            )
            params.extend([cursor_updated_at, str(cursor_id), limit])
        else:
            base += (
                f" ORDER BY updated_at DESC, id DESC"
                f" LIMIT ${idx} OFFSET ${idx + 1};"
            )
            params.extend([limit, offset])

        try:
            async with get_async_pg_conn(tenant_id) as conn:
                rows = await conn.fetch(base, *params)
                result = []
                for row in rows:
                    result.append(KnowledgeSource(
                        id=UUID(str(row["id"])),
                        user_id=row["user_id"],
                        tenant_id=row["tenant_id"],
                        source_type=KnowledgeSourceType(row["source_type"]),
                        name=row["name"],
                        code_name=row.get("code_name"),
                        uri=row.get("uri"),
                        status=ProcessingStatus(row["status"]),
                        visibility_scope=row["visibility_scope"],
                        approval_status=row["approval_status"],
                        owner_unit=row.get("owner_unit"),
                        content_version=row["content_version"],
                        chunk_count=row["chunk_count"],
                        logical_source_id=row.get("logical_source_id"),
                        supersedes_source_id=row.get("supersedes_source_id"),
                        is_current=row["is_current"],
                        effective_from=row.get("effective_from"),
                        effective_until=row.get("effective_until"),
                        approved_by=row.get("approved_by"),
                        approved_at=row.get("approved_at"),
                        source_record_id=row.get("source_record_id"),
                        legal_entity_code=row.get("legal_entity_code"),
                        project_id=row.get("project_id"),
                        opportunity_id=row.get("opportunity_id"),
                        checksum_sha256=row.get("checksum_sha256"),
                        metadata=row.get("metadata"),
                        created_at=row["created_at"],
                        updated_at=row["updated_at"],
                    ))
                return result
        except Exception as exc:
            logger.exception("Error listing knowledge sources: %s", exc)
            raise

    async def update_source_status(
        self, source_id: Union[UUID, str], status: ProcessingStatus, *,
        tenant_id: str,
    ) -> bool:
        sql = """
        UPDATE knowledge_sources
        SET status = $1, updated_at = NOW()
        WHERE id = $2 AND tenant_id = $3
        RETURNING id;
        """
        try:
            async with get_async_pg_conn(tenant_id) as conn:
                row = await conn.fetchrow(
                    sql, status.value, str(source_id), tenant_id
                )
                return bool(row)
        except Exception as exc:
            logger.exception(
                "Error updating status for source %s: %s", source_id, exc)
            raise

    async def delete_source(
        self, source_id: Union[UUID, str], *, tenant_id: str
    ) -> bool:
        """
        Delete a source (cascades to chunks via ON DELETE CASCADE).
        """
        sql = """
        DELETE FROM knowledge_sources
        WHERE id = $1 AND tenant_id = $2
        RETURNING id;
        """
        try:
            async with get_async_pg_conn(tenant_id) as conn:
                row = await conn.fetchrow(sql, str(source_id), tenant_id)
                return bool(row)
        except Exception as exc:
            logger.exception("Error deleting source %s: %s", source_id, exc)
            raise

    # ---------------------------
    # Chunks operations
    # ---------------------------
    async def add_chunks(
        self,
        chunks: Iterable[KnowledgeChunk],
        batch_size: Optional[int] = None
    ) -> int:
        """
        Insert chunks in batches. Returns number of chunks inserted.
        Uses pgvector for the embedding column. Assumes `knowledge_chunks.embedding` is of type VECTOR.
        """
        batch_size = batch_size or self.batch_size
        chunks = list(chunks)
        if not chunks:
            return 0
        tenant_id = chunks[0].tenant_id
        if any(chunk.tenant_id != tenant_id for chunk in chunks):
            raise ValueError("All chunks in a batch must belong to the same tenant.")

        # validate embeddings
        for c in chunks:
            _ensure_embedding_shape(c.embedding, self.embedding_dim)

        total_inserted = 0
        insert_sql = """
        INSERT INTO knowledge_chunks
            (id, tenant_id, source_id, content, embedding, chunk_sequence,
             retrievable, metadata, created_at)
        VALUES ($1, $2, $3, $4, $5::vector, $6, $7, $8, NOW())
        ON CONFLICT (tenant_id, id) DO NOTHING;
        """
        try:
            async with get_async_pg_conn(tenant_id) as conn:
                # Use transaction for batch safety
                async with conn.transaction():
                    for i in range(0, len(chunks), batch_size):
                        batch = chunks[i:i + batch_size]
                        rows = [
                            (
                                str(c.id),
                                c.tenant_id,
                                str(c.source_id),
                                c.content,
                                to_pgvector(c.embedding),
                                c.chunk_sequence,
                                c.retrievable,
                                json.dumps(c.metadata) if c.metadata else None,
                            )
                            for c in batch
                        ]
                        await conn.executemany(insert_sql, rows)
                        total_inserted += len(batch)
                    source_ids = list({str(c.source_id) for c in chunks})
                    await conn.execute(
                        """
                        UPDATE knowledge_sources AS source
                        SET chunk_count = counts.chunk_count,
                            updated_at = NOW()
                        FROM (
                            SELECT source_id, count(*)::integer AS chunk_count
                            FROM knowledge_chunks
                            WHERE tenant_id = $1
                              AND source_id = ANY($2::uuid[])
                            GROUP BY source_id
                        ) AS counts
                        WHERE source.tenant_id = $1
                          AND source.id = counts.source_id
                        """,
                        tenant_id,
                        source_ids,
                    )
            logger.info("Inserted %d chunks (batches of %d).",
                        total_inserted, batch_size)
            return total_inserted
        except Exception as exc:
            logger.exception("Error inserting chunks: %s", exc)
            raise

    async def get_chunks_by_source(self,
                                   source_id: Union[UUID, str],
                                   *,
                                   tenant_id: str,
                                   limit: int = 100,
                                   offset: int = 0,
                                   order_by_sequence: bool = True,
                                   cursor_sequence: int | None = None,
                                   cursor_id: Union[UUID, str] | None = None,
                                   ) -> List["KnowledgeChunk"]:
        limit = max(1, min(limit, 1000))
        order = "chunk_sequence ASC" if order_by_sequence else "created_at DESC"
        where = "tenant_id = $1 AND source_id = $2"
        params: list[Any] = [tenant_id, str(source_id)]
        use_cursor = cursor_sequence is not None and cursor_id is not None
        if (cursor_sequence is None) != (cursor_id is None):
            raise ValueError("Both cursor_sequence and cursor_id are required.")
        if use_cursor:
            if not order_by_sequence:
                raise ValueError("Chunk cursors require sequence ordering.")
            where += " AND (chunk_sequence, id) > ($3::integer, $4::uuid)"
            params.extend([cursor_sequence, str(cursor_id)])
            limit_placeholder = 5
        else:
            limit_placeholder = 3
        sql = f"""
        SELECT id, tenant_id, source_id, content, embedding, chunk_sequence,
               retrievable, metadata, created_at
        FROM knowledge_chunks
        WHERE {where}
        ORDER BY {order}, id ASC
        {"LIMIT $" + str(limit_placeholder) if use_cursor else "LIMIT $3 OFFSET $4"};
        """
        params.extend(
            [limit] if use_cursor else [limit, offset]
        )
        try:
            async with get_async_pg_conn(tenant_id) as conn:
                rows = await conn.fetch(sql, *params)
                result = []
                for r in rows:
                    chunk = KnowledgeChunk(
                        id=str(r["id"]),
                        tenant_id=r["tenant_id"],
                        source_id=str(r["source_id"]),
                        content=r["content"],
                        embedding=parse_embedding(
                            r["embedding"], self.embedding_dim),
                        chunk_sequence=r.get("chunk_sequence"),
                        retrievable=r["retrievable"],
                        metadata=parse_metadata(r.get("metadata")),
                        created_at=r["created_at"],
                    )
                    result.append(chunk)
                return result
        except Exception as exc:
            logger.exception(
                "Error fetching chunks for source %s: %s", source_id, exc)
            raise

    async def search_similar_chunks(
        self,
        query_embedding: List[float],
        top_k: int = 10,
        *,
        tenant_id: str,
        user_id: Optional[str] = None,
        min_score: Optional[float] = None
    ) -> List[Tuple[KnowledgeChunk, float]]:
        """
        Perform a vector similarity search using pgvector operator `<=>`.
        Returns list of tuples: (KnowledgeChunk, distance_score). Lower distance = more similar.
        """

        _ensure_embedding_shape(query_embedding, self.embedding_dim)

        # Wrap embedding for pgvector
        query_vec = to_pgvector(query_embedding)

        # Build base query
        base_sql = """
        SELECT kc.id, kc.tenant_id, kc.source_id, kc.content, kc.embedding,
            kc.chunk_sequence, kc.retrievable, kc.metadata, kc.created_at,
            (kc.embedding <=> $1) AS distance
        FROM knowledge_chunks kc
        JOIN knowledge_sources ks
          ON ks.tenant_id = kc.tenant_id AND ks.id = kc.source_id
        """
        params: List[Any] = [query_vec, tenant_id]
        where_clauses: List[str] = [
            f"kc.tenant_id = ${len(params)}",
            f"ks.tenant_id = ${len(params)}",
            "ks.status = 'active'",
            "kc.retrievable = TRUE",
            "ks.is_current = TRUE",
            "ks.approval_status = 'approved'",
            "(ks.effective_from IS NULL OR ks.effective_from <= NOW())",
            "(ks.effective_until IS NULL OR ks.effective_until >= NOW())",
        ]
        if user_id:
            params.append(user_id)
            where_clauses.append(f"ks.user_id = ${len(params)}")

        base_sql += " WHERE " + " AND ".join(where_clauses)

        base_sql += f" ORDER BY distance ASC LIMIT ${len(params) + 1};"
        params.append(top_k)

        try:
            async with get_async_pg_conn(tenant_id) as conn:
                rows = await conn.fetch(base_sql, *params)
                results: List[Tuple[KnowledgeChunk, float]] = []
                for r in rows:
                    dist = float(
                        r["distance"]) if r["distance"] is not None else float("inf")
                    if min_score is not None and dist > min_score:
                        continue
                    chunk = KnowledgeChunk(
                        id=str(r["id"]),
                        tenant_id=r["tenant_id"],
                        source_id=str(r["source_id"]),
                        content=r["content"],
                        embedding=parse_embedding(
                            r["embedding"], self.embedding_dim),
                        chunk_sequence=r.get("chunk_sequence"),
                        retrievable=r["retrievable"],
                        metadata=json.loads(r["metadata"]) if r.get(
                            "metadata") else {},
                        created_at=r["created_at"],
                    )
                    results.append((chunk, dist))
                return results
        except Exception as exc:
            logger.exception("Error in vector search: %s", exc)
            raise

    async def count_chunks_for_source(
        self, source_id: Union[UUID, str], *, tenant_id: str
    ) -> int:
        sql = """
        SELECT COUNT(*) FROM knowledge_chunks
        WHERE tenant_id = $1 AND source_id = $2;
        """
        try:
            async with get_async_pg_conn(tenant_id) as conn:
                row = await conn.fetchval(sql, tenant_id, str(source_id))
                return int(row or 0)
        except Exception as exc:
            logger.exception(
                "Error counting chunks for source %s: %s", source_id, exc)
            raise

    async def remove_chunks_for_source(
        self, source_id: Union[UUID, str], *, tenant_id: str
    ) -> int:
        sql = """
        DELETE FROM knowledge_chunks
        WHERE tenant_id = $1 AND source_id = $2
        RETURNING id;
        """
        try:
            async with get_async_pg_conn(tenant_id) as conn:
                async with conn.transaction():
                    rows = await conn.fetch(sql, tenant_id, str(source_id))
                    await conn.execute(
                        """
                        UPDATE knowledge_sources
                        SET chunk_count = 0, updated_at = NOW()
                        WHERE tenant_id = $1 AND id = $2
                        """,
                        tenant_id,
                        str(source_id),
                    )
                return len(rows)
        except Exception as exc:
            logger.exception(
                "Error removing chunks for source %s: %s", source_id, exc)
            raise

    # ---------------------------
    # Helpers: chunking + embedding pipeline
    # ---------------------------
    async def ingest_text_document(
        self,
        text: str,
        source: KnowledgeSource,
        embedding_provider: EmbeddingProvider,
        max_tokens: int = DEFAULT_MAX_TOKENS,
        overlap_tokens: int = DEFAULT_OVERLAP_TOKENS,
    ) -> Tuple[KnowledgeSource, int]:
        """
        High-level ingestor:
         - create source entry if needed
         - split text into chunks
         - compute embeddings (in batches)
         - store chunks
         - set source status to ACTIVE on success

        Returns (source, inserted_chunks_count).
        """
        if not text:
            raise ValueError("text must be provided")

        # truncate very long docs to protect embedding costs
        if len(text) > MAX_DOC_TEXT_LENGTH:
            logger.warning(
                "Document length %d exceeds MAX_DOC_TEXT_LENGTH; it will be truncated.", len(text))
            text = text[:MAX_DOC_TEXT_LENGTH]

        # create or ensure source exists
        created_source = await self.create_source(source)

        # chunking text using token
        chunks_text = tokenized_chunk_text(
            text, source.source_type, max_tokens, overlap_tokens)
        logger.debug("Document chunked into %d chunks", len(chunks_text))

        # embed in batches (we'll choose a conservative batch size)
        EMB_BATCH = 32
        all_embeddings: List[List[float]] = []
        for i in range(0, len(chunks_text), EMB_BATCH):
            batch_texts = chunks_text[i:i + EMB_BATCH]
            emb_batch = await embedding_provider.embed_texts(batch_texts)
            # validation
            for emb in emb_batch:
                _ensure_embedding_shape(emb, self.embedding_dim)
            all_embeddings.extend(emb_batch)

        # prepare chunk models
        chunk_models: List[KnowledgeChunk] = []
        for idx, (chunk_text, emb) in enumerate(zip(chunks_text, all_embeddings)):
            chunk_models.append(KnowledgeChunk(
                id=uuid7(),
                tenant_id=created_source.tenant_id,
                source_id=created_source.id,
                content=chunk_text,
                embedding=emb,
                chunk_sequence=idx,
                metadata={"source_name": created_source.name}
            ))

        # batch insert
        inserted = await self.add_chunks(chunk_models)

        # mark source active if inserted successfully
        if inserted > 0:
            await self.update_source_status(
                created_source.id, ProcessingStatus.ACTIVE,
                tenant_id=created_source.tenant_id,
            )
        else:
            await self.update_source_status(
                created_source.id, ProcessingStatus.FAILED,
                tenant_id=created_source.tenant_id,
            )

        return created_source, inserted

    # ---------------------------
    # Convenience / Admin
    # ---------------------------
    async def archive_source(
        self, source_id: Union[UUID, str], *, tenant_id: str
    ) -> bool:
        return await self.update_source_status(
            source_id, ProcessingStatus.ARCHIVED, tenant_id=tenant_id
        )

    async def mark_source_failed(
        self, source_id: Union[UUID, str], *, tenant_id: str,
        reason: Optional[str] = None,
    ) -> bool:
        # optionally store reason in metadata
        try:
            src = await self.get_source(source_id, tenant_id=tenant_id)
            if not src:
                return False
            metadata = src.metadata or {}
            if reason:
                metadata["last_error"] = {
                    "message": reason, "at": datetime.now(timezone.utc).isoformat()}
            # Update metadata and status atomically
            sql = """
            UPDATE knowledge_sources
            SET status = $1, metadata = $2, updated_at = NOW()
            WHERE id = $3 AND tenant_id = $4
            RETURNING id;
            """
            async with get_async_pg_conn(tenant_id) as conn:
                row = await conn.fetchrow(
                    sql,
                    ProcessingStatus.FAILED.value,
                    json.dumps(metadata),
                    str(source_id),
                    tenant_id,
                )
                return bool(row)
        except Exception as exc:
            logger.exception(
                "Error marking source failed %s: %s", source_id, exc)
            raise


# -----------------------------------------------
# Embedding provider wrapper for GeminiClient
# -----------------------------------------------
class GeminiEmbeddingProvider:
    def __init__(self):
        self.client = GeminiClient()

    async def embed_texts(self, texts: Iterable[str]) -> List[List[float]]:
        embeddings = []
        for text in texts:
            # If GeminiClient embedding is sync, wrap it in asyncio.to_thread
            emb_vector = await asyncio.to_thread(self.client.get_embedding, text)
            embeddings.append(emb_vector)
        return embeddings
