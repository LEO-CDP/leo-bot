"""Asynchronous Dagster ingestion for approved-source document uploads."""

import hashlib
import logging
import os
from collections import deque
from concurrent.futures import Future, ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Any, Generator, Iterator, Sequence

import psycopg2
from psycopg2.extras import Json, RealDictCursor, execute_values
from dagster import Config, ConfigurableResource, Definitions, EnvVar, OpExecutionContext, job, op
from uuid6 import uuid7

from leoai.ai.client import get_embedding_model
from leoai.knowledge.models import (
    KnowledgeSourceType,
    tokenized_chunk_text,
)
from leoai.infrastructure.database import DEFAULT_EMBED_DIM, validate_embedding
from leoai.knowledge.documents import (
    extract_uploaded_text,
    read_staged_upload,
    remove_staged_upload,
)
from leoai.knowledge.ingestion.events import publish_knowledge_ingestion_event

logger = logging.getLogger(__name__)

EMBEDDING_BATCH_SIZE = 256
EMBEDDING_CONCURRENCY = max(
    1, min(8, int(os.getenv("KNOWLEDGE_EMBEDDING_CONCURRENCY", "4")))
)
CHUNK_INSERT_BATCH_SIZE = 256

SET_TRANSACTION_TENANT_SQL = "SELECT set_config('app.tenant_id', %s, true)"

SELECT_PENDING_KNOWLEDGE_SOURCE_SQL = """
    SELECT name, summary, status, source_type, checksum_sha256, metadata
    FROM knowledge_sources
    WHERE tenant_id = %s AND id = %s
    FOR UPDATE
"""

SELECT_QUEUED_INGESTION_RUN_SQL = """
    SELECT status
    FROM ai_work_runs
    WHERE tenant_id = %s AND id = %s
      AND work_type = 'knowledge_ingestion'
      AND resource_id = %s
    FOR UPDATE
"""

MARK_INGESTION_RUN_STARTED_SQL = """
    UPDATE ai_work_runs
    SET status = 'running', progress = 10, external_run_id = %s,
        started_at = COALESCE(started_at, now()), updated_at = now()
    WHERE tenant_id = %s AND id = %s
"""

MARK_KNOWLEDGE_SOURCE_PROCESSING_SQL = """
    UPDATE knowledge_sources
    SET status = 'processing', updated_at = now()
    WHERE tenant_id = %s AND id = %s
"""

MARK_KNOWLEDGE_SOURCE_FAILED_SQL = """
    UPDATE knowledge_sources
    SET status = 'failed',
        chunk_count = (
            SELECT count(*)::integer
            FROM knowledge_chunks
            WHERE knowledge_chunks.tenant_id = knowledge_sources.tenant_id
              AND knowledge_chunks.source_id = knowledge_sources.id
        ),
        updated_at = now()
    WHERE tenant_id = %s AND id = %s
      AND status IN ('pending', 'processing')
"""

MARK_INGESTION_RUN_FAILED_SQL = """
    UPDATE ai_work_runs
    SET status = 'failed', progress = 100,
        error_code = 'knowledge_ingestion_failed',
        error_detail = %s, completed_at = now(), updated_at = now()
    WHERE tenant_id = %s AND id = %s
      AND status IN ('queued', 'running')
"""

SELECT_PROCESSING_KNOWLEDGE_SOURCE_SQL = """
    SELECT status FROM knowledge_sources
    WHERE tenant_id = %s AND id = %s
    FOR UPDATE
"""

DELETE_EXISTING_KNOWLEDGE_CHUNKS_SQL = """
    DELETE FROM knowledge_chunks
    WHERE tenant_id = %s AND source_id = %s
"""

INSERT_KNOWLEDGE_CHUNKS_SQL = """
    INSERT INTO knowledge_chunks (
        id, tenant_id, source_id, content, embedding,
        chunk_sequence, metadata
    ) VALUES %s
"""

KNOWLEDGE_CHUNK_VALUES_TEMPLATE = (
    "(%s, %s, %s, %s, CAST(%s AS vector), %s, %s)"
)

