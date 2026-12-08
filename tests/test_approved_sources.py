import json
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from leoai.tenant_knowledge_errors import TenantKnowledgeConflictError
from leoai.tenant_knowledge_models import (
    KnowledgeSourceCreateRequest,
    KnowledgeSourceUpdateRequest,
    TenantIdentity,
)
from leoai.tenant_knowledge_repository import TenantKnowledgeUnitOfWork
from leoai.tenant_knowledge_service import TenantKnowledgeService
from leobot_router.leobot_admin_router import require_authenticated_admin
from leobot_router.leobot_tenant_knowledge_router import router


def identity(role: str = "CEO") -> TenantIdentity:
    return TenantIdentity(
        tenant_id="enterprise",
        subject=f"{role.casefold()}@example.test",
        roles=[role],
    )


def test_knowledge_source_request_models_use_conservative_defaults():
    created = KnowledgeSourceCreateRequest(name="Board policy")

    assert created.source_type == "other"
    assert created.visibility_scope == "internal"

    with pytest.raises(ValueError, match="At least one"):
        KnowledgeSourceUpdateRequest()
    with pytest.raises(ValueError, match="Input should be"):
        KnowledgeSourceCreateRequest(name="Public", visibility_scope="public")


@pytest.mark.asyncio
async def test_upload_extracts_chunks_and_persists_document_metadata():
    captured = {}

    class Repository:
        async def create_knowledge_source_with_chunks(
            self, tenant_id, values, chunks, embeddings, subject
        ):
            captured.update(
                tenant_id=tenant_id,
                values=values,
                chunks=chunks,
                embeddings=embeddings,
                subject=subject,
            )
            return values | {"id": uuid4()}

    class EmbeddingModel:
        dimensions = 768
        provider = "test"
        model_name = "test-embed"

        def encode(self, chunks, **_kwargs):
            return [[1.0] + [0.0] * 767 for _ in chunks]

    service = TenantKnowledgeService(
        repository=Repository(),
        overview_cache=SimpleNamespace(),
        embedding_model=EmbeddingModel(),
    )
    result = await service.upload_knowledge_source(
        identity(),
        "strategy.md",
        "text/markdown",
        b"# Strategy\n\nApproved operating guidance.",
        {"name": "Strategy", "owner_unit": "Executive Office"},
    )

    assert captured["tenant_id"] == "enterprise"
    assert captured["values"]["approval_status"] == "draft"
    assert captured["values"]["status"] == "active"
    assert captured["values"]["visibility_scope"] == "internal"
    assert captured["values"]["source_type"] == "uploaded_document"
    assert captured["values"]["metadata"]["document"]["file_name"] == "strategy.md"
    assert captured["values"]["metadata"]["document"]["chunk_count"] >= 1
    assert len(captured["chunks"]) == len(captured["embeddings"])
    assert len(captured["embeddings"][0]) == 768
    assert result["name"] == "Strategy"


@pytest.mark.asyncio
async def test_approved_source_cannot_be_edited_or_deleted():
    source_id = uuid4()
    unit = TenantKnowledgeUnitOfWork(SimpleNamespace(), "enterprise")
    approved = {
        "id": source_id,
        "approval_status": "approved",
        "status": "active",
        "content_version": 3,
    }

    async def lock_record(_resource, _record_id):
        return approved

    unit.lock_record = lock_record
    with pytest.raises(TenantKnowledgeConflictError, match="immutable"):
        await unit.update_record(
            "knowledge-sources",
            source_id,
            values={"name": "Corrected"},
            subject="ceo@example.test",
        )
    with pytest.raises(TenantKnowledgeConflictError, match="Only draft"):
        await unit.delete_record(
            "knowledge-sources",
            source_id,
            subject="ceo@example.test",
        )


def _app_for(principal):
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[require_authenticated_admin] = lambda: principal
    return app


def test_upload_route_accepts_file_and_single_json_metadata_field(monkeypatch):
    captured = {}

    async def upload(identity_value, filename, content_type, content, metadata):
        captured.update(
            identity=identity_value,
            filename=filename,
            content_type=content_type,
            content=content,
            metadata=metadata,
        )
        return {"id": str(uuid4()), "name": metadata["name"], "status": "pending"}

    async def invalidate(_tenant_id):
        pass

    monkeypatch.setattr(
        "leobot_router.leobot_tenant_knowledge_router.service.upload_knowledge_source",
        upload,
    )
    monkeypatch.setattr(
        "leobot_router.leobot_tenant_knowledge_router._invalidate_mutation_caches",
        invalidate,
    )
    response = TestClient(
        _app_for({
            "tenant_id": "enterprise",
            "subject": "director@example.test",
            "roles": ["leo-admin", "Director"],
        })
    ).post(
        "/api/v1/tenant-knowledge/knowledge-sources/upload",
        files={"file": ("brief.txt", b"content", "text/plain")},
        data={
            "metadata": json.dumps({
                "name": "Board brief",
                "owner_unit": "Board Office",
            })
        },
    )

    assert response.status_code == 201
    assert captured["filename"] == "brief.txt"
    assert captured["content_type"] == "text/plain"
    assert captured["metadata"]["owner_unit"] == "Board Office"


def test_sales_cannot_manage_sources_even_with_custom_manage_grant(monkeypatch):
    principal = {
        "tenant_id": "enterprise",
        "subject": "sales@example.test",
        "roles": ["leo-admin", "Sales"],
        "permissions": {
            "knowledge-sources": {"view": True, "manage": True},
        },
    }
    response = TestClient(_app_for(principal)).post(
        "/api/v1/tenant-knowledge/resources/knowledge-sources",
        json={"name": "Sales source"},
    )

    assert response.status_code == 403
