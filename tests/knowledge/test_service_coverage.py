from __future__ import annotations

import io
import json
import asyncio
from typing import Any
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest
from openpyxl import Workbook
from pydantic import BaseModel
from sqlalchemy.exc import IntegrityError

from leoai.enterprise import service as service_module
from leoai.enterprise.errors import (
    TenantKnowledgeConflictError,
    TenantKnowledgeNotFoundError,
    TenantKnowledgePermissionError,
    TenantKnowledgeUnavailableError,
    TenantKnowledgeValidationError,
)
from leoai.enterprise.models import (
    EnterpriseChatRequest,
    EnterpriseChatResponse,
    ExecutiveQuestionPreferences,
    TenantIdentity,
    normalize_executive_permissions,
)
from leoai.enterprise.repository import TenantKnowledgeUnitOfWork
from leoai.enterprise.resolver import EntityResolutionResult, ResolvedEntity
from leoai.enterprise.service import (
    EnterpriseChatService,
    TenantKnowledgeService,
    _extract_uploaded_text,
    _hash_record,
    _parse_import_content,
    _tenant,
    _validate_import_rows,
    _validate_model,
)


@pytest.fixture
def identity() -> TenantIdentity:
    return TenantIdentity(
        tenant_id="enterprise",
        subject="user@example.test",
        roles=["CEO / Executive"],
    )


@pytest.fixture
def knowledge_service(monkeypatch):
    repository = SimpleNamespace()
    service = TenantKnowledgeService(repository=repository)
    service.access_policy = SimpleNamespace(
        allows=AsyncMock(return_value=True),
        grants=AsyncMock(return_value=[]),
    )
    monkeypatch.setattr(
        service_module, "_validate_model",
        lambda _model, values: SimpleNamespace(model_dump=lambda **_kwargs: dict(values)),
    )
    return service


def test_tenant_and_upload_helpers(monkeypatch):
    identity = TenantIdentity.model_construct(
        tenant_id=" ", subject="user", roles=["CEO / Executive"]
    )
    with pytest.raises(TenantKnowledgeValidationError):
        _tenant(identity)
    assert _hash_record({"b": 2, "a": 1})

    monkeypatch.setattr(
        service_module, "extract_uploaded_text", lambda filename, content: filename
    )
    assert _extract_uploaded_text("a.txt", b"text") == "a.txt"


def test_enterprise_chat_request_validates_structured_source_scope():
    request = EnterpriseChatRequest(
        question="Show inventory",
        data_source_ids=["projects", "units"],
    )
    assert request.data_source_ids == ["projects", "units"]
    with pytest.raises(ValueError):
        EnterpriseChatRequest(
            question="Show inventory",
            data_source_ids=["unknown"],
        )


@pytest.mark.asyncio
async def test_agent_data_is_limited_to_selected_structured_source(identity):
    searched = []

    class Repository:
        async def overview(self, _tenant_id):
            return SimpleNamespace(counts={
                "projects": 2,
                "units": 10,
                "active_units": 6,
                "knowledge_sources": 4,
            })

        async def search_enterprise_records(
            self, _tenant_id, resource, _terms, *, limit
        ):
            searched.append((resource, limit))
            return [{"id": "unit-1"}]

        async def enterprise_analytics(self, _tenant_id, _query):
            raise AssertionError("unit scope should compile no unsupported query")

        async def project_performance(self, _tenant_id):
            return [{"id": "project-1", "unit_count": 1}]

        async def executive_brief(self, _tenant_id):
            raise AssertionError("cross-domain executive brief must not leak")

    service = EnterpriseChatService(repository=Repository())
    service.data_query = SimpleNamespace(compile=lambda *_args: [])
    data = await service._load_agent_data(
        identity,
        "projects_inventory",
        ["inventory"],
        selected_data_source_ids=["units"],
    )

    assert data["resources"] == ("units",)
    assert searched == [("units", 8)]
    assert data["overview"].counts == {
        "units": 10,
        "active_units": 6,
    }


@pytest.mark.parametrize(
    ("filename", "content", "message"),
    [
        ("profiles.txt", b"ignored", "must be a CSV"),
        ("profiles.csv", b"\xff", "UTF-8"),
        ("profiles.csv", b"", "header row"),
    ],
)
def test_import_parser_rejects_invalid_basic_inputs(filename, content, message):
    with pytest.raises(TenantKnowledgeValidationError, match=message):
        _parse_import_content(filename, content)


def test_import_parser_validates_csv_normalization_and_limits():
    content = (
        b" full-name , metadata ,attributes\r\n"
        b" Alice ,\"{\"\"x\"\":1}\",\"{\"\"y\"\":2}\"\r\n"
        b",,\r\n"
    )
    rows = _parse_import_content("profiles.csv", content)
    assert rows == [{
        "full_name": "Alice",
        "metadata": {"x": 1},
        "attributes": {"y": 2},
    }]

    with pytest.raises(TenantKnowledgeValidationError, match="must be a CSV"):
        _parse_import_content("profiles.json", b"{}")
    with pytest.raises(TenantKnowledgeValidationError, match="valid JSON"):
        _parse_import_content("profiles.csv", b"name,metadata\nAlice,{bad\n")
    with pytest.raises(TenantKnowledgeValidationError, match="larger than 5 MB"):
        _parse_import_content("profiles.csv", b"x" * (5 * 1024 * 1024 + 1))
    with pytest.raises(TenantKnowledgeValidationError, match="1000 rows"):
        _parse_import_content(
            "profiles.csv",
            b"name\n" + b"\n".join(f"user-{i}".encode() for i in range(1001)),
        )


def test_import_parser_handles_xlsx_errors_and_empty_records(monkeypatch):
    workbook = Workbook()
    workbook.active.append(["name", "metadata", "attributes"])
    workbook.active.append(["Alice", "", ""])
    buffer = io.BytesIO()
    workbook.save(buffer)
    rows = _parse_import_content("profiles.xlsx", buffer.getvalue())
    assert rows == [{"name": "Alice", "metadata": None, "attributes": None}]

    monkeypatch.setattr(
        service_module, "load_workbook", MagicMock(side_effect=RuntimeError("bad"))
    )
    with pytest.raises(TenantKnowledgeValidationError, match="invalid or unreadable"):
        _parse_import_content("profiles.xlsx", b"bad")


class NameModel(BaseModel):
    name: str


def test_model_helpers_wrap_validation_errors():
    with pytest.raises(TenantKnowledgeValidationError, match="Row 2"):
        _validate_import_rows(NameModel, [{"name": None}])
    with pytest.raises(TenantKnowledgeValidationError, match="Field required"):
        _validate_model(NameModel, {})
    assert _validate_import_rows(
        NameModel,
        [
            {"name": "Alice", "metadata": None, "attributes": None},
            {"name": "Bob", "metadata": {}, "attributes": []},
        ],
    ) == [{"name": "Alice"}, {"name": "Bob"}]


@pytest.mark.asyncio
async def test_access_grant_service_methods_validate_and_delegate(
    knowledge_service,
):
    repository = knowledge_service.repository
    repository.list_access_grants = AsyncMock(return_value=[{"id": uuid4()}])
    repository.create_access_grant = AsyncMock(return_value={"id": uuid4()})
    repository.revoke_access_grant = AsyncMock(return_value=True)

    assert len(await knowledge_service.list_access_grants("enterprise")) == 1
    assert "id" in await knowledge_service.create_access_grant("enterprise", role="Sales")
    assert await knowledge_service.revoke_access_grant(
        "enterprise", uuid4(), "actor"
    )
    with pytest.raises(TenantKnowledgeValidationError):
        await knowledge_service.list_access_grants("")
    with pytest.raises(TenantKnowledgeValidationError):
        await knowledge_service.create_access_grant("", role="Sales")
    with pytest.raises(TenantKnowledgeValidationError):
        await knowledge_service.revoke_access_grant("", uuid4(), "actor")


