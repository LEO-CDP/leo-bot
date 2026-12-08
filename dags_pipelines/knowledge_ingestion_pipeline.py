"""Asynchronous Dagster ingestion for approved-source document uploads."""

import hashlib
import logging
from contextlib import contextmanager
from typing import Any, Generator
from uuid import UUID

import psycopg2
from psycopg2.extras import Json, RealDictCursor, execute_values
from dagster import Config, ConfigurableResource, Definitions, EnvVar, OpExecutionContext, job, op
from uuid6 import uuid7

from leoai.ai_core import get_embedding_model
from leoai.ai_knowledge_models import (
    KnowledgeSourceType,
    tokenized_chunk_text,
)
from leoai.db_utils import DEFAULT_EMBED_DIM, validate_embedding
from leoai.knowledge_document_utils import extract_uploaded_text, read_staged_upload
from leoai.knowledge_ingestion_events import publish_knowledge_ingestion_event

logger = logging.getLogger(__name__)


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


def _publish(
    config: KnowledgeIngestionConfig,
    status: str,
    *,
    dagster_run_id: str | None = None,
    chunk_count: int | None = None,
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
        cursor.execute(
            "SELECT set_config('app.tenant_id', %s, true)",
            (config.tenant_id,),
        )
        cursor.execute(
            """
            SELECT status, source_type, checksum_sha256, metadata
            FROM knowledge_sources
            WHERE tenant_id = %s AND id = %s
            FOR UPDATE
            """,
            (config.tenant_id, UUID(config.source_id)),
        )
        source = cursor.fetchone()
        if source is None:
            raise RuntimeError("Knowledge source not found.")
        if source["status"] not in {"pending"}:
            raise RuntimeError(
                f"Knowledge source cannot be ingested from status {source['status']}."
            )
        cursor.execute(
            """
            SELECT status
            FROM ai_work_runs
            WHERE tenant_id = %s AND id = %s
              AND work_type = 'knowledge_ingestion'
              AND resource_id = %s
            FOR UPDATE
            """,
            (
                config.tenant_id,
                UUID(config.work_run_id),
                UUID(config.source_id),
            ),
        )
        run = cursor.fetchone()
        if run is None or run["status"] != "queued":
            raise RuntimeError("Queued knowledge ingestion work run not found.")
        cursor.execute(
            """
            UPDATE ai_work_runs
            SET status = 'running', progress = 10, external_run_id = %s,
                started_at = COALESCE(started_at, now()), updated_at = now()
            WHERE tenant_id = %s AND id = %s
            """,
            (dagster_run_id, config.tenant_id, UUID(config.work_run_id)),
        )
        cursor.execute(
            """
            UPDATE knowledge_sources
            SET status = 'processing', updated_at = now()
            WHERE tenant_id = %s AND id = %s
            """,
            (config.tenant_id, UUID(config.source_id)),
        )
        return dict(source)


def _mark_failed(
    pg: KnowledgePostgresResource,
    config: KnowledgeIngestionConfig,
    error: str,
) -> None:
    try:
        with pg.connect() as connection, connection.cursor() as cursor:
            cursor.execute(
                "SELECT set_config('app.tenant_id', %s, true)",
                (config.tenant_id,),
            )
            cursor.execute(
                """
                UPDATE knowledge_sources
                SET status = 'failed', updated_at = now()
                WHERE tenant_id = %s AND id = %s
                  AND status IN ('pending', 'processing')
                """,
                (config.tenant_id, UUID(config.source_id)),
            )
            cursor.execute(
                """
                UPDATE ai_work_runs
                SET status = 'failed', progress = 100,
                    error_code = 'knowledge_ingestion_failed',
                    error_detail = %s, completed_at = now(), updated_at = now()
                WHERE tenant_id = %s AND id = %s
                  AND status IN ('queued', 'running')
                """,
                (error[:4000], config.tenant_id, UUID(config.work_run_id)),
            )
    except Exception:
        logger.exception(
            "Unable to persist ingestion failure for source %s", config.source_id
        )


def _prepare_ingestion(
    config: KnowledgeIngestionConfig, source: dict[str, Any]
) -> tuple[list[str], list[list[float]], dict[str, Any], dict[str, Any]]:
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
    raw_embeddings = model.encode(
        chunks, batch_size=32, normalize_embeddings=True
    )
    rows = (
        raw_embeddings.tolist()
        if hasattr(raw_embeddings, "tolist")
        else list(raw_embeddings)
    )
    embeddings = [validate_embedding(row, DEFAULT_EMBED_DIM) for row in rows]
    if len(embeddings) != len(chunks):
        raise RuntimeError("Embedding provider returned an invalid chunk count.")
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
    return chunks, embeddings, metadata, model_metadata


def _complete_ingestion(
    pg: KnowledgePostgresResource,
    config: KnowledgeIngestionConfig,
    chunks: list[str],
    embeddings: list[list[float]],
    metadata: dict[str, Any],
    model_metadata: dict[str, Any],
    dagster_run_id: str,
) -> None:
    with pg.connect() as connection, connection.cursor(
        cursor_factory=RealDictCursor
    ) as cursor:
        cursor.execute(
            "SELECT set_config('app.tenant_id', %s, true)",
            (config.tenant_id,),
        )
        source_id = UUID(config.source_id)
        work_run_id = UUID(config.work_run_id)
        cursor.execute(
            """
            SELECT status FROM knowledge_sources
            WHERE tenant_id = %s AND id = %s FOR UPDATE
            """,
            (config.tenant_id, source_id),
        )
        source = cursor.fetchone()
        if source is None or source["status"] != "processing":
            raise RuntimeError("Knowledge source processing state changed.")
        cursor.execute(
            "DELETE FROM knowledge_chunks WHERE tenant_id = %s AND source_id = %s",
            (config.tenant_id, source_id),
        )
        execute_values(
            cursor,
            """
            INSERT INTO knowledge_chunks (
                id, tenant_id, source_id, content, embedding,
                chunk_sequence, metadata
            ) VALUES %s
            """,
            [
                (
                    str(uuid7()),
                    config.tenant_id,
                    str(source_id),
                    chunk,
                    f"[{', '.join(map(str, embedding))}]",
                    sequence,
                    Json({"ingestion": "document_upload"}),
                )
                for sequence, (chunk, embedding) in enumerate(zip(chunks, embeddings))
            ],
            template="(%s, %s, %s, %s, CAST(%s AS vector), %s, %s)",
        )
        cursor.execute(
            """
            UPDATE knowledge_sources
            SET status = 'active', metadata = %s, updated_at = now()
            WHERE tenant_id = %s AND id = %s
            """,
            (Json(metadata), config.tenant_id, source_id),
        )
        cursor.execute(
            """
            UPDATE ai_work_runs
            SET status = 'completed', progress = 100, external_run_id = %s,
                model_provider = %s, model_name = %s,
                error_code = NULL, error_detail = NULL,
                completed_at = now(), updated_at = now()
            WHERE tenant_id = %s AND id = %s
            """,
            (
                dagster_run_id,
                model_metadata["provider"],
                model_metadata["model"],
                config.tenant_id,
                work_run_id,
            ),
        )


@op(required_resource_keys={"pg"})
def process_knowledge_source(
    context: OpExecutionContext, config: KnowledgeIngestionConfig, pg
) -> dict[str, Any]:
    dagster_run_id = context.run_id
    try:
        source = _mark_started(pg, config, dagster_run_id)
        _publish(
            config,
            "processing",
            dagster_run_id=dagster_run_id,
            chunk_count=0,
        )
        chunks, embeddings, metadata, model_metadata = _prepare_ingestion(
            config, source
        )
        _complete_ingestion(
            pg,
            config,
            chunks,
            embeddings,
            metadata,
            model_metadata,
            dagster_run_id,
        )
        _publish(
            config,
            "active",
            dagster_run_id=dagster_run_id,
            chunk_count=len(chunks),
        )
        return {
            "source_id": config.source_id,
            "work_run_id": config.work_run_id,
            "status": "active",
            "chunk_count": len(chunks),
        }
    except Exception as exc:
        error = f"{type(exc).__name__}: {exc}"
        _mark_failed(pg, config, error)
        _publish(
            config,
            "failed",
            dagster_run_id=dagster_run_id,
            error=error,
        )
        raise


@job(resource_defs={"pg": KnowledgePostgresResource(dsn=EnvVar("PGSQL_DB_URL"))})
def knowledge_source_ingestion():
    process_knowledge_source()


defs = Definitions(jobs=[knowledge_source_ingestion])
