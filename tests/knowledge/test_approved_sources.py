import json
import re
from typing import get_args
from datetime import datetime, timezone
from contextlib import asynccontextmanager
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.exc import IntegrityError

from leoai.enterprise.errors import (
    TenantKnowledgeConflictError,
    TenantKnowledgeValidationError,
)
from leoai.enterprise.models import (
    GovernanceAction,
    KnowledgeSourceCreateRequest,
    KnowledgeSourceUpdateRequest,
    KnowledgeSourceTypeValue,
    TenantIdentity,
    normalize_executive_role,
)
from leoai.knowledge.models import KnowledgeSourceType
from leoai.enterprise.repository import TenantKnowledgeUnitOfWork
from leoai.enterprise.service import TenantKnowledgeService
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
    assert created.summary == "Board policy"
    with pytest.raises(ValueError, match="summary cannot be blank"):
        KnowledgeSourceCreateRequest(name="Board policy", summary="   ")

    with pytest.raises(ValueError, match="At least one"):
        KnowledgeSourceUpdateRequest()
    with pytest.raises(ValueError, match="Input should be"):
        KnowledgeSourceCreateRequest(name="Public", visibility_scope="public")


@pytest.mark.parametrize(
    "source_type",
    [
        "ebook", "image", "course_lecture", "presentation_slides", "faq",
        "property_listing", "project_brochure", "floor_plan",
        "property_valuation", "market_analysis", "sales_contract",
        "lease_agreement", "zoning_approval", "construction_spec",
        "handover_document",
        "hotel_property_profile", "room_inventory", "travel_itinerary",
        "tour_package", "reservation_policy", "guest_review",
        "hospitality_sop", "destination_guide",
        "homestay_guesthouse_profile", "restaurant_profile",
        "cafe_bar_profile", "banquet_service", "travel_agency_profile",
        "travel_transport", "amusement_park_profile",
        "spa_wellness_profile", "cruise_profile", "event_service",
        "course_syllabus", "lesson_plan", "lecture_notes", "exam_paper",
        "student_handbook", "admissions_guide", "curriculum",
        "training_material",
    ],
)
def test_popular_knowledge_source_types_are_accepted(source_type):
    created = KnowledgeSourceCreateRequest(
        name=f"Popular source: {source_type}",
        source_type=source_type,
    )

    assert created.source_type == source_type
    assert KnowledgeSourceType(source_type).value == source_type


def test_knowledge_source_types_stay_consistent_across_surfaces():
    enum_values = {member.value for member in KnowledgeSourceType}
    literal_values = set(get_args(KnowledgeSourceTypeValue))
    assert literal_values == enum_values

    root = Path(__file__).resolve().parents[2]
    html = (root / "resources/templates/admin/views/modals/knowledge-source-upload.html").read_text()
    html_values = set(re.findall(r'<option value="([^"]+)"', html)) - {"internal"}
    assert html_values == enum_values

    sql = (root / "sql_scripts/leo360_schema.sql").read_text()
    enum_block = re.search(
        r"CREATE TYPE knowledge_source_type AS ENUM \((.*?)\n\s*\);",
        sql,
        re.DOTALL,
    )
    assert enum_block is not None
    sql_values = set(re.findall(r"'([^']+)'", enum_block.group(1)))
    assert sql_values == enum_values

    config = (root / "resources/js/admin/dashboard/config.js").read_text()
    source_field = re.search(
        r'\["source_type", "sourceType", "select", true, "[^"]*", \[(.*?)\]\]',
        config,
        re.DOTALL,
    )
    assert source_field is not None
    config_values = set(re.findall(r'"([a-z][a-z0-9]*(?:_[a-z0-9]+)*)"', source_field.group(1)))
    assert config_values == enum_values

    text_files = []
    value_files = []
    for filename in (
        "i18n-texts-en.js",
        "i18n-texts-vi.js",
        "i18n-values-en.js",
        "i18n-values-vi.js",
    ):
        content = (
            root / "resources/js/admin/dashboard" / filename
        ).read_text()
        keys = set(re.findall(r'^\s*"([^"]+)":', content, re.MULTILINE))
        if "i18n-texts-" in filename:
            text_files.append(keys)
        else:
            value_files.append(keys)

    option_i18n_keys = set(
        re.findall(r'<option[^>]*data-i18n="([^"]+)"', html)
    ) - {"internal"}
    group_i18n_keys = set(
        re.findall(r'<optgroup[^>]*data-i18n-label="([^"]+)"', html)
    )
    for keys in text_files:
        assert option_i18n_keys <= keys
        assert group_i18n_keys <= keys
        assert "knowledgeSourceTypeHint" in keys
    for keys in value_files:
        assert enum_values <= keys