@pytest.mark.asyncio
async def test_scoped_list_and_filter_support_pagination(
    knowledge_service, identity
):
    first, second = {"id": 1}, {"id": 2}
    knowledge_service.repository.list_records = AsyncMock(
        side_effect=[
            ([first] * 100, 101, {"status": "active"}),
            ([second], 101, {"status": "active"}),
        ]
    )
    knowledge_service.access_policy.allows.side_effect = _return_first_only
    allowed, total, filters = await knowledge_service._list_scoped_records(
        identity,
        "projects",
        page=2,
        page_size=50,
        search=None,
        filters=None,
    )
    assert total == 100
    assert filters == {"status": "active"}
    assert allowed == [first] * 50

    allowed = await knowledge_service._filter_scoped_records(
        identity, "projects", [first, second], "view"
    )
    assert allowed == [first]


async def _return_first_only(_identity, _resource, _action, record):
    return record["id"] == 1


@pytest.mark.asyncio
async def test_overview_cache_and_scope_paths(knowledge_service, identity, monkeypatch):
    cached = SimpleNamespace()
    cached.model_validate = MagicMock(return_value=SimpleNamespace())
    knowledge_service.overview_cache = SimpleNamespace(
        get=AsyncMock(return_value=None),
        set=AsyncMock(),
        invalidate_tenant=AsyncMock(),
    )
    knowledge_service.repository.overview = AsyncMock(return_value=SimpleNamespace(
        counts={"projects": 2},
        governance=[],
        quality={
            "versioned": 1,
            "effective_dated": 2,
            "with_citations": 3,
            "with_audit": 4,
        },
        activity=[],
    ))
    overview = await knowledge_service.overview(identity)
    assert overview.counts.projects == 2
    knowledge_service._scope_overview(
        identity.model_copy(update={"roles": ["Sales"]}), overview
    )
    assert overview.counts.projects == 0
    await knowledge_service.invalidate_overview_cache("enterprise")
    with pytest.raises(TenantKnowledgeValidationError):
        await knowledge_service.invalidate_overview_cache("")


@pytest.mark.asyncio
async def test_overview_coalesces_concurrent_cache_misses(
    knowledge_service, identity
):
    cache_values: dict[str, dict[str, Any]] = {}
    cache = SimpleNamespace(
        get=AsyncMock(side_effect=lambda tenant: cache_values.get(tenant)),
        set=AsyncMock(
            side_effect=lambda tenant, value: cache_values.__setitem__(
                tenant, value
            )
        ),
    )
    knowledge_service.overview_cache = cache
    load_started = asyncio.Event()
    release_load = asyncio.Event()

    async def delayed_overview(_tenant_id):
        load_started.set()
        await release_load.wait()
        return SimpleNamespace(
            counts={},
            governance=[],
            quality={
                "versioned": 0,
                "effective_dated": 0,
                "with_citations": 0,
                "with_audit": 0,
            },
            activity=[],
        )

    knowledge_service.repository.overview = AsyncMock(
        side_effect=delayed_overview
    )
    first = asyncio.create_task(knowledge_service.overview(identity))
    await load_started.wait()
    second = asyncio.create_task(knowledge_service.overview(identity))
    release_load.set()
    await asyncio.gather(first, second)

    assert knowledge_service.repository.overview.await_count == 1


@pytest.mark.asyncio
async def test_knowledge_source_duplicate_checksum_is_rejected():
    duplicate_result = SimpleNamespace(
        scalar_one_or_none=MagicMock(return_value=uuid4())
    )
    session = SimpleNamespace(
        execute=AsyncMock(return_value=duplicate_result)
    )
    unit = TenantKnowledgeUnitOfWork(session, "enterprise")

    with pytest.raises(TenantKnowledgeConflictError, match="checksum"):
        await unit.validate_record(
            "knowledge-sources",
            {
                "name": "Duplicate",
                "checksum_sha256": "0" * 64,
            },
        )


@pytest.mark.asyncio
async def test_ingestion_work_run_must_belong_to_source():
    result = SimpleNamespace(
        scalar_one_or_none=MagicMock(return_value=None)
    )
    unit = TenantKnowledgeUnitOfWork(
        SimpleNamespace(execute=AsyncMock(return_value=result)),
        "enterprise",
    )

    with pytest.raises(TenantKnowledgeConflictError, match="does not belong"):
        await unit.assert_ingestion_work_run(uuid4(), uuid4())


@pytest.mark.asyncio
async def test_record_crud_and_related_data_paths(knowledge_service, identity):
    repository = knowledge_service.repository
    record_id = uuid4()
    record = {"id": record_id, "name": "River Park"}
    repository.list_records = AsyncMock(
        return_value=([record], 1, {"status": "active"})
    )
    repository.get_record = AsyncMock(return_value=record)
    repository.metric_related_reports = AsyncMock(return_value=[{"value": 1}])
    repository.create_record = AsyncMock(return_value=record)
    repository.update_record = AsyncMock(return_value={**record, "name": "Updated"})
    repository.delete_record = AsyncMock()

    listed = await knowledge_service.list_records(
        identity, "projects", page=2, page_size=50
    )
    assert listed.total == 1 and listed.items[0]["id"] == record_id
    assert await knowledge_service.get_record(
        identity, "projects", record_id
    ) == record
    assert await knowledge_service.metric_related_reports(
        identity, record_id
    ) == [{"value": 1}]
    assert await knowledge_service.create_record(
        identity, "projects", {"name": "River Park"}
    ) == record
    assert (await knowledge_service.update_record(
        identity, "projects", record_id, {"name": "Updated"}
    ))["name"] == "Updated"
    await knowledge_service.delete_record(identity, "projects", record_id)

    repository.get_record.return_value = None
    with pytest.raises(TenantKnowledgeNotFoundError):
        await knowledge_service.get_record(identity, "projects", record_id)
    with pytest.raises(TenantKnowledgeNotFoundError):
        await knowledge_service.metric_related_reports(identity, record_id)
    with pytest.raises(TenantKnowledgeValidationError):
        await knowledge_service.create_record(identity, "unknown", {})
    with pytest.raises(TenantKnowledgeValidationError):
        await knowledge_service.update_record(identity, "unknown", record_id, {})
    with pytest.raises(TenantKnowledgeValidationError):
        await knowledge_service.delete_record(identity, "unknown", record_id)

    repository.get_record.return_value = record
    knowledge_service.access_policy.allows.return_value = False
    with pytest.raises(TenantKnowledgePermissionError):
        await knowledge_service.get_record(identity, "projects", record_id)


@pytest.mark.asyncio
async def test_record_crud_conflict_paths(knowledge_service, identity):
    repository = knowledge_service.repository
    record_id = uuid4()
    repository.create_record = AsyncMock(
        side_effect=IntegrityError("insert", {}, RuntimeError("duplicate"))
    )
    repository.update_record = AsyncMock(
        side_effect=IntegrityError("update", {}, RuntimeError("duplicate"))
    )
    repository.delete_record = AsyncMock(
        side_effect=IntegrityError("delete", {}, RuntimeError("referenced"))
    )
    repository.get_record = AsyncMock(return_value={"id": record_id})

    with pytest.raises(TenantKnowledgeConflictError):
        await knowledge_service.create_record(
            identity, "projects", {"name": "River Park"}
        )
    with pytest.raises(TenantKnowledgeConflictError):
        await knowledge_service.update_record(
            identity, "projects", record_id, {"name": "Updated"}
        )
    with pytest.raises(TenantKnowledgeConflictError):
        await knowledge_service.delete_record(identity, "projects", record_id)


