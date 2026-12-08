from types import SimpleNamespace
from unittest.mock import Mock
from uuid import UUID

import pytest

from dags_pipelines import knowledge_ingestion_pipeline as pipeline
from dags_pipelines.knowledge_ingestion_pipeline import KnowledgeIngestionConfig
from leoai import knowledge_ingestion_events as events


def test_processing_op_uses_postgres_as_resource_not_graph_input():
    assert pipeline.process_knowledge_source.input_defs == []
    assert pipeline.process_knowledge_source.required_resource_keys == {"pg"}


def test_prepare_ingestion_extracts_chunks_and_embeds_only_in_worker(monkeypatch):
    extractor = Mock(return_value="Approved document content")
    embed_model = Mock()
    embed_model.dimensions = 768
    embed_model.provider = "test"
    embed_model.model_name = "test-embed"
    embed_model.encode.return_value = [[1.0] + [0.0] * 767]
    monkeypatch.setattr(pipeline, "read_staged_upload", Mock(return_value=b"content"))
    monkeypatch.setattr(pipeline, "extract_uploaded_text", extractor)
    monkeypatch.setattr(
        pipeline, "tokenized_chunk_text", Mock(return_value=["Approved document"])
    )
    monkeypatch.setattr(pipeline, "get_embedding_model", Mock(return_value=embed_model))
    config = KnowledgeIngestionConfig(
        tenant_id="enterprise",
        source_id="00000000-0000-7000-8000-000000000001",
        work_run_id="00000000-0000-7000-8000-000000000002",
        staged_path="ignored.txt",
    )
    source = {
        "checksum_sha256": __import__("hashlib").sha256(b"content").hexdigest(),
        "source_type": "uploaded_document",
        "metadata": {"document": {"file_name": "brief.txt"}},
    }

    chunks, embeddings, metadata, model = pipeline._prepare_ingestion(config, source)

    extractor.assert_called_once_with("brief.txt", b"content")
    embed_model.encode.assert_called_once()
    assert chunks == ["Approved document"]
    assert len(embeddings[0]) == 768
    assert metadata["document"]["chunk_count"] == 1
    assert model == {"provider": "test", "model": "test-embed"}


def test_processing_op_marks_failure_and_publishes_terminal_event(monkeypatch):
    source_id = "00000000-0000-7000-8000-000000000001"
    work_run_id = "00000000-0000-7000-8000-000000000002"
    config = KnowledgeIngestionConfig(
        tenant_id="enterprise",
        source_id=source_id,
        work_run_id=work_run_id,
        staged_path="ignored.txt",
    )
    mark_failed = Mock()
    publish = Mock()
    monkeypatch.setattr(
        pipeline,
        "_mark_started",
        Mock(side_effect=RuntimeError("parse failed")),
    )
    monkeypatch.setattr(pipeline, "_mark_failed", mark_failed)
    monkeypatch.setattr(pipeline, "_publish", publish)
    context = SimpleNamespace(
        run_id="dagster-1",
        resources=SimpleNamespace(pg=Mock()),
    )

    with pytest.raises(RuntimeError, match="parse failed"):
        pipeline.process_knowledge_source.compute_fn.decorated_fn(
            context, config=config
        )

    mark_failed.assert_called_once()
    assert publish.call_args_list[-1].args[1] == "failed"
    assert publish.call_args_list[-1].kwargs["error"].endswith("parse failed")


def test_publish_event_persists_source_and_run_replay_then_publishes(monkeypatch):
    writes = []

    class Pipeline:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            pass

        def incr(self, *args):
            writes.append(("incr", args))
            return self

        def delete(self, *args):
            writes.append(("delete", args))
            return self

        def set(self, *args, **kwargs):
            writes.append(("set", args, kwargs))
            return self

        def publish(self, *args):
            writes.append(("publish", args))
            return self

        def execute(self):
            writes.append(("execute",))

    class RedisClient:
        def __init__(self, **_kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            pass

        def pipeline(self, transaction):
            assert transaction is True
            return Pipeline()

    monkeypatch.setattr(events, "Redis", RedisClient)

    event = events.publish_knowledge_ingestion_event(
        tenant_id="enterprise",
        source_id="source-1",
        work_run_id="run-1",
        dagster_run_id="dagster-1",
        status="failed",
        error="bad file",
    )

    assert event["status"] == "failed"
    set_keys = [item[1][0] for item in writes if item[0] == "set"]
    published_keys = [item[1][0] for item in writes if item[0] == "publish"]
    assert set_keys == [
        events.knowledge_ingestion_source_event_key("source-1"),
        events.knowledge_ingestion_run_event_key("run-1"),
    ]
    assert published_keys == set_keys
    assert ("execute",) in writes