@pytest.mark.asyncio
async def test_upload_stages_pending_source_without_extraction_or_embedding(monkeypatch):
    captured = {}
    staged = Path("data/knowledge-uploads/test-upload.md").absolute()

    class Repository:
        async def create_pending_knowledge_source(
            self, tenant_id, values, **kwargs
        ):
            captured.update(
                tenant_id=tenant_id,
                values=values,
                **kwargs,
            )
            source = values | {"id": kwargs["source_id"]}
            run = {
                "id": kwargs["work_run_id"],
                "status": "queued",
                "resource_id": kwargs["source_id"],
            }
            return source, run

        async def set_ingestion_external_run(
            self, tenant_id, work_run_id, external_run_id
        ):
            captured["external_run_id"] = external_run_id
            return {
                "id": work_run_id,
                "status": "queued",
                "external_run_id": external_run_id,
            }

    extractor = Mock(name="extractor")
    embedding = Mock(name="embedding_model")
    submit = Mock(return_value="dagster-run-1")
    monkeypatch.setattr(
        "leoai.enterprise.service.extract_uploaded_text",
        extractor,
    )
    monkeypatch.setattr(
        "leoai.enterprise.service.stage_upload",
        lambda *_args, **_kwargs: staged,
    )
    monkeypatch.setattr(
        "leoai.enterprise.service.trigger_knowledge_ingestion",
        submit,
    )

    service = TenantKnowledgeService(
        repository=Repository(),
        overview_cache=SimpleNamespace(),
        embedding_model=embedding,
    )
    result = await service.upload_knowledge_source(
        identity(),
        "strategy.md",
        "text/markdown",
        b"# Strategy\n\nApproved operating guidance.",
        {
            "name": "Strategy",
            "owner_unit": "Executive Office",
            "code_name": "UNTRUSTED_CODE",
        },
    )

    assert captured["tenant_id"] == "enterprise"
    assert captured["values"]["approval_status"] == "draft"
    assert captured["values"]["status"] == "pending"
    assert captured["values"]["visibility_scope"] == "internal"
    assert captured["values"]["source_type"] == "uploaded_document"
    assert captured["values"]["code_name"] == "DOCUMENT"
    assert captured["values"]["metadata"]["document"]["file_name"] == "strategy.md"
    assert captured["values"]["metadata"]["document"]["byte_size"] == len(
        b"# Strategy\n\nApproved operating guidance."
    )
    assert captured["values"]["metadata"]["document"]["chunk_count"] == 0
    assert captured["values"]["metadata"]["document"]["staged_path"] == str(staged)
    assert extractor.call_count == 0
    assert embedding.encode.call_count == 0
    submit.assert_called_once()
    assert result["source"]["name"] == "Strategy"
    assert result["work_run"]["external_run_id"] == "dagster-run-1"
    assert result["dagster_run_id"] == "dagster-run-1"