@pytest.mark.asyncio
async def test_workspace_queries_filter_scoped_results(knowledge_service, identity):
    repository = knowledge_service.repository
    scoped_identity = identity.model_copy(update={"roles": ["Sales"]})
    repository.executive_brief = AsyncMock(
        return_value=({"id": uuid4()}, [{"id": uuid4(), "project_id": uuid4()}])
    )
    repository.investment_pipeline = AsyncMock(return_value=[{"id": uuid4()}])
    repository.investment_opportunity_detail = AsyncMock(
        return_value=({"id": uuid4()}, [{"id": "scenario"}], [{"id": "report"}])
    )
    repository.project_performance = AsyncMock(return_value=[{"id": uuid4()}])
    repository.project_customer_profiles = AsyncMock(return_value={
        "project_id": uuid4(),
        "project_name": "River",
        "items": [],
        "total": 0,
        "page": 1,
        "page_size": 20,
        "has_next": False,
        "lead_count": 0,
        "customer_count": 0,
    })
    repository.get_record = AsyncMock(return_value={"id": uuid4()})
    repository.list_records = AsyncMock(return_value=([], 0, {}))
    repository.customer_profiles = AsyncMock(return_value={
        "items": [],
        "total": 0,
        "page": 1,
        "page_size": 20,
        "has_next": False,
        "kind_counts": {},
        "status_counts": {},
    })

    await knowledge_service.executive_brief(scoped_identity)
    await knowledge_service.investment_pipeline(scoped_identity)
    await knowledge_service.investment_opportunity_detail(
        scoped_identity, uuid4()
    )
    await knowledge_service.project_performance(scoped_identity)
    await knowledge_service.project_customer_profiles(
        scoped_identity, uuid4()
    )
    await knowledge_service.list_records(identity, "projects")
    await knowledge_service.list_records(scoped_identity, "projects")
    await knowledge_service.executive_brief(identity)
    await knowledge_service.investment_pipeline(identity)
    await knowledge_service.project_performance(identity)
    await knowledge_service.customer_profiles(identity)


@pytest.mark.asyncio
async def test_customer_profile_service_crud_and_conflicts(
    knowledge_service, identity, monkeypatch
):
    repository = knowledge_service.repository
    profile_id = "customer-1"
    profile = {"cdp_profile_id": profile_id, "full_name": "Demo"}
    page = {
        "items": [profile],
        "total": 1,
        "page": 1,
        "page_size": 20,
        "has_next": False,
        "kind_counts": {"lead": 1},
        "status_counts": {"active": 1},
    }
    repository.customer_profiles = AsyncMock(return_value=page)
    repository.customer_profile_detail = AsyncMock(
        return_value={"profile": profile, "recent_activity": []}
    )
    repository.update_customer_profile = AsyncMock(return_value=profile)
    repository.delete_customer_profile = AsyncMock(return_value=True)
    repository.create_customer_profile = AsyncMock(return_value=profile)

    scoped = identity.model_copy(update={"roles": ["Sales"]})
    result = await knowledge_service.customer_profiles(scoped)
    assert result.total == 1
    detail = await knowledge_service.customer_profile_detail(
        identity, profile_id
    )
    assert detail.profile["cdp_profile_id"] == profile_id
    assert await knowledge_service.update_customer_profile(
        identity, profile_id, {"full_name": "Updated"}
    ) == profile
    await knowledge_service.delete_customer_profile(identity, profile_id)
    assert await knowledge_service.create_customer_profile(
        identity, {"cdp_profile_id": profile_id}
    ) == profile

    repository.customer_profile_detail.return_value = None
    with pytest.raises(TenantKnowledgeNotFoundError):
        await knowledge_service.customer_profile_detail(identity, profile_id)
    with pytest.raises(TenantKnowledgeNotFoundError):
        await knowledge_service.update_customer_profile(
            identity, profile_id, {"full_name": "Updated"}
        )
    with pytest.raises(TenantKnowledgeNotFoundError):
        await knowledge_service.delete_customer_profile(identity, profile_id)

    repository.customer_profile_detail.return_value = {"profile": profile}
    repository.update_customer_profile.side_effect = IntegrityError(
        "update", {}, RuntimeError("conflict")
    )
    with pytest.raises(TenantKnowledgeConflictError):
        await knowledge_service.update_customer_profile(
            identity, profile_id, {"full_name": "Updated"}
        )
    repository.update_customer_profile.side_effect = None
    repository.update_customer_profile.return_value = None
    with pytest.raises(TenantKnowledgeNotFoundError):
        await knowledge_service.update_customer_profile(
            identity, profile_id, {"full_name": "Updated"}
        )
    repository.delete_customer_profile.return_value = False
    with pytest.raises(TenantKnowledgeNotFoundError):
        await knowledge_service.delete_customer_profile(identity, profile_id)
    repository.create_customer_profile.side_effect = IntegrityError(
        "insert", {}, RuntimeError("duplicate")
    )
    with pytest.raises(TenantKnowledgeConflictError):
        await knowledge_service.create_customer_profile(
            identity, {"cdp_profile_id": profile_id}
        )


@pytest.mark.asyncio
async def test_profile_import_and_relationship_scope(
    knowledge_service, identity, monkeypatch
):
    repository = knowledge_service.repository
    monkeypatch.setattr(
        service_module, "_validate_import_rows", lambda _model, rows: rows
    )
    repository.import_customer_profiles = AsyncMock(
        return_value=[{"cdp_profile_id": "customer-1"}]
    )
    imported = await knowledge_service.import_customer_profiles(
        identity, "profiles.csv", b"cdp_profile_id\ncustomer-1\n"
    )
    assert imported.imported == 1
    repository.import_customer_profiles.side_effect = IntegrityError(
        "insert", {}, RuntimeError("duplicate")
    )
    with pytest.raises(TenantKnowledgeConflictError):
        await knowledge_service.import_customer_profiles(
            identity, "profiles.csv", b"cdp_profile_id\ncustomer-1\n"
        )

    entity_id = uuid4()
    repository.get_record = AsyncMock(
        return_value={"id": entity_id, "legal_entity_code": "ENT"}
    )
    repository.legal_entity_relationships = AsyncMock(
        return_value={
            "entity": {"id": entity_id},
            "parent": {"id": uuid4()},
            "subsidiaries": [{"id": uuid4()}],
            "projects": [{
                "id": uuid4(),
                "unit_count": 5,
                "available_units": 3,
                "sold_units": 1,
            }],
            "opportunities": [{"id": uuid4(), "asking_price": 1000}],
            "metrics": {},
        }
    )
    scoped = identity.model_copy(update={"roles": ["Sales"]})
    result = await knowledge_service.legal_entity_relationships(scoped, entity_id)
    assert result.metrics["project_count"] == 1
    assert result.metrics["opportunity_value"] == 1000
    await knowledge_service.legal_entity_relationships(identity, entity_id)

    repository.get_record.return_value = None
    with pytest.raises(TenantKnowledgeNotFoundError):
        await knowledge_service.legal_entity_relationships(identity, entity_id)
    repository.get_record.return_value = {"id": entity_id}
    repository.legal_entity_relationships.return_value = None
    with pytest.raises(TenantKnowledgeNotFoundError):
        await knowledge_service.legal_entity_relationships(identity, entity_id)


class Transaction:
    def __init__(self, source):
        self.source = source

    async def lock_source(self, source_id):
        return self.source

    async def update_source(self, source_id, **values):
        return {"id": source_id, **values}

    async def append_audit_event(self, **_values):
        return None

    async def mark_source_pending(self, source_id, **_values):
        return None

    async def create_work_run(self, **values):
        return values


def transaction_factory(source):
    @asynccontextmanager
    async def transaction(_tenant_id):
        yield Transaction(source)

    return transaction