ACTIVATE_KNOWLEDGE_SOURCE_SQL = """
    UPDATE knowledge_sources
    SET status = 'active', is_current = TRUE, summary = %s,
        chunk_count = %s, metadata = %s, updated_at = now()
    WHERE tenant_id = %s AND id = %s
"""

COMPLETE_INGESTION_RUN_SQL = """
    UPDATE ai_work_runs
    SET status = 'completed', progress = 100, external_run_id = %s,
        model_provider = %s, model_name = %s,
        error_code = NULL, error_detail = NULL,
        completed_at = now(), updated_at = now()
    WHERE tenant_id = %s AND id = %s
"""


class KnowledgeIngestionConfig(Config):
    tenant_id: str
    source_id: str
    work_run_id: str
    staged_path: str


class KnowledgePostgresResource(ConfigurableResource):
    dsn: str

    @contextmanager
    def connect(self) -> Generator[Any, None, None]:
        connection = psycopg2.connect(self.dsn)
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()


@dataclass
class PreparedKnowledgeDocument:
    chunks: list[str]
    summary: str
    metadata: dict[str, Any]
    model: Any
    model_metadata: dict[str, Any]
    source_name: str


def _publish(
    config: KnowledgeIngestionConfig,
    status: str,
    *,
    dagster_run_id: str | None = None,
    chunk_count: int | None = None,
    progress: int | None = None,
    phase: str | None = None,
    error: str | None = None,
) -> None:
    try:
        publish_knowledge_ingestion_event(
            tenant_id=config.tenant_id,
            source_id=config.source_id,
            work_run_id=config.work_run_id,
            status=status,
            dagster_run_id=dagster_run_id,
            chunk_count=chunk_count,
            progress=progress,
            phase=phase,
            error=error,
        )
    except Exception:
        logger.exception(
            "Failed to publish ingestion event for source %s", config.source_id
        )


def _mark_started(
    pg: KnowledgePostgresResource,
    config: KnowledgeIngestionConfig,
    dagster_run_id: str,
) -> dict[str, Any]:
    with pg.connect() as connection, connection.cursor(
        cursor_factory=RealDictCursor
    ) as cursor:
        cursor.execute(SET_TRANSACTION_TENANT_SQL, (config.tenant_id,))
        cursor.execute(
            SELECT_PENDING_KNOWLEDGE_SOURCE_SQL,
            (config.tenant_id, config.source_id),
        )
        source = cursor.fetchone()
        if source is None:
            raise RuntimeError("Knowledge source not found.")
        if source["status"] not in {"pending"}:
            raise RuntimeError(
                f"Knowledge source cannot be ingested from status {source['status']}."
            )
        cursor.execute(
            SELECT_QUEUED_INGESTION_RUN_SQL,
            (
                config.tenant_id,
                config.work_run_id,
                config.source_id,
            ),
        )
        run = cursor.fetchone()
        if run is None or run["status"] != "queued":
            raise RuntimeError("Queued knowledge ingestion work run not found.")
        cursor.execute(
            MARK_INGESTION_RUN_STARTED_SQL,
            (dagster_run_id, config.tenant_id, config.work_run_id),
        )
        cursor.execute(
            MARK_KNOWLEDGE_SOURCE_PROCESSING_SQL,
            (config.tenant_id, config.source_id),
        )
        return dict(source)


def _mark_failed(
    pg: KnowledgePostgresResource,
    config: KnowledgeIngestionConfig,
    error: str,
) -> None:
    try:
        with pg.connect() as connection, connection.cursor() as cursor:
            cursor.execute(SET_TRANSACTION_TENANT_SQL, (config.tenant_id,))
            cursor.execute(
                MARK_KNOWLEDGE_SOURCE_FAILED_SQL,
                (config.tenant_id, config.source_id),
            )
            cursor.execute(
                MARK_INGESTION_RUN_FAILED_SQL,
                (error[:4000], config.tenant_id, config.work_run_id),
            )
    except Exception:
        logger.exception(
            "Unable to persist ingestion failure for source %s", config.source_id
        )