@pytest.mark.asyncio
async def test_ingestion_status_reconciles_dagster_success(monkeypatch):
    source_id = uuid4()
    work_run_id = uuid4()
    reconcile_calls = []

    class Repository:
        async def ingestion_status(self, tenant_id, requested_source_id):
            assert tenant_id == "enterprise"
            assert requested_source_id == source_id
            if reconcile_calls:
                return {
                    "status": "active",
                    "chunk_count": 20,
                    "work_run": {
                        "id": work_run_id,
                        "status": "completed",
                        "external_run_id": "dagster-success",
                    },
                    "latest_error": None,
                }
            return {
                "status": "processing",
                "chunk_count": 0,
                "work_run": {
                    "id": work_run_id,
                    "status": "running",
                    "external_run_id": "dagster-success",
                },
                "latest_error": None,
            }

        async def reconcile_ingestion_terminal_status(
            self, tenant_id, requested_source_id, requested_work_run_id,
            dagster_status,
        ):
            assert tenant_id == "enterprise"
            assert requested_source_id == source_id
            assert requested_work_run_id == work_run_id
            assert dagster_status == "SUCCESS"
            reconcile_calls.append(dagster_status)

    monkeypatch.setattr(
        "leoai.enterprise.service."
        "get_knowledge_ingestion_dagster_status",
        lambda _run_id: "SUCCESS",
    )
    service = TenantKnowledgeService(
        repository=Repository(), overview_cache=SimpleNamespace()
    )

    result = await service.ingestion_status(identity(), source_id)

    assert result["status"] == "active"
    assert result["chunk_count"] == 20
    assert reconcile_calls == ["SUCCESS"]


@pytest.mark.asyncio
async def test_duplicate_upload_reuses_existing_source(monkeypatch):
    source_id = uuid4()
    staged = Path("data/knowledge-uploads/duplicate.md").absolute()

    class Repository:
        async def create_pending_knowledge_source(self, *_args, **_kwargs):
            raise IntegrityError("insert", {}, Exception("duplicate"))

        async def get_knowledge_source_by_checksum(
            self, tenant_id, checksum
        ):
            assert tenant_id == "enterprise"
            assert len(checksum) == 64
            return {
                "id": source_id,
                "name": "Existing strategy",
                "status": "active",
            }

        async def ingestion_status(self, tenant_id, existing_id):
            assert tenant_id == "enterprise"
            assert existing_id == source_id
            return {
                "status": "active",
                "chunk_count": 4,
                "work_run": {
                    "id": uuid4(),
                    "status": "completed",
                    "external_run_id": "existing-run",
                },
            }

    submit = Mock()
    monkeypatch.setattr(
        "leoai.enterprise.service.stage_upload",
        lambda *_args, **_kwargs: staged,
    )
    monkeypatch.setattr(
        "leoai.enterprise.service.trigger_knowledge_ingestion",
        submit,
    )
    service = TenantKnowledgeService(
        repository=Repository(), overview_cache=SimpleNamespace()
    )

    result = await service.upload_knowledge_source(
        identity(),
        "strategy.md",
        "text/markdown",
        b"# Strategy",
    )

    assert result["reused"] is True
    assert result["source"]["id"] == source_id
    assert result["source"]["chunk_count"] == 4
    assert result["dagster_run_id"] == "existing-run"
    submit.assert_not_called()