@pytest.mark.asyncio
async def test_governance_and_ingestion_error_paths(
    knowledge_service, identity, monkeypatch
):
    from leoai.enterprise.models import GovernanceAction

    source_id = uuid4()
    source = {
        "id": source_id,
        "status": "failed",
        "approval_status": "draft",
        "visibility_scope": "internal",
        "approved_by": None,
        "approved_at": None,
        "updated_at": datetime.now(timezone.utc),
        "name": "Doc",
        "metadata": {"document": {"staged_path": "/tmp/document.pdf"}},
        "checksum_sha256": "checksum",
    }
    knowledge_service.repository.transaction = transaction_factory(source)
    updated = await knowledge_service.transition_source(
        identity,
        source_id,
        action=GovernanceAction.SUBMIT_REVIEW,
        reason="Review",
        visibility_scope=None,
        expected_updated_at=source["updated_at"],
    )
    assert updated["approval_status"] == "pending_review"

    knowledge_service.repository.transaction = transaction_factory(None)
    with pytest.raises(TenantKnowledgeNotFoundError):
        await knowledge_service.transition_source(
            identity,
            source_id,
            action=GovernanceAction.SUBMIT_REVIEW,
            reason=None,
            visibility_scope=None,
            expected_updated_at=None,
        )

    knowledge_service.repository.transaction = transaction_factory(source)
    with pytest.raises(TenantKnowledgeConflictError):
        await knowledge_service.transition_source(
            identity,
            source_id,
            action=GovernanceAction.SUBMIT_REVIEW,
            reason=None,
            visibility_scope=None,
            expected_updated_at=datetime(
                2000, 1, 1, tzinfo=timezone.utc
            ),
        )

    monkeypatch.setattr(
        service_module, "staged_upload_path", lambda path: path
    )
    monkeypatch.setattr(
        service_module,
        "trigger_knowledge_ingestion",
        lambda **_kwargs: "dagster-1",
    )
    knowledge_service.repository.set_ingestion_external_run = AsyncMock(
        return_value={"id": uuid4(), "external_run_id": "dagster-1"}
    )
    retry = await knowledge_service.retry_ingestion(identity, source_id)
    assert retry["dagster_run_id"] == "dagster-1"

    knowledge_service.repository.fail_ingestion_submission = AsyncMock()
    monkeypatch.setattr(
        service_module,
        "trigger_knowledge_ingestion",
        MagicMock(side_effect=RuntimeError("queue failed")),
    )
    with pytest.raises(TenantKnowledgeUnavailableError):
        await knowledge_service.retry_ingestion(identity, source_id)


@pytest.mark.asyncio
async def test_upload_knowledge_source_success_reuse_and_failures(
    knowledge_service, identity, monkeypatch, tmp_path
):
    repository = knowledge_service.repository
    staged = tmp_path / "document.pdf"
    staged.write_bytes(b"pdf")
    monkeypatch.setattr(
        service_module,
        "validate_uploaded_document_metadata",
        lambda filename, content_type, size: (filename, "application/pdf"),
    )
    monkeypatch.setattr(
        service_module, "stage_upload", lambda *_args: staged
    )
    monkeypatch.setattr(
        service_module,
        "_validate_model",
        lambda _model, values: SimpleNamespace(
            model_dump=lambda **_kwargs: {
                **values,
                "metadata": {},
            }
        ),
    )
    source_id = uuid4()
    source = {"id": source_id, "name": "Doc", "status": "active"}
    work_run = {"id": uuid4()}
    repository.create_pending_knowledge_source = AsyncMock(
        return_value=(source, work_run)
    )
    repository.set_ingestion_external_run = AsyncMock(
        return_value={"id": work_run["id"], "external_run_id": "dagster-1"}
    )
    monkeypatch.setattr(
        service_module,
        "trigger_knowledge_ingestion",
        lambda **_kwargs: "dagster-1",
    )
    result = await knowledge_service.upload_knowledge_source(
        identity, "document.pdf", "application/pdf", b"pdf"
    )
    assert result["dagster_run_id"] == "dagster-1"

    repository.set_ingestion_external_run.side_effect = RuntimeError("db")
    result = await knowledge_service.upload_knowledge_source(
        identity, "document.pdf", "application/pdf", b"pdf"
    )
    assert result["work_run"]["external_run_id"] == "dagster-1"

    duplicate = IntegrityError("insert", {}, RuntimeError("duplicate"))
    repository.create_pending_knowledge_source.side_effect = duplicate
    repository.get_knowledge_source_by_checksum = AsyncMock(
        return_value={
            **source,
            "status": "failed",
        }
    )
    knowledge_service.retry_ingestion = AsyncMock(
        return_value={"source": source, "work_run": work_run}
    )
    result = await knowledge_service.upload_knowledge_source(
        identity, "document.pdf", "application/pdf", b"pdf"
    )
    assert result["reused"] is True

    repository.get_knowledge_source_by_checksum.return_value = {
        **source,
        "status": "active",
    }
    repository.ingestion_status = AsyncMock(
        return_value={"chunk_count": 3, "work_run": {"external_run_id": "run"}}
    )
    result = await knowledge_service.upload_knowledge_source(
        identity, "document.pdf", "application/pdf", b"pdf"
    )
    assert result["source"]["chunk_count"] == 3

    repository.get_knowledge_source_by_checksum.return_value = None
    with pytest.raises(TenantKnowledgeConflictError):
        await knowledge_service.upload_knowledge_source(
            identity, "document.pdf", "application/pdf", b"pdf"
        )

    repository.create_pending_knowledge_source.side_effect = RuntimeError("db")
    with pytest.raises(RuntimeError, match="db"):
        await knowledge_service.upload_knowledge_source(
            identity, "document.pdf", "application/pdf", b"pdf"
        )

    repository.create_pending_knowledge_source.side_effect = None
    repository.create_pending_knowledge_source.return_value = (source, work_run)
    repository.fail_ingestion_submission = AsyncMock()
    monkeypatch.setattr(
        service_module,
        "trigger_knowledge_ingestion",
        MagicMock(side_effect=RuntimeError("queue")),
    )
    with pytest.raises(TenantKnowledgeUnavailableError):
        await knowledge_service.upload_knowledge_source(
            identity, "document.pdf", "application/pdf", b"pdf"
        )


@pytest.mark.asyncio
async def test_import_records_forbidden_and_conflict(
    knowledge_service, identity, monkeypatch
):
    with pytest.raises(TenantKnowledgeValidationError):
        await knowledge_service.import_records(
            identity, "knowledge-sources", "source.csv", b"x\n1\n"
        )
    monkeypatch.setattr(
        service_module,
        "_validate_import_rows",
        lambda _model, rows: [{"name": "River"}],
    )
    knowledge_service.repository.import_records = AsyncMock(
        side_effect=IntegrityError("insert", {}, RuntimeError("duplicate"))
    )
    with pytest.raises(TenantKnowledgeConflictError):
        await knowledge_service.import_records(
            identity, "projects", "projects.csv", b"name\nRiver\n"
        )


def test_import_parser_excel_empty_and_recordless_paths():
    workbook = Workbook()
    buffer = io.BytesIO()
    workbook.save(buffer)
    with pytest.raises(TenantKnowledgeValidationError, match="header row"):
        _parse_import_content("profiles.xlsx", buffer.getvalue())
    with pytest.raises(TenantKnowledgeValidationError, match="any records"):
        _parse_import_content("profiles.csv", b"name\n,\n")
    assert _parse_import_content(
        "profiles.csv", b"name,metadata\nAlice,\n"
    ) == [{"name": "Alice", "metadata": None}]


