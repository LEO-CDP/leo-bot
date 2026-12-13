from types import SimpleNamespace
import logging
import threading
from unittest.mock import Mock
from uuid import UUID

import pytest

from dags_pipelines import knowledge_ingestion_pipeline as pipeline
from dags_pipelines.knowledge_ingestion_pipeline import KnowledgeIngestionConfig
from leoai.knowledge.ingestion import events
from leoai.knowledge.documents import (
    MAX_KNOWLEDGE_UPLOAD_BYTES,
    validate_uploaded_document_metadata,
)


def test_processing_op_uses_postgres_as_resource_not_graph_input():
    assert pipeline.process_knowledge_source.input_defs == []
    assert pipeline.process_knowledge_source.required_resource_keys == {"pg"}


def test_prepare_ingestion_extracts_and_chunks_without_retaining_embeddings(
    monkeypatch,
):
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

    prepared = pipeline._prepare_ingestion(config, source)

    extractor.assert_called_once_with("brief.txt", b"content")
    embed_model.encode.assert_not_called()
    assert prepared.chunks == ["Approved document"]
    assert prepared.metadata["document"]["chunk_count"] == 1
    assert prepared.metadata["document"]["extracted_characters"] == len(
        "Approved document content"
    )
    assert prepared.summary == "Approved document content"


def test_prepare_ingestion_preserves_user_provided_summary(monkeypatch):
    embed_model = Mock()
    embed_model.dimensions = 768
    embed_model.provider = "test"
    embed_model.model_name = "test-embed"
    monkeypatch.setattr(pipeline, "read_staged_upload", Mock(return_value=b"content"))
    monkeypatch.setattr(
        pipeline,
        "extract_uploaded_text",
        Mock(return_value="Extracted text that is longer than the curated summary."),
    )
    monkeypatch.setattr(
        pipeline,
        "tokenized_chunk_text",
        Mock(return_value=["Extracted text"]),
    )
    monkeypatch.setattr(pipeline, "get_embedding_model", Mock(return_value=embed_model))

    source = {
        "name": "Curated board brief",
        "summary": "Curated summary supplied by an administrator.",
        "checksum_sha256": __import__("hashlib").sha256(b"content").hexdigest(),
        "source_type": "uploaded_document",
        "metadata": {
            "document": {
                "file_name": "brief.txt",
                "summary_source": "user",
            }
        },
    }
    config = KnowledgeIngestionConfig(
        tenant_id="enterprise",
        source_id="00000000-0000-7000-8000-000000000001",
        work_run_id="00000000-0000-7000-8000-000000000002",
        staged_path="ignored.txt",
    )

    prepared = pipeline._prepare_ingestion(config, source)

    assert prepared.summary == "Curated summary supplied by an administrator."
    assert prepared.metadata["embedding_provider"] == "test"
    assert prepared.metadata["embedding_model"] == "test-embed"
    assert prepared.metadata["embedding_dimensions"] == 768
    assert prepared.model_metadata == {
        "provider": "test",
        "model": "test-embed",
    }


def test_embedding_rows_preserve_batch_boundaries(monkeypatch):
    monkeypatch.setattr(pipeline, "EMBEDDING_BATCH_SIZE", 2)
    model = Mock()
    model.encode.side_effect = lambda chunks, **_kwargs: [
        [1.0] + [0.0] * 767 for _ in chunks
    ]
    chunks = ["one", "two", "three", "four", "five"]

    embeddings = []
    for batch in pipeline._iter_batches(
        chunks, pipeline.EMBEDDING_BATCH_SIZE
    ):
        embeddings.extend(pipeline._embedding_rows(model, batch))

    assert len(embeddings) == 5
    assert [call.args[0] for call in model.encode.call_args_list] == [
        ["one", "two"],
        ["three", "four"],
        ["five"],
    ]