@pytest.mark.asyncio
async def test_retry_queues_same_staged_file_as_new_dagster_run(monkeypatch):
    source_id = uuid4()
    staged_path = "data/knowledge-uploads/source-run.txt"
    created_runs = []

    source = {
        "id": source_id,
        "name": "Board brief",
        "status": "failed",
        "approval_status": "draft",
        "checksum_sha256": "0" * 64,
        "updated_at": datetime.now(timezone.utc),
        "metadata": {
            "document": {
                "staged_path": staged_path,
                "file_name": "brief.txt",
            }
        },
    }

    class Unit:
        async def lock_source(self, requested_id):
            assert requested_id == source_id
            return source

        async def mark_source_pending(self, requested_id, **_kwargs):
            assert requested_id == source_id

        async def create_work_run(self, **kwargs):
            created_runs.append(kwargs)
            return {"id": kwargs["run_id"], "status": "queued"}

        async def append_audit_event(self, **_kwargs):
            pass

    class Repository:
        @asynccontextmanager
        async def transaction(self, _tenant_id):
            yield Unit()

        async def set_ingestion_external_run(
            self, _tenant_id, run_id, external_run_id
        ):
            return {
                "id": run_id,
                "status": "queued",
                "external_run_id": external_run_id,
            }

    submit = Mock(return_value="dagster-retry-1")
    monkeypatch.setattr(
        "leoai.enterprise.service.staged_upload_path",
        lambda path: Path(path).absolute(),
    )
    monkeypatch.setattr(
        "leoai.enterprise.service.trigger_knowledge_ingestion",
        submit,
    )

    service = TenantKnowledgeService(
        repository=Repository(), overview_cache=SimpleNamespace()
    )
    result = await service.retry_ingestion(identity(), source_id)

    assert len(created_runs) == 1
    assert submit.call_args.kwargs["staged_path"].endswith(staged_path)
    assert str(created_runs[0]["run_id"]) == submit.call_args.kwargs["work_run_id"]
    assert result["work_run"]["external_run_id"] == "dagster-retry-1"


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
        source_id = str(uuid4())
        work_run_id = str(uuid4())
        return {
            "source": {
                "id": source_id,
                "name": metadata["name"],
                "status": "pending",
            },
            "work_run": {"id": work_run_id, "status": "queued"},
            "dagster_run_id": "dagster-1",
        }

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

    assert response.status_code == 202
    assert captured["filename"] == "brief.txt"
    assert captured["content_type"] == "text/plain"
    assert captured["metadata"]["owner_unit"] == "Board Office"
    assert response.json()["source"]["status"] == "pending"
    assert response.json()["work_run"]["status"] == "queued"


def test_ingestion_status_route_returns_latest_run_and_error(monkeypatch):
    source_id = uuid4()
    expected = {
        "status": "failed",
        "chunk_count": 0,
        "work_run": {
            "id": str(uuid4()),
            "status": "failed",
            "external_run_id": "dagster-1",
        },
        "latest_error": "parse failed",
    }

    async def ingestion_status(identity_value, requested_source_id):
        assert identity_value.tenant_id == "enterprise"
        assert requested_source_id == source_id
        return expected

    monkeypatch.setattr(
        "leobot_router.leobot_tenant_knowledge_router.service.ingestion_status",
        ingestion_status,
    )
    response = TestClient(_app_for({
        "tenant_id": "enterprise",
        "subject": "director@example.test",
        "roles": ["leo-admin", "Director"],
    })).get(
        f"/api/v1/tenant-knowledge/knowledge-sources/{source_id}/ingestion-status"
    )

    assert response.status_code == 200
    assert response.json() == expected


def test_ingestion_events_replays_terminal_redis_state(monkeypatch):
    source_id = uuid4()
    terminal = json.dumps({
        "source_id": str(source_id),
        "work_run_id": str(uuid4()),
        "status": "active",
        "chunk_count": 3,
    })

    async def ingestion_status(_identity, _source_id):
        return {
            "status": "active",
            "chunk_count": 3,
            "work_run": None,
            "latest_error": None,
        }

    class RedisClient:
        async def get(self, _key):
            return terminal

    @asynccontextmanager
    async def subscribe(_source_id):
        yield RedisClient(), SimpleNamespace()

    monkeypatch.setattr(
        "leobot_router.leobot_tenant_knowledge_router.service.ingestion_status",
        ingestion_status,
    )
    monkeypatch.setattr(
        "leobot_router.leobot_tenant_knowledge_router.subscribe_knowledge_ingestion_events",
        subscribe,
    )
    response = TestClient(_app_for({
        "tenant_id": "enterprise",
        "subject": "director@example.test",
        "roles": ["leo-admin", "Director"],
    })).get(
        f"/api/v1/tenant-knowledge/knowledge-sources/{source_id}/ingestion-events"
    )

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    assert '"status":"active"' in response.text
    assert '"chunk_count":3' in response.text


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


