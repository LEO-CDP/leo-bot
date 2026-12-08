"""Dagster submission and status helpers for knowledge ingestion."""

import logging
import os

from dagster_graphql import DagsterGraphQLClient

KNOWLEDGE_INGESTION_JOB = "knowledge_source_ingestion"
logger = logging.getLogger(__name__)


def _client(host: str | None = None, port: int | None = None) -> DagsterGraphQLClient:
    return DagsterGraphQLClient(
        host or os.getenv("DAGSTER_HOST", "localhost"),
        port_number=port if port is not None else int(os.getenv("DAGSTER_WEB_PORT", "3000")),
        timeout=15,
    )


def trigger_knowledge_ingestion(
    *,
    tenant_id: str,
    source_id: str,
    work_run_id: str,
    staged_path: str,
) -> str:
    dagster_run_id = _client().submit_job_execution(
        KNOWLEDGE_INGESTION_JOB,
        repository_location_name=os.getenv(
            "DAGSTER_REPOSITORY_LOCATION", "dags_pipelines"
        ),
        repository_name=os.getenv("DAGSTER_REPOSITORY", "__repository__"),
        run_config={
            "ops": {
                "process_knowledge_source": {
                    "config": {
                        "tenant_id": tenant_id,
                        "source_id": source_id,
                        "work_run_id": work_run_id,
                        "staged_path": staged_path,
                    }
                }
            }
        },
    )
    logger.info(
        "Submitted %s Dagster run %s for source %s",
        KNOWLEDGE_INGESTION_JOB,
        dagster_run_id,
        source_id,
    )
    return dagster_run_id


def get_knowledge_ingestion_dagster_status(dagster_run_id: str) -> str:
    return _client().get_run_status(dagster_run_id).name