def test_concurrent_embedding_batcher_bounds_and_overlaps_work(monkeypatch):
    monkeypatch.setattr(pipeline, "EMBEDDING_BATCH_SIZE", 2)
    lock = threading.Lock()
    release = threading.Event()
    active = 0
    maximum_active = 0
    started_batches = 0

    model = Mock()

    def encode(chunks, **_kwargs):
        nonlocal active, maximum_active, started_batches
        with lock:
            active += 1
            started_batches += 1
            maximum_active = max(maximum_active, active)
            if started_batches >= 2:
                release.set()
        assert release.wait(timeout=2)
        result = [[1.0] + [0.0] * 767 for _ in chunks]
        with lock:
            active -= 1
        return result

    model.encode.side_effect = encode
    chunks = ["one", "two", "three", "four"]

    batches = list(pipeline.ConcurrentEmbeddingBatcher(
        model,
        chunks,
        batch_size=2,
        max_workers=2,
    ))

    assert [batch[0] for batch in batches] == [1, 2]
    assert maximum_active == 2


def test_complete_ingestion_does_not_accumulate_all_embedding_rows():
    source = __import__("inspect").getsource(pipeline._complete_ingestion)

    assert "persisted_rows" not in source
    assert "connection.commit()" in source


def test_upload_limit_supports_documents_larger_than_twenty_megabytes():
    byte_size = 21 * 1024 * 1024

    assert MAX_KNOWLEDGE_UPLOAD_BYTES >= byte_size
    assert validate_uploaded_document_metadata(
        "large-document.pdf", "application/pdf", byte_size
    ) == ("large-document.pdf", "application/pdf")


def test_processor_logs_knowledge_source_name_before_processing(
    monkeypatch, caplog,
):
    config = KnowledgeIngestionConfig(
        tenant_id="enterprise",
        source_id="00000000-0000-7000-8000-000000000001",
        work_run_id="00000000-0000-7000-8000-000000000002",
        staged_path="ignored.txt",
    )
    prepared = pipeline.PreparedKnowledgeDocument(
        chunks=["chunk"],
        summary="Financial summary.",
        metadata={},
        model=Mock(),
        model_metadata={"provider": "test", "model": "test"},
        source_name="Financial Report.pdf",
    )
    monkeypatch.setattr(
        pipeline,
        "_mark_started",
        Mock(return_value={"name": "Financial Report.pdf"}),
    )
    monkeypatch.setattr(
        pipeline,
        "_prepare_ingestion",
        Mock(return_value=prepared),
    )
    monkeypatch.setattr(pipeline, "_complete_ingestion", Mock())
    remove_staged = Mock()
    monkeypatch.setattr(pipeline, "remove_staged_upload", remove_staged)
    monkeypatch.setattr(pipeline, "_publish", Mock())

    with caplog.at_level(logging.INFO):
        result = pipeline.KnowledgeIngestionProcessor(
            Mock(), config, "dagster-1"
        ).run()

    assert result["chunk_count"] == 1
    remove_staged.assert_called_once_with(config.staged_path)
    assert "Starting knowledge ingestion for source 'Financial Report.pdf'" in (
        caplog.text
    )


def test_content_summary_is_bounded_and_readable():
    text = "First sentence. " + ("Additional useful context " * 30)

    summary = pipeline.extract_content_summary(text)

    assert len(summary) <= 500
    assert summary.startswith("First sentence.")
    assert "\n" not in summary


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
        progress=90,
        phase="index",
        error="bad file",
    )

    assert event["status"] == "failed"
    assert event["progress"] == 90
    assert event["phase"] == "index"
    set_keys = [item[1][0] for item in writes if item[0] == "set"]
    published_keys = [item[1][0] for item in writes if item[0] == "publish"]
    assert set_keys == [
        events.knowledge_ingestion_source_event_key("source-1"),
        events.knowledge_ingestion_run_event_key("run-1"),
    ]
    assert published_keys == set_keys
    assert ("execute",) in writes