@pytest.mark.parametrize(
    "role",
    ["Super Admin", "CEO", "Director", "Legal & Compliance"],
)
def test_authorized_roles_can_approve_knowledge_source(monkeypatch, role):
    source_id = uuid4()
    captured = {}

    async def transition(
        identity_value,
        requested_source_id,
        *,
        action,
        reason,
        visibility_scope,
        expected_updated_at,
    ):
        captured.update(
            identity=identity_value,
            source_id=requested_source_id,
            action=action,
        )
        now = datetime.now(timezone.utc)
        return {
            "id": source_id,
            "approval_status": "approved",
            "visibility_scope": "internal",
            "status": "active",
            "approved_by": identity_value.subject,
            "approved_at": now,
            "updated_at": now,
        }

    async def invalidate_tenant(_tenant_id):
        captured["tenant_invalidated"] = True

    async def invalidate_places():
        captured["places_invalidated"] = True

    monkeypatch.setattr(
        "leobot_router.leobot_tenant_knowledge_router.service.transition_source",
        transition,
    )
    monkeypatch.setattr(
        "leobot_router.leobot_tenant_knowledge_router.enterprise_chat_service",
        SimpleNamespace(invalidate_tenant=invalidate_tenant),
    )
    monkeypatch.setattr(
        "leobot_router.leobot_tenant_knowledge_router.chat_response_cache",
        SimpleNamespace(invalidate_places=invalidate_places),
    )

    response = TestClient(_app_for({
        "tenant_id": "enterprise",
        "subject": f"{role.lower()}@example.test",
        "roles": ["leo-admin", role],
    })).post(
        f"/api/v1/tenant-knowledge/knowledge-sources/{source_id}/governance",
        json={"action": "approve"},
    )

    assert response.status_code == 200
    assert captured["action"] == GovernanceAction.APPROVE
    assert captured["identity"].roles == [normalize_executive_role(role)]
    assert captured["tenant_invalidated"] is True
    assert captured["places_invalidated"] is True


@pytest.mark.parametrize(
    "role",
    ["Super Admin", "superadmin", "CEO", "ceo"],
)
def test_privileged_roles_can_approve_own_knowledge_source(role):
    now = datetime.now(timezone.utc)
    identity_value = identity(role)

    result = TenantKnowledgeService._next_source_state(
        identity_value,
        {
            "user_id": identity_value.subject,
            "approval_status": "pending_review",
            "visibility_scope": "internal",
            "approved_by": None,
            "approved_at": None,
            "updated_at": now,
        },
        GovernanceAction.APPROVE,
        None,
    )

    assert result["approval_status"] == "approved"
    assert result["approved_by"] == identity_value.subject
    assert result["approved_at"] is not None


@pytest.mark.parametrize("role", ["Director", "Legal & Compliance"])
def test_non_privileged_approvers_cannot_approve_own_knowledge_source(role):
    identity_value = identity(role)

    with pytest.raises(
        TenantKnowledgeConflictError,
        match="Only Super Admin or CEO / Executive",
    ):
        TenantKnowledgeService._next_source_state(
            identity_value,
            {
                "user_id": identity_value.subject,
                "approval_status": "pending_review",
                "visibility_scope": "internal",
                "approved_by": None,
                "approved_at": None,
                "updated_at": datetime.now(timezone.utc),
            },
            GovernanceAction.APPROVE,
            None,
        )


def test_sales_cannot_approve_own_knowledge_source():
    now = datetime.now(timezone.utc)
    identity_value = identity("Sales")

    with pytest.raises(
        TenantKnowledgeValidationError,
        match="Only an authorized knowledge approver",
    ):
        TenantKnowledgeService._next_source_state(
            identity_value,
            {
                "user_id": identity_value.subject,
                "approval_status": "pending_review",
                "visibility_scope": "internal",
                "approved_by": None,
                "approved_at": None,
                "updated_at": now,
            },
            GovernanceAction.APPROVE,
            None,
        )


def test_sales_cannot_approve_knowledge_source():
    source_id = uuid4()
    response = TestClient(_app_for({
        "tenant_id": "enterprise",
        "subject": "sales@example.test",
        "roles": ["leo-admin", "Sales"],
        "permissions": {
            "knowledge-sources": {"view": True, "manage": True},
        },
    })).post(
        f"/api/v1/tenant-knowledge/knowledge-sources/{source_id}/governance",
        json={"action": "approve"},
    )

    assert response.status_code == 403
