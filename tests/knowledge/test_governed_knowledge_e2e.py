from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4

import pytest

from leoai.enterprise.errors import (
    TenantKnowledgeConflictError,
    TenantKnowledgePermissionError,
)
from leoai.enterprise.models import GovernanceAction, TenantIdentity
from leoai.enterprise.service import (
    EnterpriseChatService,
    TenantKnowledgeService,
)


class GovernedRepository:
    def __init__(self):
        self.source = None
        self.chunks = []
        self.audit = []

    async def create_pending_knowledge_source(
        self, tenant_id, values, **kwargs
    ):
        self.source = {
            **values,
            "id": kwargs["source_id"],
            "tenant_id": tenant_id,
        }
        return self.source, {
            "id": kwargs["work_run_id"],
            "status": "queued",
        }

    async def set_ingestion_external_run(
        self, _tenant_id, work_run_id, external_run_id
    ):
        return {
            "id": work_run_id,
            "status": "queued",
            "external_run_id": external_run_id,
        }

    async def get_record(self, _tenant_id, resource, record_id):
        if resource == "knowledge-sources" and self.source["id"] == record_id:
            return self.source
        return None

    async def effective_access_grants(
        self, _tenant_id, _subject, _roles=()
    ):
        return []

    async def retrieve_enterprise_chunks(
        self, tenant_id, _embedding, _query, *, source_ids=()
    ):
        if not (
            self.source
            and self.source["status"] == "active"
            and self.source["approval_status"] == "approved"
            and self.source["visibility_scope"] == "internal"
        ):
            return []
        if source_ids and str(self.source["id"]) not in source_ids:
            return []
        return list(self.chunks)

    @asynccontextmanager
    async def transaction(self, _tenant_id):
        yield self

    async def lock_source(self, source_id):
        assert source_id == self.source["id"]
        return dict(self.source)

    async def source_ingestion_ready(self, source_id):
        return (
            source_id == self.source["id"]
            and self.source["status"] == "active"
            and bool(self.chunks)
        )

    async def update_source(self, source_id, **values):
        assert source_id == self.source["id"]
        self.source.update(values)
        return dict(self.source)

    async def append_audit_event(self, **values):
        self.audit.append(values)


class Embedding:
    dimensions = 768

    def encode(self, *_args, **_kwargs):
        return SimpleNamespace(tolist=lambda: [1.0] + [0.0] * 767)


@pytest.mark.asyncio
async def test_governed_upload_activation_approval_retrieval_and_denial(
    monkeypatch,
):
    staged = Path("data/knowledge-uploads/governed-e2e.md").absolute()
    monkeypatch.setattr(
        "leoai.enterprise.service.stage_upload",
        lambda *_args: staged,
    )
    monkeypatch.setattr(
        "leoai.enterprise.service.trigger_knowledge_ingestion",
        Mock(return_value="dagster-governed-1"),
    )
    repository = GovernedRepository()
    management = TenantKnowledgeService(repository=repository)
    uploader = TenantIdentity(
        tenant_id="enterprise",
        subject="director@example.test",
        roles=["Business Director"],
    )
    approver = TenantIdentity(
        tenant_id="enterprise",
        subject="ceo@example.test",
        roles=["CEO / Executive"],
    )

    uploaded = await management.upload_knowledge_source(
        uploader,
        "policy.md",
        "text/markdown",
        b"# Policy\nApproved operating guidance.",
        {"name": "Operating policy"},
    )
    source_id = uploaded["source"]["id"]
    repository.source.update({
        "approval_status": "pending_review",
        "visibility_scope": "internal",
        "approved_by": None,
        "approved_at": None,
        "updated_at": datetime.now(timezone.utc),
    })
    with pytest.raises(
        TenantKnowledgeConflictError, match="successfully ingested"
    ):
        await management.transition_source(
            approver,
            source_id,
            action=GovernanceAction.APPROVE,
            reason="Premature approval",
            visibility_scope=None,
            expected_updated_at=None,
        )

    repository.source.update({
        "status": "active",
        "approval_status": "pending_review",
        "visibility_scope": "internal",
        "approved_by": None,
        "approved_at": None,
        "updated_at": datetime.now(timezone.utc),
    })
    repository.chunks = [{
        "id": uuid4(),
        "content": "Approved operating guidance.",
        "source_name": "Operating policy",
        "uri": "demo://policy",
        "source_id": source_id,
        "content_version": 1,
        "chunk_sequence": 0,
    }]

    with pytest.raises(
        TenantKnowledgeConflictError, match="Only Super Admin or CEO"
    ):
        await management.transition_source(
            uploader,
            source_id,
            action=GovernanceAction.APPROVE,
            reason="Self approval",
            visibility_scope=None,
            expected_updated_at=None,
        )

    approved = await management.transition_source(
        approver,
        source_id,
        action=GovernanceAction.APPROVE,
        reason="Reviewed",
        visibility_scope=None,
        expected_updated_at=None,
    )
    assert approved["approval_status"] == "approved"

    chat = EnterpriseChatService(
        repository=repository,
        embedding_model=Embedding(),
        ai_client=SimpleNamespace(
            generate_content=lambda *_args, **_kwargs:
            "Use the approved operating guidance [E1]."
        ),
    )
    response = await chat.answer(
        approver,
        "Summarize the operating policy.",
        "en",
        source_ids=[source_id],
    )
    assert response.evidence[0].record_id == str(repository.chunks[0]["id"])
    assert "[E1]" in response.answer
    assert repository.audit[-1]["action"] == "knowledge_source.approve"

    repository.source.update({
        "user_id": approver.subject,
        "status": "active",
        "approval_status": "pending_review",
        "visibility_scope": "internal",
        "approved_by": None,
        "approved_at": None,
        "updated_at": datetime.now(timezone.utc),
    })
    self_approved = await management.transition_source(
        approver,
        source_id,
        action=GovernanceAction.APPROVE,
        reason="CEO self approval",
        visibility_scope=None,
        expected_updated_at=None,
    )
    assert self_approved["approval_status"] == "approved"
    assert self_approved["approved_by"] == approver.subject

    sales = TenantIdentity(
        tenant_id="enterprise",
        subject="sales@example.test",
        roles=["Sales"],
    )
    with pytest.raises(TenantKnowledgePermissionError):
        await chat.answer(
            sales,
            "Summarize the operating policy.",
            "en",
            source_ids=[source_id],
        )