def _prepare_ingestion(
    config: KnowledgeIngestionConfig, source: dict[str, Any]
) -> PreparedKnowledgeDocument:
    """Read and chunk the staged document without retaining embeddings."""
    content = read_staged_upload(config.staged_path)
    checksum = hashlib.sha256(content).hexdigest()
    if checksum != source.get("checksum_sha256"):
        raise RuntimeError("The staged upload checksum does not match its source.")
    metadata = dict(source.get("metadata") or {})
    document = dict(metadata.get("document") or {})
    file_name = document.get("file_name")
    if not isinstance(file_name, str):
        raise RuntimeError("The source has invalid document metadata.")
    text = extract_uploaded_text(file_name, content)
    source_type = KnowledgeSourceType(source.get("source_type") or "other")
    chunks = tokenized_chunk_text(text, source_type)
    if not chunks:
        raise RuntimeError("The uploaded document produced no readable chunks.")
    model = get_embedding_model()
    if getattr(model, "dimensions", None) != DEFAULT_EMBED_DIM:
        raise RuntimeError(
            f"The configured embedding model does not produce {DEFAULT_EMBED_DIM} dimensions."
        )
    document.update({
        "extracted_characters": len(text),
        "chunk_count": len(chunks),
    })
    metadata["document"] = document
    metadata.update({
        "embedding_provider": getattr(model, "provider", None),
        "embedding_model": getattr(model, "model_name", None),
        "embedding_dimensions": DEFAULT_EMBED_DIM,
    })
    model_metadata = {
        "provider": getattr(model, "provider", None),
        "model": getattr(model, "model_name", None),
    }
    source_name = str(source.get("name") or file_name)
    source_summary = str(source.get("summary") or "").strip()
    extracted_summary = extract_content_summary(text, limit=500)
    if (
        document.get("summary_source") == "user"
        and source_summary
        and len(source_summary) <= 500
    ):
        summary = source_summary
    else:
        summary = extracted_summary or source_name[:500]
    return PreparedKnowledgeDocument(
        chunks=chunks,
        summary=summary,
        metadata=metadata,
        model=model,
        model_metadata=model_metadata,
        source_name=source_name,
    )


def extract_content_summary(text: str, limit: int = 500) -> str:
    normalized = " ".join(text.split())
    if len(normalized) <= limit:
        return normalized
    truncated = normalized[:limit].rstrip()
    sentence_end = max(
        truncated.rfind("."),
        truncated.rfind("!"),
        truncated.rfind("?"),
    )
    if sentence_end >= limit // 2:
        return truncated[: sentence_end + 1]
    return truncated[: max(0, limit - 1)].rstrip() + "…"


def _iter_batches(items: Sequence[str], size: int) -> Iterator[list[str]]:
    for start in range(0, len(items), size):
        yield list(items[start:start + size])


def _embedding_rows(
    model: Any, chunks: Sequence[str]
) -> list[list[float]]:
    raw_embeddings = model.encode(
        list(chunks),
        batch_size=EMBEDDING_BATCH_SIZE,
        normalize_embeddings=True,
    )
    rows = (
        raw_embeddings.tolist()
        if hasattr(raw_embeddings, "tolist")
        else list(raw_embeddings)
    )
    if len(rows) != len(chunks):
        raise RuntimeError("Embedding provider returned an invalid chunk count.")
    return [validate_embedding(row, DEFAULT_EMBED_DIM) for row in rows]