@pytest.mark.asyncio
async def test_ingestion_status_reconciliation_and_error_paths(
    knowledge_service, identity, monkeypatch
):
    repository = knowledge_service.repository
    source_id = uuid4()
    work_run_id = uuid4()
    repository.ingestion_status = AsyncMock(
        side_effect=[
            {
                "status": "processing",
                "work_run": {
                    "id": work_run_id,
                    "external_run_id": "dagster-1",
                },
            },
            {"status": "active", "work_run": {}},
        ]
    )
    repository.reconcile_ingestion_terminal_status = AsyncMock()
    monkeypatch.setattr(
        service_module,
        "get_knowledge_ingestion_dagster_status",
        lambda _run_id: "SUCCESS",
    )
    assert (await knowledge_service.ingestion_status(identity, source_id))[
        "status"
    ] == "active"

    repository.ingestion_status.side_effect = None
    repository.ingestion_status.return_value = {
        "status": "processing",
        "work_run": {"id": work_run_id, "external_run_id": "dagster-2"},
    }
    monkeypatch.setattr(
        service_module,
        "get_knowledge_ingestion_dagster_status",
        lambda _run_id: "RUNNING",
    )
    assert (await knowledge_service.ingestion_status(identity, source_id))[
        "status"
    ] == "processing"

    monkeypatch.setattr(
        service_module,
        "get_knowledge_ingestion_dagster_status",
        MagicMock(side_effect=RuntimeError("dagster unavailable")),
    )
    assert (await knowledge_service.ingestion_status(identity, source_id))[
        "status"
    ] == "processing"

    repository.ingestion_status.side_effect = [
        {
            "status": "processing",
            "work_run": {
                "id": work_run_id,
                "external_run_id": "dagster-3",
            },
        },
        None,
    ]
    monkeypatch.setattr(
        service_module,
        "get_knowledge_ingestion_dagster_status",
        lambda _run_id: "SUCCESS",
    )
    assert (await knowledge_service.ingestion_status(identity, source_id))[
        "status"
    ] == "processing"
    repository.ingestion_status.side_effect = None
    repository.ingestion_status.return_value = {
        "status": "active",
        "work_run": None,
    }
    assert (await knowledge_service.ingestion_status(identity, source_id))[
        "status"
    ] == "active"

    repository.ingestion_status.return_value = None
    with pytest.raises(TenantKnowledgeNotFoundError):
        await knowledge_service.ingestion_status(identity, source_id)

    scoped = identity.model_copy(update={"roles": ["Sales"]})
    repository.get_record = AsyncMock(return_value=None)
    with pytest.raises(TenantKnowledgeNotFoundError):
        await knowledge_service.ingestion_status(scoped, source_id)
    repository.get_record.return_value = {"id": source_id}
    knowledge_service.access_policy.allows.return_value = False
    with pytest.raises(TenantKnowledgePermissionError):
        await knowledge_service.ingestion_status(scoped, source_id)


@pytest.mark.asyncio
async def test_retry_ingestion_preflight_and_persistence_failure_paths(
    knowledge_service, identity, monkeypatch
):
    source_id = uuid4()
    base = {
        "id": source_id,
        "status": "failed",
        "name": "Doc",
        "metadata": {},
        "checksum_sha256": "checksum",
    }
    knowledge_service.repository.transaction = transaction_factory(None)
    with pytest.raises(TenantKnowledgeNotFoundError):
        await knowledge_service.retry_ingestion(identity, source_id)

    active = {**base, "status": "active"}
    knowledge_service.repository.transaction = transaction_factory(active)
    with pytest.raises(TenantKnowledgeConflictError, match="Only failed"):
        await knowledge_service.retry_ingestion(identity, source_id)

    knowledge_service.repository.transaction = transaction_factory(base)
    with pytest.raises(TenantKnowledgeConflictError, match="staged source"):
        await knowledge_service.retry_ingestion(identity, source_id)

    invalid_path = {
        **base,
        "metadata": {"document": {"staged_path": "/invalid"}},
    }
    knowledge_service.repository.transaction = transaction_factory(invalid_path)
    monkeypatch.setattr(
        service_module,
        "staged_upload_path",
        MagicMock(side_effect=TenantKnowledgeValidationError("missing")),
    )
    with pytest.raises(TenantKnowledgeConflictError, match="no longer available"):
        await knowledge_service.retry_ingestion(identity, source_id)

    valid_path = {
        **base,
        "metadata": {"document": {"staged_path": "/valid.pdf"}},
    }
    knowledge_service.repository.transaction = transaction_factory(valid_path)
    monkeypatch.setattr(
        service_module, "staged_upload_path", lambda path: path
    )
    monkeypatch.setattr(
        service_module, "trigger_knowledge_ingestion", lambda **_kwargs: "run"
    )
    knowledge_service.repository.set_ingestion_external_run = AsyncMock(
        side_effect=RuntimeError("write failed")
    )
    result = await knowledge_service.retry_ingestion(identity, source_id)
    assert result["work_run"]["external_run_id"] == "run"


def test_governance_and_event_helpers_cover_error_branches(
    knowledge_service, identity, monkeypatch
):
    from leoai.enterprise.models import GovernanceAction

    assert TenantKnowledgeService._governance_dimensions([
        {
            "approval_status": "approved",
            "status": None,
            "visibility_scope": None,
            "count": 2,
        },
        {
            "approval_status": None,
            "status": "active",
            "visibility_scope": None,
            "count": 3,
        },
        {
            "approval_status": None,
            "status": None,
            "visibility_scope": "internal",
            "count": 4,
        },
        {
            "approval_status": None,
            "status": None,
            "visibility_scope": None,
            "count": 9,
        },
    ]) == (
        {"approved": 2},
        {"active": 3},
        {"internal": 4},
    )
    monkeypatch.setattr(
        service_module,
        "publish_knowledge_ingestion_event",
        MagicMock(side_effect=RuntimeError("event unavailable")),
    )
    TenantKnowledgeService._publish_ingestion_event(
        "enterprise", uuid4(), uuid4(), "failed", error="failed"
    )

    base = {
        "approval_status": "approved",
        "visibility_scope": "internal",
        "approved_by": "actor",
        "approved_at": datetime.now(timezone.utc),
    }
    with pytest.raises(TenantKnowledgeValidationError, match="visibility scope"):
        TenantKnowledgeService._next_source_state(
            identity, base, GovernanceAction.SET_VISIBILITY, None
        )
    with pytest.raises(TenantKnowledgeValidationError, match="Only approved"):
        TenantKnowledgeService._next_source_state(
            identity,
            {**base, "approval_status": "draft"},
            GovernanceAction.SET_VISIBILITY,
            "public",
        )
    with pytest.raises(
        TenantKnowledgeValidationError,
        match="Unsupported knowledge visibility scope",
    ):
        TenantKnowledgeService._next_source_state(
            identity,
            base,
            GovernanceAction.SET_VISIBILITY,
            "restricted",
        )
    with pytest.raises(TenantKnowledgeConflictError):
        TenantKnowledgeService._next_source_state(
            identity, base, GovernanceAction.APPROVE, None
        )
    rejected = TenantKnowledgeService._next_source_state(
        identity,
        {**base, "approval_status": "pending_review"},
        GovernanceAction.REJECT,
        None,
    )
    assert rejected["approval_status"] == "rejected"
    expired = TenantKnowledgeService._next_source_state(
        identity, base, GovernanceAction.EXPIRE, None
    )
    assert expired["visibility_scope"] == "internal"


def test_profile_summary_falls_back_to_authorized_sample_counts():
    summary = EnterpriseChatService._profile_prompt_summary({
        "items": [
            {
                "profile_kind": "lead",
                "profile_status": "active",
                "project_name": "River",
                "updated_at": datetime(
                    2026, 1, 1, tzinfo=timezone.utc
                ),
            },
            {
                "profile_kind": "customer",
                "profile_status": "inactive",
            },
        ],
        "total": 2,
        "data_scope": "authorized_records",
    })
    assert summary["kind_counts"] == {"lead": 1, "customer": 1}
    assert summary["status_counts"] == {"active": 1, "inactive": 1}
    assert summary["project_counts"] == {"River": 1}
    assert summary["total"] is None


def test_deterministic_answer_handles_non_matching_inputs():
    assert EnterpriseChatService._deterministic_analytics_answer(
        "business_kpis", "count", "en", []
    ) is None
    assert EnterpriseChatService._deterministic_analytics_answer(
        "profiles", "show profiles", "en", []
    ) is None
    assert EnterpriseChatService._deterministic_analytics_answer(
        "profiles", "count profiles", "en", []
    ) is None
    assert EnterpriseChatService._deterministic_analytics_answer(
        "profiles",
        "count profiles",
        "en",
        [{
            "reference": "E1",
            "resource": "customer_profile",
            "content": {"rows": [{"segment": "lead", "record_count": 1}]},
        }],
    ) is None


@pytest.mark.asyncio
async def test_chat_cache_and_preference_error_paths(identity):
    cache = SimpleNamespace(
        set=AsyncMock(side_effect=ValueError("invalid")),
        get_preferences=AsyncMock(return_value={"history": "invalid"}),
        set_preferences=AsyncMock(),
    )
    service = EnterpriseChatService(cache=cache)
    service.access_policy = SimpleNamespace(grants=AsyncMock(return_value=[]))
    response = EnterpriseChatResponse(
        tenant_id="enterprise",
        question="question",
        agent_type="profiles",
        answer="answer",
        generated_at=datetime.now(timezone.utc),
    )
    assert await service._cache_response("enterprise", {}, response) is response

    catalog = await service.question_catalog(
        identity.model_copy(update={
            "permissions": normalize_executive_permissions(
                "CEO / Executive", None
            )
        }),
        "CEO / Executive",
    )
    assert catalog["role"] == "CEO / Executive"
    original = service.QUESTION_CATALOG
    service.QUESTION_CATALOG = (
        {**original[0], "domain": "unknown"},
        *original[1:],
    )
    with pytest.raises(TenantKnowledgeValidationError):
        await service.question_catalog(
            identity, "CEO / Executive"
        )
    service.QUESTION_CATALOG = original

    with pytest.raises(TenantKnowledgeValidationError):
        await service.save_question_preferences(
            identity,
            "CEO / Executive",
            ExecutiveQuestionPreferences(pinned_ids=["outside"]),
        )
    saved = await service.save_question_preferences(
        identity,
        "CEO / Executive",
        ExecutiveQuestionPreferences(),
    )
    assert saved == {"pinned_ids": [], "expanded_domains": []}

    await service.record_question_use(identity, "CEO / Executive", "invalid")
    cache.get_preferences.side_effect = ValueError("broken")
    await service.record_question_use(
        identity, "CEO / Executive", "profile-mix"
    )


@pytest.mark.asyncio
async def test_chat_record_source_and_entity_filters(identity):
    source_id = uuid4()
    repository = SimpleNamespace(
        get_record=AsyncMock(return_value={"id": source_id})
    )
    service = EnterpriseChatService(repository=repository)
    async def allows(_identity, _resource, _action, record):
        return record.get("allowed", True)

    service.access_policy = SimpleNamespace(allows=allows)
    assert await service._filter_chat_records(
        identity,
        "projects",
        [{"id": 1, "allowed": True}, {"id": 2, "allowed": False}],
    ) == [{"id": 1, "allowed": True}]
    assert await service._authorized_source_ids(
        identity.model_copy(update={"roles": ["Sales"]}),
        [str(source_id)],
    ) == [str(source_id)]
    assert await service._authorized_source_ids(
        identity, [str(source_id)]
    ) == [str(source_id)]

    entity_id = str(uuid4())
    resolved = EntityResolutionResult(
        original_question="project",
        optimized_question="project",
        primary_entity=ResolvedEntity(
            resource="projects",
            record_id=entity_id,
            title="River",
            confidence=1,
        ),
        entities=[
            ResolvedEntity(
                resource="projects",
                record_id=entity_id,
                title="River",
                confidence=1,
            )
        ],
        record_groups={"projects": [{"id": entity_id, "allowed": True}]},
        knowledge_sources=[{"id": str(source_id)}],
        knowledge_source_ids=[str(source_id)],
    )
    filtered = await service._filter_entity_resolution(
        identity.model_copy(update={"roles": ["Sales"]}), resolved
    )
    assert filtered.primary_entity is not None
    assert filtered.knowledge_source_ids == [str(source_id)]
    service.repository.get_record.return_value = None
    rejected = await service._filter_entity_resolution(
        identity.model_copy(update={"roles": ["Sales"]}), resolved
    )
    assert rejected.knowledge_source_ids == []
    assert await service._filter_entity_resolution(identity, resolved) is resolved


def test_low_level_chat_helpers_and_evidence_rendering():
    assert not EnterpriseChatService._looks_incomplete("")
    assert not EnterpriseChatService._looks_incomplete("\n")
    assert EnterpriseChatService._looks_incomplete("**open")
    assert EnterpriseChatService._looks_incomplete("`open")
    assert EnterpriseChatService._looks_incomplete("[open")
    assert EnterpriseChatService._looks_incomplete("CODE-")
    assert EnterpriseChatService._client() is not None
    assert not EnterpriseChatService._looks_incomplete(
        "Complete answer [E1]."
    )

    assert EnterpriseChatService._evidence_snippet(
        "record", [], "[]"
    ) == "No records."
    assert "2 records" in EnterpriseChatService._evidence_snippet(
        "record", [{}, {}], "[{},{}]"
    )
    assert EnterpriseChatService._evidence_snippet(
        "record", {"unknown": True}, "{}"
    ) == "Internal business record."
    assert EnterpriseChatService._evidence_snippet(
        "knowledge", {"unknown": True}, "{}"
    ) == "Approved source."
    assert EnterpriseChatService._evidence_snippet(
        "record", [1, {"name": "River"}], "[1, {}]"
    ).endswith(": River.")
    assert EnterpriseChatService._evidence_snippet(
        "record",
        {"name": "A", "status": "active", "unit_code": "U1",
         "project_code": "P1", "metric_code": "M1", "value": 1},
        "{}",
    ).count(";") == 4

    assert EnterpriseChatService._is_entity_detail_question(
        "Cho tôi xem chi tiết hồ sơ dự án River Park"
    )
    assert EnterpriseChatService._is_entity_detail_question(
        "Show details for opportunity LAND-BC-2026-001"
    )
    assert not EnterpriseChatService._is_entity_detail_question(
        "Compare project conversion rates by region"
    )


def test_entity_detail_mode_prompts_for_focused_record_profile(identity):
    entity_id = str(uuid4())
    resolution = EntityResolutionResult(
        original_question="chi tiết dự án",
        optimized_question="chi tiết dự án ENTERPRISE River Park",
        primary_entity=ResolvedEntity(
            resource="projects",
            record_id=entity_id,
            code="HCM_TP_RIVER_01",
            title="ENTERPRISE River Park",
            location="Bình Chánh, TP. Hồ Chí Minh",
            confidence=0.98,
        ),
        record_groups={
            "projects": [{
                "id": entity_id,
                "project_code": "HCM_TP_RIVER_01",
                "name": "ENTERPRISE River Park",
            }]
        },
    )

    prompt = EnterpriseChatService._build_prompt(
        identity,
        "Cho tôi xem thông tin chi tiết dự án River Park",
        "vi",
        "projects_inventory",
        [],
        "CEO / Executive",
        resolution,
    )
    selected = EnterpriseChatService._primary_record_groups(
        ["projects", "units"],
        [[resolution.record_groups["projects"][0]], [{
            "id": str(uuid4()),
            "unit_code": "A-1205",
        }]],
        resolution,
    )

    assert "### Entity detail mode" in prompt
    assert "focused profile for this entity" in prompt
    assert "Do not include unrelated records" in prompt
    assert selected == [("projects", resolution.record_groups["projects"])]


@pytest.mark.asyncio
async def test_record_not_found_and_knowledge_source_crud_branches(
    knowledge_service, identity
):
    repository = knowledge_service.repository
    record_id = uuid4()
    repository.get_record = AsyncMock(return_value=None)
    with pytest.raises(TenantKnowledgeNotFoundError):
        await knowledge_service.update_record(
            identity, "projects", record_id, {"name": "Updated"}
        )
    with pytest.raises(TenantKnowledgeNotFoundError):
        await knowledge_service.delete_record(
            identity, "projects", record_id
        )

    repository.get_record.return_value = {"id": record_id}
    repository.create_record = AsyncMock(return_value={"id": record_id})
    created = await knowledge_service.create_record(
        identity,
        "knowledge-sources",
        {"name": "Doc", "source_type": "uploaded_document"},
    )
    assert created["id"] == record_id
    repository.update_record = AsyncMock(return_value={"id": record_id})
    await knowledge_service.update_record(
        identity,
        "projects",
        record_id,
        {"name": "Updated", "expected_version": 2},
    )
    assert repository.update_record.await_args.kwargs["expected_version"] == 2