class ConcurrentEmbeddingBatcher:
    """Keep a bounded number of embedding batches in flight."""

    def __init__(
        self,
        model: Any,
        chunks: Sequence[str],
        *,
        batch_size: int = EMBEDDING_BATCH_SIZE,
        max_workers: int = EMBEDDING_CONCURRENCY,
    ) -> None:
        self.model = model
        self.chunks = chunks
        self.batch_size = max(1, batch_size)
        self.max_workers = max(1, max_workers)

    def __iter__(
        self,
    ) -> Iterator[tuple[int, list[str], list[list[float]]]]:
        batches = iter(enumerate(
            _iter_batches(self.chunks, self.batch_size),
            start=1,
        ))
        with ThreadPoolExecutor(
            max_workers=self.max_workers,
            thread_name_prefix="knowledge-embedding",
        ) as executor:
            pending: deque[
                tuple[int, list[str], Future[list[list[float]]]]
            ] = deque()

            def submit_next() -> bool:
                try:
                    batch_number, chunks = next(batches)
                except StopIteration:
                    return False
                pending.append((
                    batch_number,
                    chunks,
                    executor.submit(_embedding_rows, self.model, chunks),
                ))
                return True

            for _ in range(self.max_workers):
                if not submit_next():
                    break

            while pending:
                batch_number, chunks, future = pending.popleft()
                embeddings = future.result()
                submit_next()
                yield batch_number, chunks, embeddings


def _complete_ingestion(
    pg: KnowledgePostgresResource,
    config: KnowledgeIngestionConfig,
    prepared: PreparedKnowledgeDocument,
    dagster_run_id: str,
) -> None:
    source_id = config.source_id
    work_run_id = config.work_run_id
    batch_total = (
        len(prepared.chunks) + EMBEDDING_BATCH_SIZE - 1
    ) // EMBEDDING_BATCH_SIZE
    with pg.connect() as connection, connection.cursor(
        cursor_factory=RealDictCursor
    ) as cursor:
        cursor.execute(SET_TRANSACTION_TENANT_SQL, (config.tenant_id,))
        cursor.execute(
            SELECT_PROCESSING_KNOWLEDGE_SOURCE_SQL,
            (config.tenant_id, source_id),
        )
        source = cursor.fetchone()
        if source is None or source["status"] != "processing":
            raise RuntimeError("Knowledge source processing state changed.")
        cursor.execute(
            DELETE_EXISTING_KNOWLEDGE_CHUNKS_SQL,
            (config.tenant_id, source_id),
        )
        cursor.execute(
            """
            UPDATE knowledge_sources
            SET chunk_count = 0, updated_at = now()
            WHERE tenant_id = %s AND id = %s
            """,
            (config.tenant_id, source_id),
        )
        connection.commit()
        sequence = 0
        for batch_number, chunk_batch, embeddings in (
            ConcurrentEmbeddingBatcher(
                prepared.model,
                prepared.chunks,
                batch_size=EMBEDDING_BATCH_SIZE,
                max_workers=EMBEDDING_CONCURRENCY,
            )
        ):
            cursor.execute(SET_TRANSACTION_TENANT_SQL, (config.tenant_id,))
            rows = [
                (
                    str(uuid7()),
                    config.tenant_id,
                    str(source_id),
                    chunk,
                    f"[{', '.join(map(str, embedding))}]",
                    sequence + offset,
                    Json({"ingestion": "document_upload"}),
                )
                for offset, (chunk, embedding) in enumerate(
                    zip(chunk_batch, embeddings)
                )
            ]
            execute_values(
                cursor,
                INSERT_KNOWLEDGE_CHUNKS_SQL,
                rows,
                template=KNOWLEDGE_CHUNK_VALUES_TEMPLATE,
                page_size=CHUNK_INSERT_BATCH_SIZE,
            )
            connection.commit()
            sequence += len(chunk_batch)
            if batch_number == 1 or batch_number % 10 == 0:
                logger.info(
                    "Indexed knowledge source '%s': batch %d/%d (%d chunks)",
                    prepared.source_name,
                    batch_number,
                    batch_total,
                    sequence,
                )
        cursor.execute(SET_TRANSACTION_TENANT_SQL, (config.tenant_id,))
        cursor.execute(
            SELECT_PROCESSING_KNOWLEDGE_SOURCE_SQL,
            (config.tenant_id, source_id),
        )
        source = cursor.fetchone()
        if source is None or source["status"] != "processing":
            raise RuntimeError("Knowledge source processing state changed.")
        cursor.execute(
            ACTIVATE_KNOWLEDGE_SOURCE_SQL,
            (
                prepared.summary,
                sequence,
                Json(prepared.metadata),
                config.tenant_id,
                source_id,
            ),
        )
        cursor.execute(
            COMPLETE_INGESTION_RUN_SQL,
            (
                dagster_run_id,
                prepared.model_metadata["provider"],
                prepared.model_metadata["model"],
                config.tenant_id,
                work_run_id,
            ),
        )