@pytest.mark.asyncio
async def test_workspace_not_found_and_cached_overview_paths(
    knowledge_service, identity
):
    repository = knowledge_service.repository
    repository.investment_opportunity_detail = AsyncMock(
        return_value=(None, [], [])
    )
    with pytest.raises(TenantKnowledgeNotFoundError):
        await knowledge_service.investment_opportunity_detail(
            identity, uuid4()
        )

    repository.project_customer_profiles = AsyncMock(return_value=None)
    with pytest.raises(TenantKnowledgeNotFoundError):
        await knowledge_service.project_customer_profiles(
            identity, uuid4()
        )
    repository.project_customer_profiles.return_value = {
        "project_id": uuid4(),
        "project_name": "River",
        "items": [],
        "total": 0,
        "page": 1,
        "page_size": 20,
        "has_next": False,
        "lead_count": 0,
        "customer_count": 0,
    }
    repository.get_record = AsyncMock(return_value=None)
    with pytest.raises(TenantKnowledgeNotFoundError):
        await knowledge_service.project_customer_profiles(
            identity, uuid4()
        )

    knowledge_service.overview_cache = SimpleNamespace(
        get=AsyncMock(return_value={"invalid": True}),
        set=AsyncMock(),
    )
    repository.overview = AsyncMock(return_value=SimpleNamespace(
        counts={},
        governance=[],
        quality={
            "versioned": 0,
            "effective_dated": 0,
            "with_citations": 0,
            "with_audit": 0,
        },
        activity=[],
    ))
    assert (await knowledge_service.overview(identity)).tenant_id == "enterprise"


def test_governance_visibility_success_and_profile_non_mapping_rows():
    from leoai.enterprise.models import GovernanceAction

    changed = TenantKnowledgeService._next_source_state(
        TenantIdentity(
            tenant_id="enterprise",
            subject="ceo",
            roles=["CEO / Executive"],
        ),
        {
            "approval_status": "approved",
            "visibility_scope": "internal",
            "approved_by": "ceo",
            "approved_at": None,
        },
        GovernanceAction.SET_VISIBILITY,
        "partner",
    )
    assert changed["visibility_scope"] == "partner"
    summary = EnterpriseChatService._profile_prompt_summary({
        "items": [1],
        "data_scope": "authorized_records",
    })
    assert summary["sample_size"] == 1


def test_build_evidence_covers_all_record_categories():
    facts, evidence = EnterpriseChatService._build_evidence(
        {"projects": 2},
        [("projects", [{"id": uuid4(), "name": "River"}])],
        [{
            "id": uuid4(),
            "content": "Approved content",
            "source_name": "Policy",
            "uri": "demo://policy",
            "code_name": "POLICY",
            "source_type": "document",
            "metadata": {
                "embedding_provider": "google",
                "embedding_model": "model",
                "embedding_seed": "semantic",
            },
            "distance": 0.1,
            "lexical_score": 2,
            "chunk_sequence": 1,
            "updated_at": datetime.now(timezone.utc),
        }],
        executive_brief=({"id": uuid4(), "title": "Brief"}, [{"id": uuid4()}]),
        investment_pipeline=[{"id": uuid4()}],
        project_performance=[{"id": uuid4()}],
        metric_values=[{"metric_code": "KPI"}],
        profiles={"total": 10},
        surveys={"survey_count": 2},
        analytics=[{
            "title": "Profile mix",
            "entity": "customer_profile",
            "rows": [{"record_count": 10}],
        }],
    )
    assert len(facts) == len(evidence) == 11
    assert facts[-1]["data_quality"]["embedding_model"] == "model"


class AgentRepository:
    async def overview(self, _tenant_id):
        return SimpleNamespace(counts={"projects": 1})

    async def search_enterprise_records(self, *_args, **_kwargs):
        return []

    async def enterprise_analytics(self, _tenant_id, query):
        return {
            "entity": query.data_entity,
            "title": query.title,
            "rows": [],
        }

    async def executive_brief(self, _tenant_id):
        return {"id": uuid4(), "title": "Brief"}, [{"id": uuid4()}]

    async def project_performance(self, _tenant_id):
        return [{"id": uuid4()}]

    async def investment_pipeline(self, _tenant_id):
        return [{"id": uuid4(), "opportunity_code": "O1"}]

    async def enterprise_metric_values(self, _tenant_id):
        return []

    async def customer_profiles(self, *_args, **_kwargs):
        return {
            "items": [{"id": uuid4(), "profile_kind": "lead"}],
            "total": 1,
            "kind_counts": {"lead": 1},
            "status_counts": {"active": 1},
        }

    async def enterprise_survey_summary(self, _tenant_id):
        return {
            "surveys": [{
                "id": uuid4(),
                "response_count": 3,
                "submitted_count": 2,
            }],
            "survey_count": 1,
        }


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "agent_type",
    [
        "business_kpis",
        "surveys",
        "executive_overview",
        "sales_project_performance",
        "profiles",
    ],
)
async def test_load_agent_data_covers_specialist_branches(agent_type):
    identity = TenantIdentity(
        tenant_id="enterprise",
        subject="ceo",
        roles=["CEO / Executive"],
    )
    service = EnterpriseChatService(repository=AgentRepository())
    loaded = await service._load_agent_data(identity, agent_type, ["profile"])
    assert "overview" in loaded
    assert all(not records for records in loaded["record_groups"])


@pytest.mark.asyncio
async def test_load_agent_data_filters_scoped_profiles_and_surveys():
    identity = TenantIdentity(
        tenant_id="enterprise",
        subject="sales",
        roles=["Sales"],
        permissions=normalize_executive_permissions("Sales", None),
    )
    service = EnterpriseChatService(repository=AgentRepository())
    service.access_policy = SimpleNamespace(
        grants=AsyncMock(return_value=[]),
        allows=AsyncMock(side_effect=lambda *args: True),
    )
    profiles = await service._load_agent_data(
        identity, "profiles", ["profile"]
    )
    assert profiles["profiles"]["counts_complete"] is False
    surveys = await service._load_agent_data(
        identity, "surveys", ["survey"]
    )
    assert surveys["surveys"]["response_count"] == 3

    finance = identity.model_copy(update={
        "subject": "finance",
        "roles": ["Finance"],
        "permissions": normalize_executive_permissions("Finance", None),
    })
    finance_surveys = await service._load_agent_data(
        finance, "surveys", ["survey"]
    )
    assert finance_surveys["surveys"] is None

    ceo = identity.model_copy(update={
        "roles": ["CEO / Executive"],
        "permissions": normalize_executive_permissions(
            "CEO / Executive", None
        ),
    })
    await service._load_agent_data(ceo, "legal_entities", ["legal"])
    legal = await service._load_agent_data(
        ceo,
        "sales_project_performance",
        ["legal"],
        entity_resolution=EntityResolutionResult(
            original_question="legal",
            optimized_question="legal",
            primary_entity=ResolvedEntity(
                resource="opportunities",
                record_id=str(uuid4()),
                title="Land",
                confidence=1,
            ),
        ),
    )
    assert len(legal["project_performance"]) == 1

    empty_repo = AgentRepository()
    empty_repo.overview = AsyncMock(return_value=None)
    empty_service = EnterpriseChatService(repository=empty_repo)
    empty_service.access_policy = SimpleNamespace(
        grants=AsyncMock(return_value=[]),
        allows=AsyncMock(return_value=True),
    )
    await empty_service._load_agent_data(
        identity, "profiles", ["profile"],
        entity_resolution=EntityResolutionResult(
            original_question="profile",
            optimized_question="profile",
            primary_entity=ResolvedEntity(
                resource="projects",
                record_id=str(uuid4()),
                title="River",
                confidence=1,
            ),
        ),
    )


@pytest.mark.asyncio
async def test_answer_without_knowledge_source_permission():
    permissions = normalize_executive_permissions("Sales", None)
    permissions["knowledge-sources"]["view"] = False
    permissions["knowledge-sources"]["manage"] = False
    partner = TenantIdentity(
        tenant_id="enterprise",
        subject="sales",
        roles=["Sales"],
        permissions=permissions,
    )
    service = chat_service_for_answer()
    service.access_policy = SimpleNamespace(
        grants=AsyncMock(return_value=[]),
        allows=AsyncMock(return_value=False),
    )
    service.ai_client = SimpleNamespace(
        generate_content=lambda *_args, **_kwargs: "Answer [E1]."
    )
    response = await service.answer(
        partner,
        "Which projects matter?",
        "en",
        "projects_inventory",
    )
    assert response.answer == "Answer [E1]."