class KnowledgeIngestionProcessor:
    """Coordinate one tenant-scoped knowledge-source ingestion."""

    def __init__(
        self,
        pg: KnowledgePostgresResource,
        config: KnowledgeIngestionConfig,
        dagster_run_id: str,
    ) -> None:
        self.pg = pg
        self.config = config
        self.dagster_run_id = dagster_run_id

    def run(self) -> dict[str, Any]:
        source_name = self.config.source_id
        try:
            source = _mark_started(self.pg, self.config, self.dagster_run_id)
            source_name = str(source.get("name") or self.config.source_id)
            logger.info(
                "Starting knowledge ingestion for source '%s' "
                "(tenant=%s source_id=%s work_run_id=%s dagster_run_id=%s)",
                source_name,
                self.config.tenant_id,
                self.config.source_id,
                self.config.work_run_id,
                self.dagster_run_id,
            )
            _publish(
                self.config,
                "processing",
                dagster_run_id=self.dagster_run_id,
                chunk_count=0,
                progress=40,
                phase="extract",
            )
            prepared = _prepare_ingestion(self.config, source)
            logger.info(
                "Prepared knowledge source '%s': %d chunks",
                source_name,
                len(prepared.chunks),
            )
            _publish(
                self.config,
                "processing",
                dagster_run_id=self.dagster_run_id,
                chunk_count=len(prepared.chunks),
                progress=70,
                phase="embed",
            )
            _complete_ingestion(
                self.pg,
                self.config,
                prepared,
                self.dagster_run_id,
            )
            _publish(
                self.config,
                "processing",
                dagster_run_id=self.dagster_run_id,
                chunk_count=len(prepared.chunks),
                progress=90,
                phase="index",
            )
            _publish(
                self.config,
                "active",
                dagster_run_id=self.dagster_run_id,
                chunk_count=len(prepared.chunks),
                progress=100,
                phase="index",
            )
            logger.info(
                "Completed knowledge ingestion for source '%s': %d chunks",
                source_name,
                len(prepared.chunks),
            )
            try:
                remove_staged_upload(self.config.staged_path)
            except Exception:
                logger.exception(
                    "Unable to remove staged upload after successful ingestion "
                    "for source %s",
                    self.config.source_id,
                )
            return {
                "source_id": self.config.source_id,
                "work_run_id": self.config.work_run_id,
                "status": "active",
                "chunk_count": len(prepared.chunks),
            }
        except Exception as exc:
            error = f"{type(exc).__name__}: {exc}"
            logger.exception(
                "Knowledge ingestion failed for source '%s' (source_id=%s)",
                source_name,
                self.config.source_id,
            )
            _mark_failed(self.pg, self.config, error)
            _publish(
                self.config,
                "failed",
                dagster_run_id=self.dagster_run_id,
                progress=90,
                phase="index",
                error=error,
            )
            raise


@op(required_resource_keys={"pg"})
def process_knowledge_source(
    context: OpExecutionContext, config: KnowledgeIngestionConfig
) -> dict[str, Any]:
    return KnowledgeIngestionProcessor(
        context.resources.pg,
        config,
        context.run_id,
    ).run()


@job(resource_defs={"pg": KnowledgePostgresResource(dsn=EnvVar("PGSQL_DB_URL"))})
def knowledge_source_ingestion():
    process_knowledge_source()


defs = Definitions(jobs=[knowledge_source_ingestion])