class ChatEmbedding:
    dimensions = 768

    def encode(self, *_args, **_kwargs):
        return [1.0] + [0.0] * 767


def chat_service_for_answer():
    repository = SimpleNamespace(
        retrieve_enterprise_chunks=AsyncMock(return_value=[]),
        get_record=AsyncMock(return_value=None),
    )
    resolver = SimpleNamespace(
        resolve=AsyncMock(return_value=EntityResolutionResult(
            original_question="question",
            optimized_question="question",
        ))
    )
    cache = SimpleNamespace(
        get=AsyncMock(return_value=None),
        set=AsyncMock(return_value=True),
        get_preferences=AsyncMock(return_value={}),
        set_preferences=AsyncMock(),
    )
    service = EnterpriseChatService(
        repository=repository,
        embedding_model=ChatEmbedding(),
        cache=cache,
        entity_resolver=resolver,
    )
    service._load_agent_data = AsyncMock(return_value={
        "overview": SimpleNamespace(counts={"projects": 2}),
        "record_groups": [[]],
        "analytics": [],
        "executive_brief": (None, []),
        "investment_pipeline": [],
        "project_performance": [],
        "metric_values": [],
        "profiles": None,
        "surveys": None,
    })
    return service


@pytest.mark.asyncio
async def test_answer_validates_identity_and_selected_source():
    service = chat_service_for_answer()
    ceo = TenantIdentity(
        tenant_id="enterprise",
        subject="ceo",
        roles=["CEO / Executive"],
    )
    with pytest.raises(TenantKnowledgeValidationError, match="required"):
        await service.answer(ceo, "", "en")
    with pytest.raises(TenantKnowledgeValidationError, match="executive role"):
        await service.answer(
            TenantIdentity.model_construct(
                tenant_id="enterprise",
                subject="unknown",
                roles=["unknown"],
                permissions={},
            ),
            "question",
            "en",
        )
    with pytest.raises(TenantKnowledgeValidationError, match="not valid"):
        await service.answer(
            ceo, "question", "en", executive_role="not-a-role"
        )
    with pytest.raises(TenantKnowledgeValidationError, match="not available"):
        await service.answer(
            ceo, "question", "en", executive_role="Sales"
        )

    sales = TenantIdentity(
        tenant_id="enterprise",
        subject="sales",
        roles=["Sales"],
        permissions=normalize_executive_permissions("Sales", None),
    )
    service.access_policy = SimpleNamespace(
        grants=AsyncMock(return_value=[]),
    )
    with pytest.raises(TenantKnowledgePermissionError):
        await service.answer(
            sales,
            "question",
            "en",
            agent_type="profiles",
            executive_role="Sales",
            source_ids=[uuid4()],
        )


@pytest.mark.asyncio
async def test_answer_cache_lookup_invalid_and_cache_hit():
    service = chat_service_for_answer()
    service.cache.get.side_effect = ValueError("invalid cache")
    service._load_agent_data = AsyncMock(return_value={
        **service._load_agent_data.return_value,
        "record_groups": [[]],
    })
    service.ai_client = SimpleNamespace(
        generate_content=lambda *_args, **_kwargs: "Answer [E1]."
    )
    ceo = TenantIdentity(
        tenant_id="enterprise",
        subject="ceo",
        roles=["CEO / Executive"],
    )
    response = await service.answer(
        ceo, "Which projects matter?", "en", "projects_inventory"
    )
    assert response.answer == "Answer [E1]."

    service.cache.get.side_effect = None
    service.cache.get.return_value = {"invalid": True}
    invalid_response = await service.answer(
        ceo, "Which projects matter?", "en", "projects_inventory"
    )
    assert invalid_response.answer == "Answer [E1]."

    service.cache.get.return_value = response.model_dump(mode="json")
    service.record_question_use = AsyncMock()
    cached = await service.answer(
        ceo,
        "Which projects matter?",
        "en",
        "projects_inventory",
        question_id="project-risks",
    )
    assert cached.answer == "Answer [E1]."
    service.record_question_use.assert_awaited()


@pytest.mark.asyncio
async def test_answer_deterministic_branch_records_question_use():
    service = chat_service_for_answer()
    service._deterministic_analytics_answer = MagicMock(
        return_value="Aggregate answer [E1]."
    )
    service.record_question_use = AsyncMock()
    ceo = TenantIdentity(
        tenant_id="enterprise",
        subject="ceo",
        roles=["CEO / Executive"],
    )
    response = await service.answer(
        ceo,
        "Which projects matter?",
        "en",
        "projects_inventory",
        question_id="project-risks",
    )
    assert response.answer == "Aggregate answer [E1]."
    service.record_question_use.assert_awaited_once()
    service.record_question_use.reset_mock()
    await service.answer(
        ceo,
        "Which projects matter?",
        "en",
        "projects_inventory",
    )
    service.record_question_use.assert_not_awaited()


@pytest.mark.asyncio
async def test_answer_retrieval_and_generation_failure_paths():
    service = chat_service_for_answer()
    ceo = TenantIdentity(
        tenant_id="enterprise",
        subject="ceo",
        roles=["CEO / Executive"],
    )
    bad_embedding = SimpleNamespace(
        dimensions=1,
        encode=lambda *_args, **_kwargs: [1.0],
    )
    service.embedding_model = bad_embedding
    with pytest.raises(TenantKnowledgeUnavailableError):
        await service.answer(
            ceo, "Which projects matter?", "en", "projects_inventory"
        )

    service.embedding_model = ChatEmbedding()
    service.repository.retrieve_enterprise_chunks.side_effect = RuntimeError(
        "database"
    )
    with pytest.raises(TenantKnowledgeUnavailableError):
        await service.answer(
            ceo, "Which projects matter?", "en", "projects_inventory"
        )

    service.repository.retrieve_enterprise_chunks.side_effect = None
    service.ai_client = SimpleNamespace(
        generate_content=MagicMock(side_effect=RuntimeError("provider"))
    )
    with pytest.raises(TenantKnowledgeUnavailableError):
        await service.answer(
            ceo, "Which projects matter?", "en", "projects_inventory"
        )


@pytest.mark.asyncio
async def test_answer_recovers_generation_and_rejects_ungrounded_output():
    ceo = TenantIdentity(
        tenant_id="enterprise",
        subject="ceo",
        roles=["CEO / Executive"],
    )
    service = chat_service_for_answer()
    client = SimpleNamespace(
        generate_content=MagicMock(side_effect=["Answer without citation", "Answer [E1]."])
    )
    service.ai_client = client
    result = await service.answer(
        ceo, "Which projects matter?", "en", "projects_inventory",
        question_id="project-risks",
    )
    assert result.answer == "Answer [E1]."
    assert client.generate_content.call_count == 2

    service = chat_service_for_answer()
    service.ai_client = SimpleNamespace(
        generate_content=MagicMock(side_effect=["", ""])
    )
    with pytest.raises(TenantKnowledgeUnavailableError, match="complete answer"):
        await service.answer(
            ceo, "Which projects matter?", "en", "projects_inventory"
        )

    service = chat_service_for_answer()
    service.ai_client = SimpleNamespace(
        generate_content=MagicMock(
            side_effect=["No citation [", "Still no citation"]
        )
    )
    with pytest.raises(TenantKnowledgeUnavailableError, match="ground"):
        await service.answer(
            ceo, "Which projects matter?", "en", "projects_inventory"
        )


@pytest.mark.asyncio
async def test_answer_document_scope_without_chunks():
    service = chat_service_for_answer()
    ceo = TenantIdentity(
        tenant_id="enterprise",
        subject="ceo",
        roles=["CEO / Executive"],
    )
    response = await service.answer(
        ceo,
        "Summarize this document",
        "en",
        source_ids=[uuid4()],
    )
    assert "no searchable content" in response.answer.lower()
