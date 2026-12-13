import asyncio
import csv
import hashlib
import io
import json
import logging
import re
from datetime import datetime, timezone
from typing import Any, Literal, Mapping, Sequence, cast
from uuid import NAMESPACE_URL, UUID, uuid5

from openpyxl import load_workbook
from pydantic import BaseModel, ValidationError
from redis.exceptions import RedisError
from sqlalchemy.exc import IntegrityError
from uuid6 import uuid7

from leoai.ai.client import AIClient, get_embedding_model
from leoai.enterprise.overview_cache import DashboardOverviewCache
from leoai.infrastructure.database import DEFAULT_EMBED_DIM, validate_embedding
from leoai.enterprise.cache import EnterpriseChatCache
from leoai.enterprise.resolver import (
    EnterpriseEntityResolver,
    EntityResolutionResult,
)
from leoai.enterprise.data.enterprise_chat import (
    ENTERPRISE_AGENT_CONFIG,
    ENTERPRISE_CHAT_SYSTEM_INSTRUCTION,
    ENTERPRISE_DOCUMENT_CHAT_INSTRUCTION,
)
from leoai.enterprise.data.enterprise_data_query import EnterpriseDataQuery
from leoai.enterprise.data.executive_questions import (
    EXECUTIVE_QUESTION_CATALOG,
    EXECUTIVE_QUESTION_ANALYTICS,
    EXECUTIVE_ROLE_QUESTION_PRIORITIES,
)
from leoai.enterprise.errors import (
    TenantKnowledgeConflictError,
    TenantKnowledgeError,
    TenantKnowledgeNotFoundError,
    TenantKnowledgePermissionError,
    TenantKnowledgeUnavailableError,
    TenantKnowledgeValidationError,
)
from leoai.enterprise.authorization import (
    ScopedAccessPolicy,
    identity_has_tenant_wide_scope,
)
from leoai.enterprise.models import (
    AuditEventSummary,
    CustomerProfileDetail,
    CustomerProfileCreateRequest,
    CustomerProfilePage,
    CustomerProfileUpdateRequest,
    DataImportResult,
    EnterpriseAgentType,
    EnterpriseDataSourceId,
    EnterpriseChatEvidence,
    EntityResolutionSummary,
    ExecutiveQuestionPreferences,
    EnterpriseChatResponse,
    PublicKnowledgeChatResponse,
    ExecutiveRole,
    ExecutiveBriefWorkspace,
    GovernanceAction,
    InvestmentOpportunityDetail,
    InvestmentPipelineWorkspace,
    LegalEntityCreateRequest,
    LegalEntityUpdateRequest,
    KnowledgeGovernanceSummary,
    KnowledgeSourceCreateRequest,
    KnowledgeSourceUpdateRequest,
    MetricCreateRequest,
    MetricUpdateRequest,
    PaginatedRecords,
    OpportunityCreateRequest,
    OpportunityUpdateRequest,
    ProjectPerformanceWorkspace,
    ProjectCustomerProfilePage,
    ProjectCreateRequest,
    ProjectUpdateRequest,
    LegalEntityRelationshipSummary,
    TenantCounts,
    TenantIdentity,
    TenantOverview,
    UnitCreateRequest,
    UnitUpdateRequest,
    normalize_executive_role,
    KNOWLEDGE_APPROVER_ROLES,
    identity_can_access,
    default_executive_permissions,
)
from leoai.enterprise.repository import TenantKnowledgeRepository
from leoai.knowledge.documents import (
    extract_uploaded_text,
    stage_upload,
    staged_upload_path,
    validate_uploaded_document_metadata,
)
from leoai.public_share import public_slug
from leoai.knowledge.ingestion.dagster import (
    get_knowledge_ingestion_dagster_status,
    trigger_knowledge_ingestion,
)
from leoai.knowledge.ingestion.events import publish_knowledge_ingestion_event

__all__ = [
    "TenantKnowledgeConflictError",
    "TenantKnowledgeError",
    "TenantKnowledgeNotFoundError",
    "TenantKnowledgeService",
    "TenantKnowledgeValidationError",
    "TenantKnowledgeUnavailableError",
    "EnterpriseChatService",
]

logger = logging.getLogger(__name__)


def _row_dict(row: Mapping[str, Any]) -> dict[str, Any]:
    return dict(row)


def _tenant(identity: TenantIdentity) -> str:
    tenant_id = identity.tenant_id.strip()
    if not tenant_id:
        raise TenantKnowledgeValidationError("Tenant identity is required.")
    return tenant_id


def _hash_record(value: Any) -> str:
    payload = json.dumps(value, default=str, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


CREATE_MODELS: dict[str, type[BaseModel]] = {
    "legal-entities": LegalEntityCreateRequest,
    "projects": ProjectCreateRequest,
    "units": UnitCreateRequest,
    "opportunities": OpportunityCreateRequest,
    "metrics": MetricCreateRequest,
    "knowledge-sources": KnowledgeSourceCreateRequest,
}
UPDATE_MODELS: dict[str, type[BaseModel]] = {
    "legal-entities": LegalEntityUpdateRequest,
    "projects": ProjectUpdateRequest,
    "units": UnitUpdateRequest,
    "opportunities": OpportunityUpdateRequest,
    "metrics": MetricUpdateRequest,
    "knowledge-sources": KnowledgeSourceUpdateRequest,
}
MAX_IMPORT_BYTES = 5 * 1024 * 1024
MAX_IMPORT_ROWS = 1000
def _extract_uploaded_text(filename: str, content: bytes) -> str:
    return extract_uploaded_text(filename, content)


def _parse_import_content(
    filename: str,
    content: bytes,
) -> list[dict[str, Any]]:
    if len(content) > MAX_IMPORT_BYTES:
        raise TenantKnowledgeValidationError(
            "Import file must be no larger than 5 MB."
        )
    suffix = filename.rsplit(".", 1)[-1].casefold() if "." in filename else ""
    if suffix == "csv":
        try:
            decoded = content.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise TenantKnowledgeValidationError(
                "CSV files must use UTF-8 encoding."
            ) from exc
        reader = csv.DictReader(io.StringIO(decoded))
        if not reader.fieldnames:
            raise TenantKnowledgeValidationError(
                "The import file does not contain a header row."
            )
        raw_rows = list(reader)
    elif suffix == "xlsx":
        try:
            workbook = load_workbook(
                io.BytesIO(content), read_only=True, data_only=True
            )
            sheet = workbook.active
            values = sheet.iter_rows(values_only=True)
            header_values = next(values, ())
            headers = [
                str(value).strip() if value is not None else ""
                for value in header_values
            ]
            if not any(headers):
                raise TenantKnowledgeValidationError(
                    "The import file does not contain a header row."
                )
            raw_rows = [
                {
                    header: row[index] if index < len(row) else None
                    for index, header in enumerate(headers)
                    if header
                }
                for row in values
            ]
        except TenantKnowledgeValidationError:
            raise
        except Exception as exc:
            raise TenantKnowledgeValidationError(
                "The Excel file is invalid or unreadable."
            ) from exc
    else:
        raise TenantKnowledgeValidationError(
            "Import file must be a CSV or .xlsx spreadsheet."
        )

    rows: list[dict[str, Any]] = []
    for row in raw_rows:
        normalized = {
            str(key).strip().replace("-", "_").replace(" ", "_"): value
            for key, value in row.items()
            if key is not None and str(key).strip()
        }
        if not normalized or all(
            value is None or (isinstance(value, str) and not value.strip())
            for value in normalized.values()
        ):
            continue
        for field in ("attributes", "metadata"):
            value = normalized.get(field)
            if isinstance(value, str) and value.strip():
                try:
                    normalized[field] = json.loads(value)
                except json.JSONDecodeError as exc:
                    raise TenantKnowledgeValidationError(
                        f"Import field '{field}' must contain valid JSON."
                    ) from exc
            elif isinstance(value, str):
                normalized[field] = None
        normalized = {
            key: None
            if isinstance(value, str) and not value.strip()
            else value.strip()
            if isinstance(value, str)
            else value
            for key, value in normalized.items()
        }
        rows.append(normalized)
        if len(rows) > MAX_IMPORT_ROWS:
            raise TenantKnowledgeValidationError(
                f"Import is limited to {MAX_IMPORT_ROWS} rows."
            )
    if not rows:
        raise TenantKnowledgeValidationError(
            "The import file does not contain any records."
        )
    return rows


def _validate_import_rows(
    model: type[BaseModel],
    rows: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    validated: list[dict[str, Any]] = []
    for row_number, values in enumerate(rows, start=2):
        normalized_values = dict(values)
        for field in ("attributes", "metadata"):
            if normalized_values.get(field) is None:
                normalized_values.pop(field, None)
        try:
            validated.append(
                model.model_validate(normalized_values).model_dump(mode="python")
            )
        except ValidationError as exc:
            message = exc.errors(include_url=False)[0]["msg"]
            raise TenantKnowledgeValidationError(
                f"Row {row_number}: {message}"
            ) from exc
    return validated


def _validate_model(
    model: type[BaseModel], values: Mapping[str, Any]
) -> BaseModel:
    try:
        return model.model_validate(values)
    except ValidationError as exc:
        message = exc.errors(include_url=False)[0]["msg"]
        raise TenantKnowledgeValidationError(message) from exc


class TenantKnowledgeService:
    """Tenant-scoped orchestration; database queries remain in the repository."""

    def __init__(
        self,
        repository: TenantKnowledgeRepository | None = None,
        overview_cache: DashboardOverviewCache | None = None,
        embedding_model: Any | None = None,
    ):
        self.repository = repository or TenantKnowledgeRepository()
        self.access_policy = ScopedAccessPolicy(self.repository)
        self.overview_cache = overview_cache or DashboardOverviewCache()
        self._overview_load_locks: dict[str, asyncio.Lock] = {}
        self.embedding_model = embedding_model

    @staticmethod
    def _tenant_wide(identity: TenantIdentity) -> bool:
        return identity_has_tenant_wide_scope(identity)

    async def _require_scoped_access(
        self,
        identity: TenantIdentity,
        resource: str,
        action: str,
        record: Mapping[str, Any],
    ) -> None:
        if not await self.access_policy.allows(
            identity, resource, action, record
        ):
            raise TenantKnowledgePermissionError(
                f"You do not have {action} access to this scoped resource."
            )

    async def _list_scoped_records(
        self,
        identity: TenantIdentity,
        resource: str,
        *,
        page: int,
        page_size: int,
        search: str | None,
        filters: dict[str, str] | None,
    ) -> tuple[list[dict[str, Any]], int, dict[str, str]]:
        batch_page = 1
        batch_size = 100
        authorized: list[dict[str, Any]] = []
        normalized_filters: dict[str, str] = {}
        while True:
            records, total, normalized_filters = (
                await self.repository.list_records(
                    _tenant(identity),
                    resource,
                    page=batch_page,
                    page_size=batch_size,
                    search=search,
                    filters=filters,
                )
            )
            for record in records:
                if await self.access_policy.allows(
                    identity, resource, "view", record
                ):
                    authorized.append(dict(record))
            if batch_page * batch_size >= total:
                break
            batch_page += 1
        start = (page - 1) * page_size
        return (
            authorized[start:start + page_size],
            len(authorized),
            normalized_filters,
        )

    async def _filter_scoped_records(
        self,
        identity: TenantIdentity,
        resource: str,
        records: Sequence[Mapping[str, Any]],
        action: str = "view",
    ) -> list[dict[str, Any]]:
        allowed: list[dict[str, Any]] = []
        for record in records:
            if await self.access_policy.allows(
                identity, resource, action, record
            ):
                allowed.append(dict(record))
        return allowed

    async def list_access_grants(
        self, tenant_id: str, principal_subject: str | None = None
    ) -> list[dict[str, Any]]:
        clean_tenant_id = tenant_id.strip()
        if not clean_tenant_id:
            raise TenantKnowledgeValidationError("Tenant identity is required.")
        return await self.repository.list_access_grants(
            clean_tenant_id, principal_subject
        )

    async def create_access_grant(
        self,
        tenant_id: str,
        **values: Any,
    ) -> dict[str, Any]:
        clean_tenant_id = tenant_id.strip()
        if not clean_tenant_id:
            raise TenantKnowledgeValidationError("Tenant identity is required.")
        return dict(await self.repository.create_access_grant(
            clean_tenant_id, **values
        ))

    async def revoke_access_grant(
        self,
        tenant_id: str,
        grant_id: UUID,
        actor_subject: str,
    ) -> bool:
        clean_tenant_id = tenant_id.strip()
        if not clean_tenant_id:
            raise TenantKnowledgeValidationError("Tenant identity is required.")
        return await self.repository.revoke_access_grant(
            clean_tenant_id, grant_id, actor_subject
        )

    async def overview(self, identity: TenantIdentity) -> TenantOverview:
        tenant_id = _tenant(identity)
        cached_overview = await self._cached_overview(tenant_id)
        if cached_overview is not None:
            return self._scope_overview(identity, cached_overview)

        lock = self._overview_load_locks.setdefault(
            tenant_id, asyncio.Lock()
        )
        async with lock:
            cached_overview = await self._cached_overview(tenant_id)
            if cached_overview is not None:
                return self._scope_overview(identity, cached_overview)
            overview = await self._load_overview(tenant_id)
            await self.overview_cache.set(
                tenant_id, overview.model_dump(mode="json")
            )
        return self._scope_overview(identity, overview)

    async def _cached_overview(self, tenant_id: str) -> TenantOverview | None:
        cached = await self.overview_cache.get(tenant_id)
        if cached is None:
            return None
        try:
            return TenantOverview.model_validate(cached)
        except ValueError:
            logger.warning(
                "Invalid dashboard overview cache entry for tenant %s; "
                "loading fresh aggregates.",
                tenant_id,
            )
            return None

    async def _load_overview(self, tenant_id: str) -> TenantOverview:
        rows = await self.repository.overview(tenant_id)
        approval, ingestion, visibility = self._governance_dimensions(
            rows.governance
        )
        return TenantOverview(
            tenant_id=tenant_id,
            tenant_name=tenant_id.replace("_", " ").replace("-", " ").title(),
            as_of=datetime.now(timezone.utc),
            counts=TenantCounts(
                **{
                    key: int(rows.counts.get(key, 0) or 0)
                    for key in TenantCounts.model_fields
                }
            ),
            governance=KnowledgeGovernanceSummary(
                approval=approval,
                ingestion=ingestion,
                visibility=visibility,
                versioned=int(rows.quality["versioned"] or 0),
                effective_dated=int(rows.quality["effective_dated"] or 0),
                with_citations=int(rows.quality["with_citations"] or 0),
                with_audit=int(rows.quality["with_audit"] or 0),
            ),
            recent_activity=[
                AuditEventSummary(**_row_dict(row)) for row in rows.activity
            ],
        )

    def _scope_overview(
        self, identity: TenantIdentity, overview: TenantOverview
    ) -> TenantOverview:
        if not self._tenant_wide(identity):
            for field in TenantCounts.model_fields:
                setattr(overview.counts, field, 0)
            overview.governance = KnowledgeGovernanceSummary()
            overview.recent_activity = []
        return overview

    async def invalidate_overview_cache(self, tenant_id: str) -> None:
        normalized_tenant_id = tenant_id.strip()
        if not normalized_tenant_id:
            raise TenantKnowledgeValidationError("Tenant identity is required.")
        await self.overview_cache.invalidate_tenant(normalized_tenant_id)

    async def list_records(
        self,
        identity: TenantIdentity,
        resource: str,
        *,
        page: int = 1,
        page_size: int = 25,
        search: str | None = None,
        filters: dict[str, str] | None = None,
    ) -> PaginatedRecords:
        page = max(1, page)
        page_size = min(100, max(1, page_size))
        if self._tenant_wide(identity):
            records, total, normalized_filters = (
                await self.repository.list_records(
                    _tenant(identity),
                    resource,
                    page=page,
                    page_size=page_size,
                    search=search,
                    filters=filters,
                )
            )
        else:
            records, total, normalized_filters = (
                await self._list_scoped_records(
                    identity,
                    resource,
                    page=page,
                    page_size=page_size,
                    search=search,
                    filters=filters,
                )
            )
        return PaginatedRecords(
            items=[_row_dict(row) for row in records],
            total=total,
            page=page,
            page_size=page_size,
            has_next=(page * page_size) < total,
            filters=normalized_filters,
        )

    async def get_record(
        self, identity: TenantIdentity, resource: str, record_id: UUID
    ) -> dict[str, Any]:
        record = await self.repository.get_record(
            _tenant(identity), resource, record_id
        )
        if record is None:
            raise TenantKnowledgeNotFoundError("Record not found.")
        await self._require_scoped_access(
            identity, resource, "view", record
        )
        return _row_dict(record)

    async def public_knowledge_source(
        self, tenant_id: str, public_slug: str
    ) -> dict[str, Any]:
        record = await self.repository.get_public_knowledge_source(
            tenant_id, public_slug
        )
        if record is None:
            raise TenantKnowledgeNotFoundError(
                "Public knowledge source not found."
            )
        result = _row_dict(record)
        result.pop("chunks", None)
        return result

    async def metric_related_reports(
        self, identity: TenantIdentity, metric_id: UUID
    ) -> list[dict[str, Any]]:
        metric = await self.repository.get_record(
            _tenant(identity), "metrics", metric_id
        )
        if metric is None:
            raise TenantKnowledgeNotFoundError("Metric not found.")
        await self._require_scoped_access(
            identity, "metrics", "view", metric
        )
        return [
            _row_dict(row)
            for row in await self.repository.metric_related_reports(
                _tenant(identity), metric_id
            )
        ]

    async def create_record(
        self,
        identity: TenantIdentity,
        resource: str,
        values: Mapping[str, Any],
    ) -> dict[str, Any]:
        model = CREATE_MODELS.get(resource)
        if model is None:
            raise TenantKnowledgeValidationError(
                f"Resource '{resource}' is not manageable."
            )
        payload = _validate_model(model, values).model_dump(mode="python")
        if resource == "knowledge-sources":
            payload["public_slug"] = (
                payload.get("public_slug")
                or public_slug(str(payload["name"]))
            )
        await self._require_scoped_access(
            identity, resource, "manage", payload
        )
        if resource == "knowledge-sources":
            payload.update({
                "user_id": identity.subject,
                "status": "pending",
                "approval_status": "draft",
                "content_version": 1,
            })
        try:
            row = await self.repository.create_record(
                _tenant(identity), resource, payload, identity.subject
            )
        except IntegrityError as exc:
            raise TenantKnowledgeConflictError(
                "A record with the same unique value already exists."
            ) from exc
        return _row_dict(row)

    async def update_record(
        self,
        identity: TenantIdentity,
        resource: str,
        record_id: UUID,
        values: Mapping[str, Any],
    ) -> dict[str, Any]:
        model = UPDATE_MODELS.get(resource)
        if model is None:
            raise TenantKnowledgeValidationError(
                f"Resource '{resource}' is not manageable."
            )
        payload = _validate_model(model, values).model_dump(
            mode="python", exclude_unset=True
        )
        existing = await self.repository.get_record(
            _tenant(identity), resource, record_id
        )
        if existing is None:
            raise TenantKnowledgeNotFoundError("Record not found.")
        await self._require_scoped_access(
            identity, resource, "manage", existing
        )
        proposed = {**_row_dict(existing), **payload}
        await self._require_scoped_access(
            identity, resource, "manage", proposed
        )
        expected_version = payload.pop("expected_version", None)
        try:
            row = await self.repository.update_record(
                _tenant(identity),
                resource,
                record_id,
                payload,
                identity.subject,
                expected_version=expected_version,
            )
        except IntegrityError as exc:
            raise TenantKnowledgeConflictError(
                "The update conflicts with a unique or referenced record."
            ) from exc
        return _row_dict(row)

    async def delete_record(
        self,
        identity: TenantIdentity,
        resource: str,
        record_id: UUID,
    ) -> None:
        if resource not in CREATE_MODELS:
            raise TenantKnowledgeValidationError(
                f"Resource '{resource}' is not manageable."
            )
        existing = await self.repository.get_record(
            _tenant(identity), resource, record_id
        )
        if existing is None:
            raise TenantKnowledgeNotFoundError("Record not found.")
        await self._require_scoped_access(
            identity, resource, "manage", existing
        )
        try:
            await self.repository.delete_record(
                _tenant(identity), resource, record_id, identity.subject
            )
        except IntegrityError as exc:
            raise TenantKnowledgeConflictError(
                "The record is referenced and cannot be deleted."
            ) from exc

    async def upload_knowledge_source(
        self,
        identity: TenantIdentity,
        filename: str,
        content_type: str | None,
        content: bytes,
        metadata: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        clean_filename, normalized_mime = validate_uploaded_document_metadata(
            filename, content_type, len(content)
        )
        extension = clean_filename[clean_filename.rfind("."):].casefold()

        request_values = dict(metadata or {})
        request_values.setdefault("name", clean_filename)
        request_values.setdefault("source_type", "uploaded_document")
        request_values["code_name"] = "DOCUMENT"
        source_id = uuid7()
        request_values["public_slug"] = (
            request_values.get("public_slug")
            or public_slug(str(request_values.get("name") or clean_filename))
        )
        requested_summary = request_values.get("summary")
        summary_source = (
            "user"
            if isinstance(requested_summary, str) and requested_summary.strip()
            else "ingestion"
        )
        payload = _validate_model(
            KnowledgeSourceCreateRequest, request_values
        ).model_dump(mode="python")
        if summary_source == "ingestion":
            payload["summary"] = (
                f"Uploaded document {clean_filename}; summary pending ingestion."
            )[:500]
        else:
            payload["summary"] = payload["summary"].strip()[:500]
        await self._require_scoped_access(
            identity, "knowledge-sources", "manage", payload
        )
        run_id = uuid7()
        checksum = hashlib.sha256(content).hexdigest()
        logical_source_id = uuid5(
            NAMESPACE_URL,
            json.dumps(
                [_tenant(identity), "uploaded_document", checksum],
                separators=(",", ":"),
                sort_keys=True,
            ),
        )
        staged_path = stage_upload(
            f"{source_id}-{run_id}", extension, content
        )
        document_metadata = {
            **payload["metadata"],
            "document": {
                "file_name": clean_filename,
                "file_extension": extension.lstrip("."),
                "mime_type": normalized_mime,
                "byte_size": len(content),
                "checksum_sha256": checksum,
                "staged_path": str(staged_path),
                "chunk_count": 0,
                "summary_source": summary_source,
            },
        }
        payload.update({
            "user_id": identity.subject,
            "status": "pending",
            "approval_status": "draft",
            "content_version": 1,
            "logical_source_id": logical_source_id,
            "is_current": False,
            "checksum_sha256": checksum,
            "metadata": document_metadata,
        })
        input_hash = _hash_record({
            "source_id": str(source_id),
            "checksum_sha256": checksum,
            "byte_size": len(content),
        })
        try:
            source, work_run = await self.repository.create_pending_knowledge_source(
                _tenant(identity),
                payload,
                source_id=source_id,
                work_run_id=run_id,
                subject=identity.subject,
                idempotency_key=f"knowledge-upload:{source_id}:{checksum}",
                input_hash=input_hash,
            )
        except IntegrityError as exc:
            staged_path.unlink(missing_ok=True)
            existing = await self.repository.get_knowledge_source_by_checksum(
                _tenant(identity), checksum
            )
            if existing is not None:
                existing_id = cast(UUID, existing["id"])
                if existing["status"] == "failed":
                    result = await self.retry_ingestion(identity, existing_id)
                    return {**result, "reused": True}
                ingestion = await self.repository.ingestion_status(
                    _tenant(identity), existing_id
                )
                run = (ingestion or {}).get("work_run") or {}
                return {
                    "source": {
                        **_row_dict(existing),
                        "chunk_count": (ingestion or {}).get(
                            "chunk_count", 0
                        ),
                    },
                    "work_run": run,
                    "dagster_run_id": run.get("external_run_id"),
                    "reused": True,
                }
            raise TenantKnowledgeConflictError(
                "A knowledge source with the same record version or checksum exists."
            ) from exc
        except Exception:
            staged_path.unlink(missing_ok=True)
            raise
        try:
            dagster_run_id = await asyncio.to_thread(
                trigger_knowledge_ingestion,
                tenant_id=_tenant(identity),
                source_id=str(source_id),
                work_run_id=str(run_id),
                staged_path=str(staged_path),
            )
        except Exception as exc:
            error = str(exc)[:4000]
            await self.repository.fail_ingestion_submission(
                _tenant(identity), source_id, run_id, error
            )
            self._publish_ingestion_event(
                _tenant(identity),
                source_id,
                run_id,
                "failed",
                error=error,
            )
            raise TenantKnowledgeUnavailableError(
                "Document ingestion could not be queued."
            ) from exc
        try:
            work_run = await self.repository.set_ingestion_external_run(
                _tenant(identity), run_id, dagster_run_id
            )
        except Exception:
            logger.exception(
                "Dagster run %s was queued but its ID could not be persisted "
                "for knowledge work run %s",
                dagster_run_id,
                run_id,
            )
            work_run = {**_row_dict(work_run), "external_run_id": dagster_run_id}
        return {
            "source": {**_row_dict(source), "chunk_count": 0},
            "work_run": _row_dict(work_run),
            "dagster_run_id": dagster_run_id,
        }

    async def import_records(
        self,
        identity: TenantIdentity,
        resource: str,
        filename: str,
        content: bytes,
    ) -> DataImportResult:
        model = CREATE_MODELS.get(resource)
        if model is None or resource == "knowledge-sources":
            raise TenantKnowledgeValidationError(
                f"Resource '{resource}' cannot be imported."
            )
        values = _validate_import_rows(
            model, _parse_import_content(filename, content)
        )
        for value in values:
            await self._require_scoped_access(
                identity, resource, "manage", value
            )
        try:
            rows = await self.repository.import_records(
                _tenant(identity), resource, values, identity.subject
            )
        except IntegrityError as exc:
            raise TenantKnowledgeConflictError(
                "The import conflicts with an existing unique record."
            ) from exc
        return DataImportResult(
            resource=resource,
            imported=len(rows),
            items=[_row_dict(row) for row in rows],
        )

    async def executive_brief(
        self, identity: TenantIdentity
    ) -> ExecutiveBriefWorkspace:
        tenant_id = _tenant(identity)
        brief, actions = await self.repository.executive_brief(tenant_id)
        if not self._tenant_wide(identity):
            brief = (
                _row_dict(brief)
                if brief and await self.access_policy.allows(
                    identity, "executive-brief", "view", brief
                )
                else None
            )
            actions = [
                action
                for action in await self._filter_scoped_records(
                    identity, "projects", actions
                )
            ]
        return ExecutiveBriefWorkspace(
            tenant_id=tenant_id,
            as_of=datetime.now(timezone.utc),
            brief=_row_dict(brief) if brief else None,
            actions=[_row_dict(action) for action in actions],
        )

    async def investment_pipeline(
        self, identity: TenantIdentity
    ) -> InvestmentPipelineWorkspace:
        tenant_id = _tenant(identity)
        opportunities = await self.repository.investment_pipeline(tenant_id)
        if not self._tenant_wide(identity):
            opportunities = await self._filter_scoped_records(
                identity, "opportunities", opportunities
            )
        return InvestmentPipelineWorkspace(
            tenant_id=tenant_id,
            as_of=datetime.now(timezone.utc),
            opportunities=[_row_dict(item) for item in opportunities],
        )

    async def investment_opportunity_detail(
        self, identity: TenantIdentity, opportunity_id: UUID
    ) -> InvestmentOpportunityDetail:
        opportunity, scenarios, reports = (
            await self.repository.investment_opportunity_detail(
                _tenant(identity), opportunity_id
            )
        )
        if opportunity is None:
            raise TenantKnowledgeNotFoundError("Investment opportunity not found.")
        await self._require_scoped_access(
            identity, "opportunities", "view", opportunity
        )
        return InvestmentOpportunityDetail(
            opportunity=_row_dict(opportunity),
            scenarios=[_row_dict(item) for item in scenarios],
            reports=[_row_dict(item) for item in reports],
        )

    async def project_performance(
        self, identity: TenantIdentity
    ) -> ProjectPerformanceWorkspace:
        tenant_id = _tenant(identity)
        projects = await self.repository.project_performance(tenant_id)
        if not self._tenant_wide(identity):
            projects = await self._filter_scoped_records(
                identity, "projects", projects
            )
        return ProjectPerformanceWorkspace(
            tenant_id=tenant_id,
            as_of=datetime.now(timezone.utc),
            projects=[_row_dict(project) for project in projects],
        )

    async def project_customer_profiles(
        self,
        identity: TenantIdentity,
        project_id: UUID,
        *,
        page: int = 1,
        page_size: int = 20,
        search: str | None = None,
        profile_kind: str | None = None,
    ) -> ProjectCustomerProfilePage:
        if not identity_can_access(identity, "customer-profiles"):
            raise TenantKnowledgePermissionError(
                "Customer profile access is required for project customers."
            )
        result = await self.repository.project_customer_profiles(
            _tenant(identity),
            project_id,
            page=page,
            page_size=page_size,
            search=search,
            profile_kind=profile_kind,
        )
        if result is None:
            raise TenantKnowledgeNotFoundError("Project not found.")
        project = await self.repository.get_record(
            _tenant(identity), "projects", project_id
        )
        if project is None:
            raise TenantKnowledgeNotFoundError("Project not found.")
        await self._require_scoped_access(
            identity, "projects", "view", project
        )
        return ProjectCustomerProfilePage.model_validate(result)

    async def customer_profiles(
        self,
        identity: TenantIdentity,
        *,
        page: int = 1,
        page_size: int = 20,
        search: str | None = None,
        profile_kind: str | None = None,
        profile_status: str | None = None,
    ) -> CustomerProfilePage:
        result = await self.repository.customer_profiles(
            _tenant(identity),
            page=page,
            page_size=page_size,
            search=search,
            profile_kind=profile_kind,
            profile_status=profile_status,
        )
        if not self._tenant_wide(identity):
            result = {
                **result,
                "items": await self._filter_scoped_records(
                    identity, "customer-profiles", result.get("items", [])
                ),
            }
            result["total"] = len(result["items"])
            result["has_next"] = False
        return CustomerProfilePage.model_validate(result)

    async def customer_profile_detail(
        self,
        identity: TenantIdentity,
        cdp_profile_id: str,
    ) -> CustomerProfileDetail:
        result = await self.repository.customer_profile_detail(
            _tenant(identity), cdp_profile_id
        )
        if result is None:
            raise TenantKnowledgeNotFoundError("Customer profile not found.")
        await self._require_scoped_access(
            identity, "customer-profiles", "view", result.get("profile", result)
        )
        return CustomerProfileDetail.model_validate(result)

    async def update_customer_profile(
        self,
        identity: TenantIdentity,
        cdp_profile_id: str,
        updates: Mapping[str, Any],
    ) -> dict[str, Any]:
        values = _validate_model(
            CustomerProfileUpdateRequest, updates
        ).model_dump(mode="python", exclude_unset=True)
        current = await self.repository.customer_profile_detail(
            _tenant(identity), cdp_profile_id
        )
        if current is None:
            raise TenantKnowledgeNotFoundError("Customer profile not found.")
        await self._require_scoped_access(
            identity,
            "customer-profiles",
            "manage",
            current.get("profile", current),
        )
        proposed_profile = {
            **_row_dict(current.get("profile", current)),
            **values,
        }
        await self._require_scoped_access(
            identity,
            "customer-profiles",
            "manage",
            proposed_profile,
        )
        try:
            result = await self.repository.update_customer_profile(
                _tenant(identity),
                cdp_profile_id,
                values,
                identity.subject,
            )
        except IntegrityError as exc:
            raise TenantKnowledgeConflictError(
                "The customer profile could not be updated."
            ) from exc
        if result is None:
            raise TenantKnowledgeNotFoundError("Customer profile not found.")
        return _row_dict(result)

    async def delete_customer_profile(
        self,
        identity: TenantIdentity,
        cdp_profile_id: str,
    ) -> None:
        current = await self.repository.customer_profile_detail(
            _tenant(identity), cdp_profile_id
        )
        if current is None:
            raise TenantKnowledgeNotFoundError("Customer profile not found.")
        await self._require_scoped_access(
            identity,
            "customer-profiles",
            "manage",
            current.get("profile", current),
        )
        deleted = await self.repository.delete_customer_profile(
            _tenant(identity), cdp_profile_id, identity.subject
        )
        if not deleted:
            raise TenantKnowledgeNotFoundError("Customer profile not found.")

    async def create_customer_profile(
        self,
        identity: TenantIdentity,
        values: Mapping[str, Any],
    ) -> dict[str, Any]:
        payload = _validate_model(
            CustomerProfileCreateRequest, values
        ).model_dump(mode="python")
        await self._require_scoped_access(
            identity, "customer-profiles", "manage", payload
        )
        try:
            row = await self.repository.create_customer_profile(
                _tenant(identity), payload, identity.subject
            )
        except IntegrityError as exc:
            raise TenantKnowledgeConflictError(
                "A customer profile with this ID already exists."
            ) from exc
        return _row_dict(row)

    async def import_customer_profiles(
        self,
        identity: TenantIdentity,
        filename: str,
        content: bytes,
    ) -> DataImportResult:
        values = _validate_import_rows(
            CustomerProfileCreateRequest,
            _parse_import_content(filename, content),
        )
        for value in values:
            await self._require_scoped_access(
                identity, "customer-profiles", "manage", value
            )
        try:
            rows = await self.repository.import_customer_profiles(
                _tenant(identity), values, identity.subject
            )
        except IntegrityError as exc:
            raise TenantKnowledgeConflictError(
                "The import conflicts with an existing customer profile."
            ) from exc
        return DataImportResult(
            resource="customer-profiles",
            imported=len(rows),
            items=[_row_dict(row) for row in rows],
        )

    async def legal_entity_relationships(
        self,
        identity: TenantIdentity,
        entity_id: UUID,
    ) -> LegalEntityRelationshipSummary:
        entity = await self.repository.get_record(
            _tenant(identity), "legal-entities", entity_id
        )
        if entity is None:
            raise TenantKnowledgeNotFoundError("Legal entity not found.")
        await self._require_scoped_access(
            identity, "legal-entities", "view", entity
        )
        result = await self.repository.legal_entity_relationships(
            _tenant(identity), entity_id
        )
        if result is None:
            raise TenantKnowledgeNotFoundError("Legal entity not found.")
        if not self._tenant_wide(identity):
            result = dict(result)
            parent = result.get("parent")
            result["parent"] = (
                parent
                if parent
                and await self.access_policy.allows(
                    identity, "legal-entities", "view", parent
                )
                else None
            )
            result["subsidiaries"] = await self._filter_scoped_records(
                identity, "legal-entities", result.get("subsidiaries", [])
            )
            result["projects"] = await self._filter_scoped_records(
                identity, "projects", result.get("projects", [])
            )
            result["opportunities"] = await self._filter_scoped_records(
                identity, "opportunities", result.get("opportunities", [])
            )
            projects = result["projects"]
            opportunities = result["opportunities"]
            result["metrics"] = {
                "subsidiary_count": len(result["subsidiaries"]),
                "project_count": len(projects),
                "unit_count": sum(
                    int(row.get("unit_count") or 0) for row in projects
                ),
                "available_units": sum(
                    int(row.get("available_units") or 0)
                    for row in projects
                ),
                "sold_units": sum(
                    int(row.get("sold_units") or 0) for row in projects
                ),
                "opportunity_count": len(opportunities),
                "opportunity_value": float(sum(
                    row.get("asking_price") or 0
                    for row in opportunities
                )),
            }
        return LegalEntityRelationshipSummary.model_validate(result)

    async def transition_source(
        self,
        identity: TenantIdentity,
        source_id: UUID,
        *,
        action: GovernanceAction,
        reason: str | None,
        visibility_scope: str | None,
        expected_updated_at: datetime | None,
    ) -> dict[str, Any]:
        tenant_id = _tenant(identity)
        async with self.repository.transaction(tenant_id) as unit:
            current = await unit.lock_source(source_id)
            if current is None:
                raise TenantKnowledgeNotFoundError("Knowledge source not found.")
            await self._require_scoped_access(
                identity,
                "knowledge-sources",
                "approve" if action in {
                    GovernanceAction.APPROVE,
                    GovernanceAction.REJECT,
                } else "manage",
                current,
            )
            if expected_updated_at and current["updated_at"] != expected_updated_at:
                raise TenantKnowledgeConflictError(
                    "The knowledge source changed after it was loaded."
                )
            if action == GovernanceAction.APPROVE:
                if current.get("user_id") == identity.subject:
                    raise TenantKnowledgeConflictError(
                        "A knowledge source cannot be approved by its uploader."
                    )
                if not await unit.source_ingestion_ready(source_id):
                    raise TenantKnowledgeConflictError(
                        "Only successfully ingested sources can be approved."
                    )

            next_state = self._next_source_state(
                identity,
                current,
                action,
                visibility_scope,
            )
            updated = await unit.update_source(
                source_id,
                approval_status=next_state["approval_status"],
                visibility_scope=next_state["visibility_scope"],
                approved_by=next_state["approved_by"],
                approved_at=next_state["approved_at"],
                updated_at=next_state["updated_at"],
            )
            await unit.append_audit_event(
                subject=identity.subject,
                action=f"knowledge_source.{action.value}",
                entity_id=source_id,
                before_hash=_hash_record(_row_dict(current)),
                after_hash=_hash_record(_row_dict(updated)),
                detail={"reason": reason} if reason else {},
            )
        return _row_dict(updated)

    async def retry_ingestion(
        self, identity: TenantIdentity, source_id: UUID
    ) -> dict[str, Any]:
        tenant_id = _tenant(identity)
        async with self.repository.transaction(tenant_id) as unit:
            source = await unit.lock_source(source_id)
            if source is None:
                raise TenantKnowledgeNotFoundError("Knowledge source not found.")
            await self._require_scoped_access(
                identity, "knowledge-sources", "manage", source
            )
            if source["status"] != "failed":
                raise TenantKnowledgeConflictError(
                    "Only failed ingestion runs can be retried."
                )
            document = (source.get("metadata") or {}).get("document") or {}
            staged_path = document.get("staged_path")
            if not isinstance(staged_path, str) or not staged_path:
                raise TenantKnowledgeConflictError(
                    "The failed ingestion has no staged source file to retry."
                )
            try:
                staged_path = str(staged_upload_path(staged_path))
            except TenantKnowledgeValidationError as exc:
                raise TenantKnowledgeConflictError(
                    "The failed ingestion staged file is no longer available."
                ) from exc

            now = datetime.now(timezone.utc)
            run_id = uuid7()
            input_hash = _hash_record(
                {
                    "source_id": str(source_id),
                    "work_run_id": str(run_id),
                    "checksum_sha256": source.get("checksum_sha256"),
                }
            )
            await unit.mark_source_pending(source_id, updated_at=now)
            run = await unit.create_work_run(
                run_id=run_id,
                source_id=source_id,
                subject=identity.subject,
                idempotency_key=f"knowledge-retry:{source_id}:{input_hash}",
                input_hash=input_hash,
            )
            await unit.append_audit_event(
                subject=identity.subject,
                action="knowledge_source.retry",
                entity_id=source_id,
                work_run_id=run_id,
                detail={"source_name": source["name"]},
            )
        try:
            dagster_run_id = await asyncio.to_thread(
                trigger_knowledge_ingestion,
                tenant_id=tenant_id,
                source_id=str(source_id),
                work_run_id=str(run_id),
                staged_path=staged_path,
            )
        except Exception as exc:
            error = str(exc)[:4000]
            await self.repository.fail_ingestion_submission(
                tenant_id, source_id, run_id, error
            )
            self._publish_ingestion_event(
                tenant_id, source_id, run_id, "failed", error=error
            )
            raise TenantKnowledgeUnavailableError(
                "Document ingestion retry could not be queued."
            ) from exc
        try:
            run = await self.repository.set_ingestion_external_run(
                tenant_id, run_id, dagster_run_id
            )
        except Exception:
            logger.exception(
                "Dagster retry run %s was queued but its ID could not be "
                "persisted for knowledge work run %s",
                dagster_run_id,
                run_id,
            )
            run = {**_row_dict(run), "external_run_id": dagster_run_id}
        return {
            "source": {
                **_row_dict(source),
                "status": "pending",
                "chunk_count": 0,
            },
            "work_run": _row_dict(run),
            "dagster_run_id": dagster_run_id,
        }

    async def ingestion_status(
        self, identity: TenantIdentity, source_id: UUID
    ) -> dict[str, Any]:
        if not self._tenant_wide(identity):
            source_record = await self.repository.get_record(
                _tenant(identity), "knowledge-sources", source_id
            )
            if source_record is None:
                raise TenantKnowledgeNotFoundError(
                    "Knowledge source not found."
                )
            await self._require_scoped_access(
                identity, "knowledge-sources", "view", source_record
            )
        result = await self.repository.ingestion_status(
            _tenant(identity), source_id
        )
        if result is None:
            raise TenantKnowledgeNotFoundError("Knowledge source not found.")
        work_run = result.get("work_run") or {}
        external_run_id = work_run.get("external_run_id")
        if (
            result["status"] in {"pending", "processing"}
            and work_run.get("id")
            and external_run_id
        ):
            try:
                dagster_status = await asyncio.to_thread(
                    get_knowledge_ingestion_dagster_status,
                    str(external_run_id),
                )
                if dagster_status in {"SUCCESS", "FAILURE", "CANCELED"}:
                    await self.repository.reconcile_ingestion_terminal_status(
                        _tenant(identity),
                        source_id,
                        cast(UUID, work_run["id"]),
                        dagster_status,
                    )
                    reconciled = await self.repository.ingestion_status(
                        _tenant(identity), source_id
                    )
                    if reconciled is not None:
                        result = reconciled
            except Exception:
                logger.exception(
                    "Unable to reconcile knowledge ingestion status "
                    "for source %s",
                    source_id,
                )
        return result

    @staticmethod
    def _publish_ingestion_event(
        tenant_id: str,
        source_id: UUID,
        work_run_id: UUID,
        status: str,
        *,
        dagster_run_id: str | None = None,
        error: str | None = None,
    ) -> None:
        try:
            publish_knowledge_ingestion_event(
                tenant_id=tenant_id,
                source_id=str(source_id),
                work_run_id=str(work_run_id),
                status=status,
                dagster_run_id=dagster_run_id,
                error=error,
            )
        except Exception:
            logger.exception(
                "Unable to publish knowledge ingestion %s event for %s",
                status,
                source_id,
            )

    @staticmethod
    def _governance_dimensions(
        rows,
    ) -> tuple[dict[str, int], dict[str, int], dict[str, int]]:
        dimensions = {"approval": {}, "ingestion": {}, "visibility": {}}
        for row in rows:
            for column, target in (
                ("approval_status", "approval"),
                ("status", "ingestion"),
                ("visibility_scope", "visibility"),
            ):
                if row[column] is not None:
                    dimensions[target][row[column]] = int(row["count"])
                    break
        return (
            dimensions["approval"],
            dimensions["ingestion"],
            dimensions["visibility"],
        )

    @staticmethod
    def _next_source_state(
        identity: TenantIdentity,
        current: Mapping[str, Any],
        action: GovernanceAction,
        visibility_scope: str | None,
    ) -> dict[str, Any]:
        transitions = {
            GovernanceAction.SUBMIT_REVIEW: ({"draft", "rejected"}, "pending_review"),
            GovernanceAction.APPROVE: ({"pending_review"}, "approved"),
            GovernanceAction.REJECT: ({"pending_review"}, "rejected"),
            GovernanceAction.WITHDRAW: (
                {"draft", "pending_review", "approved"}, "withdrawn"
            ),
            GovernanceAction.EXPIRE: ({"approved"}, "expired"),
        }
        now = datetime.now(timezone.utc)
        approval_status = current["approval_status"]
        visibility = current["visibility_scope"]
        approved_by = current["approved_by"]
        approved_at = current["approved_at"]

        if action == GovernanceAction.SET_VISIBILITY:
            if visibility_scope is None:
                raise TenantKnowledgeValidationError(
                    "A visibility scope is required."
                )
            if approval_status != "approved" and visibility_scope != "internal":
                raise TenantKnowledgeValidationError(
                    "Only approved sources can use partner or public visibility."
                )
            visibility = visibility_scope
        else:
            allowed_states, target = transitions[action]
            if approval_status not in allowed_states:
                raise TenantKnowledgeConflictError(
                    f"Cannot {action.value} a source in '{approval_status}' state."
                )
            if (
                action in {GovernanceAction.APPROVE, GovernanceAction.REJECT}
                and not any(
                    normalize_executive_role(role) in KNOWLEDGE_APPROVER_ROLES
                    for role in identity.roles
                )
            ):
                raise TenantKnowledgeValidationError(
                    "Only an authorized knowledge approver can approve or reject sources."
                )
            approval_status = target
            if target == "approved":
                approved_by = identity.subject
                approved_at = now
            elif target != "expired":
                approved_by = None
                approved_at = None
            if target in {"rejected", "withdrawn", "expired"}:
                visibility = "internal"

        return {
            "approval_status": approval_status,
            "visibility_scope": visibility,
            "approved_by": approved_by,
            "approved_at": approved_at,
            "updated_at": now,
        }


ENTERPRISE_SEARCH_STOP_WORDS = {
    "about", "all", "and", "are", "can", "could", "current", "deal", "deals",
    "give", "how", "in", "into", "inventory", "is", "latest", "me", "of",
    "on", "our", "please", "project", "projects", "show", "summary", "the",
    "using", "what", "which", "with", "bao", "các", "cho", "của", "đầu",
    "gì", "hiện", "là", "tôi", "toàn", "và", "về", "xin",
}

class EnterpriseChatService:
    """Ground executive chat in tenant-scoped structured and vector evidence."""
    QUESTION_CATALOG = EXECUTIVE_QUESTION_CATALOG
    ROLE_QUESTION_PRIORITIES = EXECUTIVE_ROLE_QUESTION_PRIORITIES
    ANALYTICS_ENTITY_VIEWS = {
        "legal_entities": "legal-entities",
        "real_estate_projects": "projects",
        "real_estate_units": "units",
        "investment_opportunities": "opportunities",
        "investment_scenarios": "opportunities",
        "business_metric_values": "metrics",
        "customer_profile": "customer-profiles",
        "sales_leads": "customer-profiles",
        "customer_survey_responses": "surveys",
    }
    OVERVIEW_COUNT_VIEWS = {
        "legal_entities": "legal-entities",
        "projects": "projects",
        "units": "units",
        "active_units": "units",
        "investment_opportunities": "opportunities",
        "knowledge_sources": "knowledge-sources",
        "knowledge_chunks": "knowledge-sources",
        "customer_profiles": "customer-profiles",
        "surveys": "surveys",
    }
    DATA_SOURCE_CATALOG: dict[EnterpriseDataSourceId, dict[str, Any]] = {
        "projects": {
            "name": "Projects & Inventory",
            "name_vi": "Dự án & Quỹ hàng",
            "description": "Project records, lifecycle, performance and inventory",
            "description_vi": "Hồ sơ dự án, vòng đời, hiệu suất và quỹ hàng",
            "view": "projects",
            "icon": "bi-buildings",
            "entities": ("real_estate_projects",),
            "resources": ("projects",),
        },
        "units": {
            "name": "Unit inventory",
            "name_vi": "Quỹ căn",
            "description": "Available, held, reserved and sold units",
            "description_vi": "Căn đang mở bán, giữ chỗ, đặt cọc và đã bán",
            "view": "units",
            "icon": "bi-houses",
            "entities": ("real_estate_units",),
            "resources": ("units",),
        },
        "investment_deals": {
            "name": "Land & Investment Deals",
            "name_vi": "Đất đai & Giao dịch đầu tư",
            "description": "Land opportunities, scenarios and deal pipeline",
            "description_vi": "Cơ hội quỹ đất, kịch bản và quy trình giao dịch",
            "view": "opportunities",
            "icon": "bi-bullseye",
            "entities": ("investment_opportunities", "investment_scenarios"),
            "resources": ("opportunities",),
        },
        "business_kpis": {
            "name": "Business KPIs",
            "name_vi": "KPI kinh doanh",
            "description": "Targets, actuals, trends and operating metrics",
            "description_vi": "Mục tiêu, thực tế, xu hướng và chỉ số vận hành",
            "view": "metrics",
            "icon": "bi-graph-up-arrow",
            "entities": ("business_metric_values",),
            "resources": ("metrics",),
        },
        "customer_profile": {
            "name": "Customer Profile",
            "name_vi": "Hồ sơ khách hàng",
            "description": "Customer, lead and partner profile analytics",
            "description_vi": "Phân tích hồ sơ khách hàng, lead và đối tác",
            "view": "customer-profiles",
            "icon": "bi-people",
            "entities": ("customer_profile", "sales_leads"),
            "resources": (),
        },
        "surveys": {
            "name": "Surveys",
            "name_vi": "Khảo sát",
            "description": "Survey responses, completion and feedback",
            "description_vi": "Phản hồi, tỷ lệ hoàn thành và góp ý khảo sát",
            "view": "surveys",
            "icon": "bi-ui-checks-grid",
            "entities": ("customer_survey_responses",),
            "resources": (),
        },
    }

    def __init__(
        self,
        repository: TenantKnowledgeRepository | None = None,
        embedding_model: Any | None = None,
        ai_client: AIClient | None = None,
        cache: EnterpriseChatCache | None = None,
        data_query: EnterpriseDataQuery | None = None,
        entity_resolver: EnterpriseEntityResolver | None = None,
    ):
        self.repository = repository or TenantKnowledgeRepository()
        self.embedding_model = embedding_model
        self.ai_client = ai_client
        self.cache = cache or EnterpriseChatCache()
        self.data_query = data_query or EnterpriseDataQuery()
        self.entity_resolver = entity_resolver or EnterpriseEntityResolver(
            self.repository
        )
        self.access_policy = ScopedAccessPolicy(self.repository)

    async def _has_unrestricted_tenant_grant(
        self,
        identity: TenantIdentity,
    ) -> bool:
        if identity_has_tenant_wide_scope(identity):
            return True
        # A record grant can authorize rows, but only a tenant grant may
        # authorize aggregates that cannot be filtered after execution.
        for grant in await self.access_policy.grants(identity):
            if (
                grant.resource_type == "tenant"
                and not any((
                    grant.resource_id,
                    grant.resource_key,
                    grant.legal_entity_code,
                    grant.project_id,
                ))
                and bool(
                    set(grant.permissions).intersection({"view", "read"})
                )
            ):
                return True
        return False

    @staticmethod
    def _profile_prompt_summary(
        profiles: Mapping[str, Any],
    ) -> dict[str, Any]:
        items = profiles.get("items")
        rows = items if isinstance(items, list) else []
        data_scope = str(profiles.get("data_scope") or "authorized_records")
        counts_complete = data_scope == "tenant"
        kind_counts = {
            str(kind): int(count)
            for kind, count in (profiles.get("kind_counts") or {}).items()
            if isinstance(count, int)
        }
        status_counts = {
            str(status): int(count)
            for status, count in (profiles.get("status_counts") or {}).items()
            if isinstance(count, int)
        }
        if not kind_counts:
            for row in rows:
                if isinstance(row, Mapping) and row.get("profile_kind"):
                    kind = str(row["profile_kind"])
                    kind_counts[kind] = kind_counts.get(kind, 0) + 1
        if not status_counts:
            for row in rows:
                if isinstance(row, Mapping) and row.get("profile_status"):
                    status = str(row["profile_status"])
                    status_counts[status] = status_counts.get(status, 0) + 1
        project_counts: dict[str, int] = {}
        activity_values = []
        for row in rows:
            if not isinstance(row, Mapping):
                continue
            project_name = row.get("project_name")
            if project_name:
                name = str(project_name)
                project_counts[name] = project_counts.get(name, 0) + 1
            activity = row.get("last_activity_at") or row.get("updated_at")
            if activity is not None:
                activity_values.append(activity)
        return {
            "total": (
                int(profiles.get("total") or 0)
                if counts_complete
                else None
            ),
            "authorized_record_count": len(rows),
            "kind_counts": kind_counts,
            "status_counts": status_counts,
            "sample_size": len(rows),
            "project_counts": project_counts,
            "latest_activity_at": max(activity_values) if activity_values else None,
            "counts_complete": counts_complete,
            "data_scope": data_scope,
        }

    async def answer(
        self,
        identity: TenantIdentity,
        question: str,
        language: str,
        agent_type: EnterpriseAgentType | Literal["auto"] = "auto",
        executive_role: ExecutiveRole | None = None,
        source_ids: Sequence[UUID] = (),
        question_id: str | None = None,
        data_source_ids: Sequence[EnterpriseDataSourceId] = (),
    ) -> EnterpriseChatResponse:
        tenant_id = _tenant(identity)
        clean_question = question.strip()
        if not clean_question:
            raise TenantKnowledgeValidationError("A question is required.")
        available_roles = {
            role
            for identity_role in identity.roles
            if (role := normalize_executive_role(identity_role)) is not None
        }
        if not available_roles:
            raise TenantKnowledgeValidationError(
                "An executive role is required for enterprise chat."
            )
        requested_role = (
            normalize_executive_role(executive_role)
            if executive_role
            else None
        )
        if executive_role and requested_role is None:
            raise TenantKnowledgeValidationError(
                "The requested executive role is not valid."
            )
        if requested_role and requested_role not in available_roles:
            raise TenantKnowledgeValidationError(
                "The requested executive role is not available to this user."
            )
        active_role: ExecutiveRole | None = requested_role
        if active_role is None:
            active_role = cast(
                ExecutiveRole,
                next(
                    role for role in (
                        "CEO / Executive",
                        "Business Director",
                        "Sales",
                        "PR, Branding & Marketing",
                        "HR",
                        "IT & Security",
                        "Finance",
                        "Accounting",
                        "Legal & Compliance",
                        "Office Administration",
                        "Business Partner",
                        "Super Admin",
                    )
                    if role in available_roles
                ),
            )
        # Collapse multi-role principals to the explicitly active role so cache,
        # permissions, grants, and retrieved facts describe the same authority.
        active_permissions = (
            default_executive_permissions(active_role)
            if len(available_roles) > 1
            else identity.permissions
        )
        active_identity = identity.model_copy(update={
            "roles": [active_role],
            "permissions": active_permissions,
        })
        selected_agent = self._resolve_agent_type(clean_question, agent_type)
        if question_id:
            question_domain = self._question_domain(question_id)
            if question_domain is None:
                raise TenantKnowledgeValidationError(
                    "The executive question is not available."
                )
            if question_domain != selected_agent:
                raise TenantKnowledgeValidationError(
                    "The executive question does not belong to the "
                    "selected specialist agent."
                )
        selected_source_ids = sorted({
            str(source_id) for source_id in source_ids
        })
        selected_data_source_ids = sorted(set(data_source_ids))
        authorized_data_source_ids = {
            source_id
            for source_id, source in self.DATA_SOURCE_CATALOG.items()
            if identity_can_access(active_identity, source["view"])
        }
        if (
            set(selected_data_source_ids)
            - authorized_data_source_ids
        ):
            raise TenantKnowledgePermissionError(
                "One or more selected data sources are outside "
                "the authenticated scope."
            )
        scoped = bool(selected_source_ids or selected_data_source_ids)
        document_only = (
            bool(selected_source_ids)
            and not selected_data_source_ids
            and question_id is None
        )
        if not identity_can_access(
            active_identity, ENTERPRISE_AGENT_CONFIG[selected_agent]["view"]
        ):
            raise TenantKnowledgeValidationError(
                f"The {active_role} role cannot access this executive question."
            )
        normalized_question = " ".join(clean_question.split()).casefold()
        cache_payload = {
            "question": normalized_question,
            "language": language,
            "agent_type": selected_agent,
            "subject": identity.subject,
            "source_ids": selected_source_ids,
            "data_source_ids": selected_data_source_ids,
            "question_id": question_id,
            "roles": [active_role] if active_role else sorted(identity.roles),
            "permissions": active_identity.permissions,
        }
        tenant_scoped = await self._has_unrestricted_tenant_grant(active_identity)
        if not tenant_scoped:
            grants = await self.access_policy.grants(active_identity)
            cache_payload["scoped_grants"] = [
                {
                    "id": str(grant.id),
                    "resource_type": grant.resource_type,
                    "resource_id": (
                        str(grant.resource_id) if grant.resource_id else None
                    ),
                    "resource_key": grant.resource_key,
                    "legal_entity_code": grant.legal_entity_code,
                    "project_id": (
                        str(grant.project_id) if grant.project_id else None
                    ),
                    "permissions": sorted(grant.permissions),
                }
                for grant in grants
            ]
        try:
            cached = await self.cache.get(tenant_id, cache_payload)
        except (RedisError, ValueError, json.JSONDecodeError) as exc:
            logger.warning(
                "Enterprise chat cache lookup failed for tenant %s: %s",
                tenant_id,
                exc,
            )
        else:
            if cached is not None:
                try:
                    response = EnterpriseChatResponse.model_validate(cached)
                    if question_id:
                        await self.record_question_use(
                            active_identity, active_role, question_id
                        )
                    return response
                except ValueError:
                    logger.warning(
                        "Invalid enterprise chat cache entry for tenant %s; "
                        "processing a fresh response.",
                        tenant_id,
                    )
        terms = self._search_terms(clean_question)
        entity_detail_requested = self._is_entity_detail_question(clean_question)
        entity_resolution = EntityResolutionResult(
            original_question=clean_question,
            optimized_question=clean_question,
        )
        related_source_ids: list[str] = []
        try:
            scope_resources = (
                tuple(
                    resource
                    for resource in ENTERPRISE_AGENT_CONFIG[selected_agent]["resources"]
                    if any(
                        resource in self.DATA_SOURCE_CATALOG[source_id]["resources"]
                        for source_id in selected_data_source_ids
                    )
                )
                if scoped
                else ENTERPRISE_AGENT_CONFIG[selected_agent]["resources"]
            )
            if not document_only:
                allowed_resources = {
                    resource
                    for resource in scope_resources
                    if identity_can_access(active_identity, resource)
                }
                entity_resolution = await self.entity_resolver.resolve(
                    tenant_id,
                    clean_question,
                    scope_resources,
                    allowed_resources,
                    include_knowledge_sources=(
                        not scoped
                        and identity_can_access(
                            active_identity, "knowledge-sources"
                        )
                    ),
                )
                if (
                    not scoped
                    and identity_can_access(active_identity, "knowledge-sources")
                ):
                    related_source_ids = entity_resolution.knowledge_source_ids
            entity_resolution = await self._filter_entity_resolution(
                active_identity, entity_resolution
            )
            related_source_ids = entity_resolution.knowledge_source_ids
            if selected_source_ids:
                selected_source_ids = await self._authorized_source_ids(
                    active_identity, selected_source_ids
                )
            if (
                len(selected_source_ids)
                != len(cache_payload["source_ids"])
            ):
                raise TenantKnowledgePermissionError(
                    "One or more selected knowledge sources are outside "
                    "the authenticated scope."
                )
            scoped_source_ids: Sequence[str] = (
                selected_source_ids
                or related_source_ids
                or (
                    []
                    if tenant_scoped
                    else ("00000000-0000-0000-0000-000000000000",)
                )
            )
            retrieval_query = (
                self._retrieval_query(clean_question)
                if document_only
                else entity_resolution.optimized_question
            )
            chunks = []
            if not scoped or selected_source_ids:
                embedding_model = self.embedding_model or get_embedding_model()
                embedding = await asyncio.to_thread(
                    embedding_model.encode,
                    retrieval_query,
                    normalize_embeddings=True,
                )
                if (
                    getattr(
                        embedding_model, "dimensions", DEFAULT_EMBED_DIM
                    )
                    != DEFAULT_EMBED_DIM
                ):
                    raise TenantKnowledgeUnavailableError(
                        f"Knowledge embeddings must use {DEFAULT_EMBED_DIM} dimensions."
                    )
                embedding_values = validate_embedding(
                    embedding, DEFAULT_EMBED_DIM
                )
                chunks = await self.repository.retrieve_enterprise_chunks(
                    tenant_id,
                    embedding_values,
                    retrieval_query,
                    source_ids=scoped_source_ids,
                )
            agent_data: dict[str, Any] = {}
            if not document_only:
                agent_data = await self._load_agent_data(
                    active_identity,
                    selected_agent,
                    terms,
                    question_id,
                    entity_resolution=entity_resolution,
                    selected_data_source_ids=selected_data_source_ids,
                )
        except TenantKnowledgePermissionError:
            raise
        except Exception as exc:
            logger.exception(
                "Enterprise knowledge retrieval failed for tenant %s.", tenant_id
            )
            raise TenantKnowledgeUnavailableError(
                "Enterprise knowledge is temporarily unavailable."
            ) from exc

        entity_detail_question = bool(
            entity_detail_requested
            and question_id is None
            and entity_resolution.primary_entity is not None
        )

        primary_record_groups: Sequence[
            tuple[str, Sequence[dict[str, Any]]]
        ] = ()
        if (
            entity_detail_question
            and entity_resolution.primary_entity is not None
        ):
            primary_record_groups = self._primary_record_groups(
                agent_data["resources"],
                agent_data["record_groups"],
                entity_resolution,
            )

        facts, evidence = self._build_evidence(
            (
                None
                if document_only or entity_detail_question
                else agent_data["overview"].counts
            ),
            (
                ()
                if document_only
                else primary_record_groups
                if entity_detail_question
                else zip(
                    agent_data.get(
                        "resources",
                        ENTERPRISE_AGENT_CONFIG[selected_agent]["resources"],
                    ),
                    agent_data["record_groups"],
                )
            ),
            chunks,
            executive_brief=(
                (None, [])
                if entity_detail_question or document_only
                else agent_data.get("executive_brief", (None, []))
            ),
            investment_pipeline=(
                []
                if entity_detail_question
                else agent_data.get("investment_pipeline", [])
            ),
            project_performance=(
                []
                if entity_detail_question
                else agent_data.get("project_performance", [])
            ),
            metric_values=(
                [] if entity_detail_question else agent_data.get("metric_values", [])
            ),
            profiles=(
                None if entity_detail_question else agent_data.get("profiles")
            ),
            surveys=(
                None if entity_detail_question else agent_data.get("surveys")
            ),
            analytics=(
                [] if entity_detail_question else agent_data.get("analytics", [])
            ),
        )
        if scoped and not facts:
            answer = (
                "Các nguồn kiến thức đã chọn không có nội dung có thể truy xuất "
                "cho câu hỏi này."
                if language == "vi"
                else "The selected knowledge sources contain no searchable "
                "content for this question."
            )
            response = await self._cache_response(
                tenant_id,
                cache_payload,
                EnterpriseChatResponse(
                    tenant_id=tenant_id,
                    question=clean_question,
                    agent_type=selected_agent,
                    answer=answer,
                    evidence=[],
                    entity_resolution=self._entity_resolution_summary(
                        entity_resolution
                    ),
                    generated_at=datetime.now(timezone.utc),
                ),
            )
            return response

        deterministic_answer = (
            None
            if entity_detail_question
            else self._deterministic_analytics_answer(
                selected_agent,
                clean_question,
                language,
                facts,
            )
        )
        if deterministic_answer is not None:
            response = await self._cache_response(
                tenant_id,
                cache_payload,
                EnterpriseChatResponse(
                    tenant_id=tenant_id,
                    question=clean_question,
                    agent_type=selected_agent,
                    answer=deterministic_answer,
                    evidence=evidence,
                    entity_resolution=self._entity_resolution_summary(
                        entity_resolution
                    ),
                    generated_at=datetime.now(timezone.utc),
                ),
            )
            if question_id:
                await self.record_question_use(
                    active_identity, active_role, question_id
                )
            return response

        prompt = self._build_prompt(
            active_identity,
            clean_question,
            language,
            selected_agent,
            facts,
            active_role,
            entity_resolution,
        )
        system_instruction = (
            ENTERPRISE_CHAT_SYSTEM_INSTRUCTION
            + (
                "\n\n" + ENTERPRISE_DOCUMENT_CHAT_INSTRUCTION
                if document_only
                else "\n\n"
                + ENTERPRISE_AGENT_CONFIG[selected_agent]["instructions"]
            )
        )
        try:
            client = self.ai_client or self._client()
            method = client.generate_content
            generation_kwargs = {
                "temperature": 0.2,
                "max_output_tokens": 3200,
                "on_error": "",
                "system_instruction": system_instruction,
            }
            generated = (
                await method(prompt, **generation_kwargs)
                if asyncio.iscoroutinefunction(method)
                else await asyncio.to_thread(method, prompt, **generation_kwargs)
            )
            answer = str(generated or "").strip()
            if (
                self._looks_incomplete(answer)
                or (evidence and not self._cites_evidence(answer, evidence))
            ):
                recovery_prompt = (
                    prompt
                    + "\n\nRegenerate a complete, concise answer. Every substantive "
                    "claim must cite a supplied evidence reference, such as [E1]. "
                    "Use no unsupported facts, and do not end mid-record or "
                    "mid-sentence."
                )
                recovery_kwargs = {
                    **generation_kwargs,
                    "max_output_tokens": 1600,
                }
                generated = (
                    await method(recovery_prompt, **recovery_kwargs)
                    if asyncio.iscoroutinefunction(method)
                    else await asyncio.to_thread(
                        method, recovery_prompt, **recovery_kwargs
                    )
                )
        except Exception as exc:
            logger.exception(
                "Enterprise answer generation failed for tenant %s.", tenant_id
            )
            raise TenantKnowledgeUnavailableError(
                "Enterprise AI is temporarily unavailable."
            ) from exc
        answer = str(generated or "").strip()
        if not answer or self._looks_incomplete(answer):
            raise TenantKnowledgeUnavailableError(
                "Enterprise AI did not produce a complete answer."
            )
        if evidence and not self._cites_evidence(answer, evidence):
            raise TenantKnowledgeUnavailableError(
                "Enterprise AI did not ground its answer in the supplied evidence."
            )
        response = EnterpriseChatResponse(
            tenant_id=tenant_id,
            question=clean_question,
            agent_type=selected_agent,
            answer=answer,
            evidence=evidence,
            entity_resolution=self._entity_resolution_summary(
                entity_resolution
            ),
            generated_at=datetime.now(timezone.utc),
        )
        persisted = await self._cache_response(
            tenant_id,
            cache_payload,
            response,
        )
        if question_id:
            await self.record_question_use(
                active_identity, active_role, question_id
            )
        return persisted

    async def public_document_answer(
        self,
        tenant_id: str,
        public_slug: str,
        question: str,
        language: str,
    ) -> PublicKnowledgeChatResponse:
        clean_question = question.strip()
        if not clean_question:
            raise TenantKnowledgeValidationError("A question is required.")
        try:
            source = await self.repository.get_public_knowledge_source(
                tenant_id, public_slug
            )
            if source is None:
                raise TenantKnowledgeNotFoundError(
                    "Public knowledge source not found."
                )
            embedding_model = self.embedding_model or get_embedding_model()
            embedding = await asyncio.to_thread(
                embedding_model.encode,
                self._retrieval_query(clean_question),
                normalize_embeddings=True,
            )
            embedding_values = validate_embedding(embedding, DEFAULT_EMBED_DIM)
            chunks = await self.repository.retrieve_public_knowledge_chunks(
                tenant_id,
                source["id"],
                embedding_values,
                clean_question,
            )
        except TenantKnowledgeError:
            raise
        except Exception as exc:
            logger.exception(
                "Public knowledge retrieval failed for tenant %s.", tenant_id
            )
            raise TenantKnowledgeUnavailableError(
                "Public document knowledge is temporarily unavailable."
            ) from exc
        facts, evidence = self._build_evidence(
            None,
            (),
            chunks,
            executive_brief=(None, []),
            investment_pipeline=[],
            project_performance=[],
            metric_values=[],
        )
        if not facts:
            return PublicKnowledgeChatResponse(
                source_id=source["id"],
                source_name=source["name"],
                question=clean_question,
                answer=(
                    "Tài liệu không có nội dung phù hợp với câu hỏi này."
                    if language == "vi"
                    else "The document has no relevant content for this question."
                ),
                evidence=[],
                generated_at=datetime.now(timezone.utc),
            )
        prompt = (
            f"Language: {language}\n"
            f"Question: {clean_question}\n\n"
            "Answer only from the supplied document evidence. "
            "Cite every substantive claim with its reference such as [E1]. "
            "If the document does not support an answer, say so clearly. "
            "Be concise and helpful.\n\n"
            f"Evidence:\n{json.dumps(facts, ensure_ascii=False, indent=2, default=str)}"
        )
        try:
            client = self.ai_client or self._client()
            generated = await asyncio.to_thread(
                client.generate_content,
                prompt,
                temperature=0.2,
                max_output_tokens=1800,
                system_instruction=ENTERPRISE_DOCUMENT_CHAT_INSTRUCTION,
                on_error="",
            )
            answer = str(generated or "").strip()
            if not answer or not self._cites_evidence(answer, evidence):
                answer = self._fallback_document_answer(facts, language)
        except Exception as exc:
            logger.exception(
                "Public document answer generation failed for tenant %s.", tenant_id
            )
            raise TenantKnowledgeUnavailableError(
                "Public document chat is temporarily unavailable."
            ) from exc
        return PublicKnowledgeChatResponse(
            source_id=source["id"],
            source_name=source["name"],
            question=clean_question,
            answer=answer,
            evidence=evidence,
            generated_at=datetime.now(timezone.utc),
        )

    @staticmethod
    def _fallback_document_answer(
        facts: list[dict[str, Any]], language: str
    ) -> str:
        snippets = [
            f"{item['reference']}: {str(item.get('content') or '').strip()[:700]}"
            for item in facts[:3]
        ]
        prefix = (
            "Nội dung liên quan nhất trong tài liệu:\n"
            if language == "vi"
            else "The most relevant document content is:\n"
        )
        return prefix + "\n\n".join(snippets)

    @staticmethod
    def _deterministic_analytics_answer(
        agent_type: EnterpriseAgentType,
        question: str,
        language: str,
        facts: list[dict[str, Any]],
    ) -> str | None:
        if agent_type != "profiles":
            return None
        normalized = question.casefold()
        count_terms = (
            "how many", "count", "volume", "summarize profile",
            "số lượng", "tóm tắt", "bao nhiêu",
        )
        if not any(term in normalized for term in count_terms):
            return None
        report_fact = next(
            (
                fact for fact in facts
                if fact.get("resource") == "customer_profile"
                and isinstance(fact.get("content"), dict)
                and fact["content"].get("rows") is not None
            ),
            None,
        )
        if report_fact is None:
            return None
        rows = report_fact["content"]["rows"]
        required = {"customer", "lead", "partner", "employee", "anonymous"}
        by_kind = {
            str(row.get("segment")): int(row.get("record_count") or 0)
            for row in rows
            if isinstance(row, dict) and row.get("segment") is not None
        }
        if not required.issubset(by_kind):
            return None
        labels = (
            {
                "customer": "Khách hàng",
                "lead": "Lead",
                "partner": "Đối tác",
                "employee": "Nhân viên",
                "anonymous": "Khách ẩn danh",
            }
            if language == "vi"
            else {
                "customer": "Customers",
                "lead": "Leads",
                "partner": "Partners",
                "employee": "Employees",
                "anonymous": "Anonymous visitors",
            }
        )
        order = ("customer", "lead", "partner", "employee", "anonymous")
        reference = report_fact["reference"]
        total = sum(by_kind[kind] for kind in order)
        heading = "Tổng số hồ sơ theo loại" if language == "vi" else "Profile totals by type"
        total_label = "Tổng cộng" if language == "vi" else "Total"
        lines = [
            f"### {heading}",
            "",
            *[
                f"- **{labels[kind]}:** {by_kind[kind]:,}"
                for kind in order
            ],
            f"- **{total_label}:** {total:,}",
            "",
            f"Dữ liệu từ báo cáo tổng hợp hồ sơ {reference}."
            if language == "vi"
            else f"Counts come from the profile aggregate report {reference}.",
        ]
        return "\n".join(lines)

    async def _cache_response(
        self,
        tenant_id: str,
        cache_payload: dict[str, Any],
        response: EnterpriseChatResponse,
    ) -> EnterpriseChatResponse:
        try:
            await self.cache.set(
                tenant_id,
                cache_payload,
                response.model_dump(mode="json"),
            )
        except (RedisError, ValueError) as exc:
            logger.warning(
                "Enterprise chat cache write failed for tenant %s: %s",
                tenant_id,
                exc,
            )
        return response

    async def question_catalog(
        self, identity: TenantIdentity, role: ExecutiveRole
    ) -> dict[str, Any]:
        role_priorities = self.ROLE_QUESTION_PRIORITIES
        unknown_domains = {
            group["domain"] for group in self.QUESTION_CATALOG
        } - set(ENTERPRISE_AGENT_CONFIG)
        if unknown_domains:
            raise TenantKnowledgeValidationError(
                "Executive question catalog references unknown agents: "
                f"{sorted(unknown_domains)}."
            )
        tenant_wide = await self._has_unrestricted_tenant_grant(identity)
        domains = {
            group["domain"]: group
            for group in self.QUESTION_CATALOG
            if identity_can_access(
                identity, ENTERPRISE_AGENT_CONFIG[group["domain"]]["view"]
            )
        }
        ordered = [
            domains.pop(domain)
            for domain in role_priorities[role]
            if domain in domains
        ] + list(domains.values())
        preferences = await self.cache.get_preferences(
            _tenant(identity), identity.subject, role
        )
        history = preferences.get("history", [])
        if not isinstance(history, list):
            history = []
        usage = {
            str(item.get("question_id")): int(item.get("use_count") or 0)
            for item in history
            if isinstance(item, dict) and item.get("question_id")
        }
        for index, original in enumerate(ordered):
            group = dict(original)
            group["priority"] = index + 1
            config = ENTERPRISE_AGENT_CONFIG[group["domain"]]
            group["permission"] = {
                "view": config["view"],
                "granted": identity_can_access(identity, config["view"]),
                "scope": "tenant" if tenant_wide else "scoped",
                "resources": [
                    resource
                    for resource in config["resources"]
                    if identity_can_access(identity, resource)
                ],
            }
            group["questions"] = [
                {
                    "id": question_id,
                    "text": text_en,
                    "text_vi": text_vi,
                    "use_count": usage.get(question_id, 0),
                }
                for question_id, text_en, text_vi in original["questions"]
            ]
            ordered[index] = group
        visible_question_ids = {
            question["id"]
            for group in ordered
            for question in group["questions"]
        }
        visible_domains = {group["domain"] for group in ordered}
        preferences = ExecutiveQuestionPreferences.model_validate({
            "pinned_ids": [
                question_id
                for question_id in preferences.get("pinned_ids", [])
                if question_id in visible_question_ids
            ],
            "expanded_domains": [
                domain
                for domain in preferences.get("expanded_domains", [])
                if domain in visible_domains
            ],
        }).model_dump()
        return {
            "role": role,
            "domains": ordered,
            "preferences": preferences,
        }

    async def save_question_preferences(
        self,
        identity: TenantIdentity,
        role: ExecutiveRole,
        preferences: ExecutiveQuestionPreferences,
    ) -> dict[str, Any]:
        allowed_groups = [
            group
            for group in self.QUESTION_CATALOG
            if identity_can_access(
                identity, ENTERPRISE_AGENT_CONFIG[group["domain"]]["view"]
            )
        ]
        valid_ids = {
            question[0]
            for group in allowed_groups
            for question in group["questions"]
        }
        valid_domains = {group["domain"] for group in allowed_groups}
        if (
            set(preferences.pinned_ids) - valid_ids
            or set(preferences.expanded_domains) - valid_domains
        ):
            raise TenantKnowledgeValidationError(
                "The executive question preference is outside this role's permissions."
            )
        current = await self.cache.get_preferences(
            _tenant(identity), identity.subject, role
        )
        stored = {**current, **preferences.model_dump()}
        await self.cache.set_preferences(
            _tenant(identity), identity.subject, role, stored
        )
        return preferences.model_dump()

    async def record_question_use(
        self,
        identity: TenantIdentity,
        role: ExecutiveRole,
        question_id: str,
    ) -> None:
        valid_ids = {
            question[0]
            for group in self.QUESTION_CATALOG
            for question in group["questions"]
        }
        if question_id not in valid_ids:
            return
        try:
            current = await self.cache.get_preferences(
                _tenant(identity), identity.subject, role
            )
            old_history = [
                item for item in current.get("history", [])
                if isinstance(item, dict)
            ]
            existing = next(
                (
                    item for item in old_history
                    if item.get("question_id") == question_id
                ),
                {},
            )
            history = [
                item for item in old_history
                if item.get("question_id") != question_id
            ]
            history.insert(0, {
                "question_id": question_id,
                "use_count": int(existing.get("use_count") or 0) + 1,
                "last_used_at": datetime.now(timezone.utc).isoformat(),
            })
            await self.cache.set_preferences(
                _tenant(identity),
                identity.subject,
                role,
                {**current, "history": history[:50]},
            )
        except (RedisError, ValueError, json.JSONDecodeError):
            logger.warning(
                "Unable to persist executive question usage for %s.",
                identity.subject,
            )

    async def _load_agent_data(
        self,
        identity: TenantIdentity,
        agent_type: EnterpriseAgentType,
        terms: list[str],
        question_id: str | None = None,
        entity_resolution: EntityResolutionResult | None = None,
        selected_data_source_ids: Sequence[EnterpriseDataSourceId] = (),
    ) -> dict[str, Any]:
        tenant_id = _tenant(identity)
        configured_entities = set(
            ENTERPRISE_AGENT_CONFIG[agent_type]["data_entities"]
        )
        selected_entities = set(configured_entities)
        selected_resources = set(
            ENTERPRISE_AGENT_CONFIG[agent_type]["resources"]
        )
        if selected_data_source_ids:
            selected_entities = {
                entity
                for source_id in selected_data_source_ids
                for entity in self.DATA_SOURCE_CATALOG[source_id]["entities"]
            } & configured_entities
            selected_resources = {
                resource
                for source_id in selected_data_source_ids
                for resource in self.DATA_SOURCE_CATALOG[source_id]["resources"]
            } & selected_resources
        resources = tuple(
            resource
            for resource in ENTERPRISE_AGENT_CONFIG[agent_type]["resources"]
            if resource in selected_resources
        )
        limits = {
            "legal-entities": 25,
            "projects": 10,
            "units": 8,
            "opportunities": 8,
            "metrics": 12,
        }
        search_terms = [] if agent_type == "legal_entities" else terms
        resolved_groups = (
            entity_resolution.record_groups
            if entity_resolution is not None
            else {}
        )
        record_tasks = [
            (
                asyncio.sleep(0, result=resolved_groups[resource])
                if resource in resolved_groups
                else self.repository.search_enterprise_records(
                    tenant_id,
                    resource,
                    search_terms,
                    limit=limits.get(resource, 5),
                )
            )
            for resource in resources
        ]
        tasks: list[Any] = [
            self.repository.overview(tenant_id),
            asyncio.gather(*record_tasks),
        ]
        names = ["overview", "record_groups"]
        analytics_queries = ()
        if not (
            entity_resolution
            and entity_resolution.primary_entity
            and entity_resolution.primary_entity.resource == "opportunities"
            and not entity_resolution.ambiguous
        ):
            allowed_entities = [
                entity
                for entity in selected_entities
                if identity_can_access(
                    identity,
                    self.ANALYTICS_ENTITY_VIEWS[entity],
                )
            ]
            requested_analytics = EXECUTIVE_QUESTION_ANALYTICS.get(
                question_id, ()
            )
            allowed_query_keys = [
                query_key
                for query_key in requested_analytics
                if (
                    EnterpriseDataQuery.QUERY_ENTITIES[query_key]
                    in allowed_entities
                )
            ]
            analytics_queries = (
                self.data_query.compile(
                    " ".join(terms),
                    allowed_entities,
                    allowed_query_keys,
                )
                if allowed_entities
                and (
                    not requested_analytics
                    or allowed_query_keys
                )
                else ()
            )
        analytics_runner = getattr(
            self.repository, "enterprise_analytics", None
        )
        if callable(analytics_runner):
            tasks.append(asyncio.gather(*[
                analytics_runner(tenant_id, query)
                for query in analytics_queries
            ]))
            names.append("analytics_queries")
        else:
            analytics_queries = ()
        if not selected_data_source_ids and selected_entities & {
            "real_estate_projects",
            "real_estate_units",
            "investment_opportunities",
            "investment_scenarios",
            "business_metric_values",
        }:
            tasks.append(self.repository.executive_brief(tenant_id))
            names.append("executive_brief")
        if (
            agent_type in {"projects_inventory", "executive_overview", "sales_project_performance"}
            and selected_entities & {"real_estate_projects", "real_estate_units"}
        ):
            tasks.append(self.repository.project_performance(tenant_id))
            names.append("project_performance")
        if (
            agent_type in {"investment_deals", "executive_overview"}
            and selected_entities & {
                "investment_opportunities", "investment_scenarios"
            }
        ):
            tasks.append(self.repository.investment_pipeline(tenant_id))
            names.append("investment_pipeline")
        if (
            agent_type in {
                "business_kpis", "executive_overview",
                "sales_project_performance",
            }
            and "business_metric_values" in selected_entities
        ):
            if "project_performance" not in names and "real_estate_projects" in selected_entities:
                tasks.append(self.repository.project_performance(tenant_id))
                names.append("project_performance")
            tasks.append(self.repository.enterprise_metric_values(tenant_id))
            names.append("metric_values")
        if (
            agent_type in {"profiles", "executive_overview"}
            and selected_entities & {"customer_profile", "sales_leads"}
        ):
            tasks.append(self.repository.customer_profiles(
                tenant_id, page=1, page_size=12, search=None,
                profile_kind=None, profile_status=None,
            ))
            names.append("profiles")
        if (
            agent_type in {"surveys", "executive_overview"}
            and "customer_survey_responses" in selected_entities
        ):
            tasks.append(self.repository.enterprise_survey_summary(tenant_id))
            names.append("surveys")
        values = await asyncio.gather(*tasks)
        loaded = dict(zip(names, values))
        loaded["resources"] = resources
        if selected_data_source_ids and loaded.get("overview"):
            allowed_views = {
                self.DATA_SOURCE_CATALOG[source_id]["view"]
                for source_id in selected_data_source_ids
            }
            for field in tuple(loaded["overview"].counts):
                required_view = self.OVERVIEW_COUNT_VIEWS.get(field)
                if required_view not in allowed_views:
                    loaded["overview"].counts.pop(field, None)
        if entity_resolution and entity_resolution.primary_entity:
            primary = entity_resolution.primary_entity
            if loaded.get("investment_pipeline"):
                loaded["investment_pipeline"] = [
                    row
                    for row in loaded["investment_pipeline"]
                    if (
                        str(row.get("id") or "") == primary.record_id
                        or (
                            primary.code
                            and str(row.get("opportunity_code") or "")
                            == primary.code
                        )
                    )
                ]
            if loaded.get("project_performance"):
                project_ids = {
                    entity.record_id
                    for entity in entity_resolution.entities
                    if entity.resource == "projects"
                }
                if project_ids:
                    loaded["project_performance"] = [
                        row
                        for row in loaded["project_performance"]
                        if str(row.get("id") or "") in project_ids
                    ]
        if "analytics_queries" in loaded:
            loaded["analytics"] = [
                {
                    **report,
                    "rows": self.data_query.sanitize_rows(
                        query, report.get("rows", [])
                    ),
                }
                for query, report in zip(
                    analytics_queries, loaded.pop("analytics_queries")
                )
            ]
        tenant_scoped = await self._has_unrestricted_tenant_grant(identity)
        if not tenant_scoped:
            # Aggregate SQL is safe only when the identity has unrestricted
            # tenant scope; row grants cannot post-filter an aggregate result.
            loaded["analytics"] = []
        if not identity_has_tenant_wide_scope(identity):
            loaded["record_groups"] = [
                await self._filter_chat_records(identity, resource, records)
                for resource, records in zip(
                    resources, loaded.get("record_groups", [])
                )
            ]
            if loaded.get("overview"):
                for field in tuple(loaded["overview"].counts):
                    required_view = self.OVERVIEW_COUNT_VIEWS.get(field)
                    if (
                        required_view is None
                        or not identity_can_access(identity, required_view)
                    ):
                        loaded["overview"].counts.pop(field, None)
            for key, resource in (
                ("investment_pipeline", "opportunities"),
                ("project_performance", "projects"),
            ):
                loaded[key] = await self._filter_chat_records(
                    identity, resource, loaded.get(key, [])
                )
            if loaded.get("executive_brief"):
                brief, actions = loaded["executive_brief"]
                allowed_brief = (
                    brief
                    if brief and await self.access_policy.allows(
                        identity, "executive-brief", "view", brief
                    )
                    else None
                )
                loaded["executive_brief"] = (
                    allowed_brief,
                    await self._filter_chat_records(
                        identity, "projects", actions
                    ),
                )
            loaded["metric_values"] = await self._filter_chat_records(
                identity, "metrics", loaded.get("metric_values", [])
            )
            profiles = loaded.get("profiles")
            if isinstance(profiles, Mapping):
                if not identity_can_access(identity, "customer-profiles"):
                    loaded["profiles"] = None
                elif (
                    tenant_scoped
                    and identity_can_access(identity, "customer-profiles")
                ):
                    loaded["profiles"] = {
                        **profiles,
                        "data_scope": "tenant",
                    }
                else:
                    profile_items = await self._filter_chat_records(
                        identity,
                        "customer-profiles",
                        profiles.get("items", []),
                    )
                    loaded["profiles"] = {
                        **profiles,
                        "items": profile_items,
                        "total": len(profile_items),
                        "has_next": False,
                        "kind_counts": {},
                        "status_counts": {},
                        "data_scope": "authorized_records",
                    }
            else:
                loaded["profiles"] = None
            surveys = loaded.get("surveys")
            if isinstance(surveys, Mapping):
                if not identity_can_access(identity, "surveys"):
                    loaded["surveys"] = None
                elif tenant_scoped and identity_can_access(identity, "surveys"):
                    loaded["surveys"] = surveys
                else:
                    survey_items = await self._filter_chat_records(
                        identity,
                        "surveys",
                        surveys.get("surveys", []),
                    )
                    loaded["surveys"] = {
                        **surveys,
                        "surveys": survey_items,
                        "survey_count": len(survey_items),
                        "response_count": sum(
                            int(item.get("response_count") or 0)
                            for item in survey_items
                        ),
                        "submitted_count": sum(
                            int(item.get("submitted_count") or 0)
                            for item in survey_items
                        ),
                    }
            else:
                loaded["surveys"] = None
        profiles = loaded.get("profiles")
        if isinstance(profiles, Mapping):
            # The model receives aggregate profile metadata, never names,
            # contacts, identifiers, or row samples that require separate UI access.
            loaded["profiles"] = self._profile_prompt_summary({
                **profiles,
                "data_scope": profiles.get(
                    "data_scope",
                    "tenant" if tenant_scoped else "authorized_records",
                ),
            })
        return loaded

    async def _filter_chat_records(
        self,
        identity: TenantIdentity,
        resource: str,
        records: Sequence[Mapping[str, Any]],
    ) -> list[dict[str, Any]]:
        allowed: list[dict[str, Any]] = []
        for record in records:
            if await self.access_policy.allows(
                identity, resource, "view", record
            ):
                allowed.append(dict(record))
        return allowed

    async def _authorized_source_ids(
        self, identity: TenantIdentity, source_ids: Sequence[str]
    ) -> list[str]:
        if identity_has_tenant_wide_scope(identity):
            return list(source_ids)
        allowed: list[str] = []
        for source_id in source_ids:
            record = await self.repository.get_record(
                identity.tenant_id, "knowledge-sources", UUID(source_id)
            )
            if record and await self.access_policy.allows(
                identity, "knowledge-sources", "view", record
            ):
                allowed.append(str(source_id))
        return allowed

    async def _filter_entity_resolution(
        self,
        identity: TenantIdentity,
        result: EntityResolutionResult,
    ) -> EntityResolutionResult:
        if identity_has_tenant_wide_scope(identity):
            return result
        groups: dict[str, list[dict[str, Any]]] = {}
        allowed_records: set[tuple[str, str]] = set()
        for resource, records in result.record_groups.items():
            filtered = await self._filter_chat_records(
                identity, resource, records
            )
            groups[resource] = filtered
            allowed_records.update(
                (resource, str(record.get("id") or record.get("code") or ""))
                for record in filtered
            )
        entities = [
            entity
            for entity in result.entities
            if (entity.resource, entity.record_id) in allowed_records
        ]
        primary = (
            result.primary_entity
            if result.primary_entity
            and (result.primary_entity.resource, result.primary_entity.record_id)
            in allowed_records
            else None
        )
        sources: list[dict[str, Any]] = []
        source_ids: list[str] = []
        for source in result.knowledge_sources:
            source_id = str(source.get("id") or "")
            record = (
                await self.repository.get_record(
                    identity.tenant_id,
                    "knowledge-sources",
                    UUID(source_id),
                )
                if source_id
                else None
            )
            if record and await self.access_policy.allows(
                identity, "knowledge-sources", "view", record
            ):
                sources.append(source)
                source_ids.append(source_id)
        return result.model_copy(update={
            "primary_entity": primary,
            "entities": entities,
            "knowledge_sources": sources,
            "knowledge_source_ids": source_ids,
            "record_groups": groups,
        })

    async def invalidate_tenant(self, tenant_id: str) -> None:
        await self.cache.invalidate_tenant(tenant_id)

    @staticmethod
    def _looks_incomplete(answer: str) -> bool:
        if not answer.strip():
            return False
        final_line = answer.rstrip().splitlines()[-1].strip()
        if final_line.count("**") % 2:
            return True
        if final_line.count("`") % 2:
            return True
        if final_line.count("[") != final_line.count("]"):
            return True
        return bool(
            re.search(r"(?:^|\s)[A-Z][A-Z0-9_./-]*-$", final_line)
            or re.search(r"\b(?:https?://\S+|DEMO-\S*)$", final_line)
        )

    @staticmethod
    def _search_terms(question: str) -> list[str]:
        tokens = re.findall(r"[A-Za-zÀ-ỹ0-9][A-Za-zÀ-ỹ0-9_-]{1,}", question)
        return sorted(
            {
                token.casefold()
                for token in tokens
                if token.casefold() not in ENTERPRISE_SEARCH_STOP_WORDS
            },
            key=lambda item: (-len(item), item),
        )[:8]

    @staticmethod
    def _is_entity_detail_question(question: str) -> bool:
        normalized = " ".join(question.casefold().split())
        detail_patterns = (
            r"\bchi tiết\b",
            r"\bthông tin chi tiết\b",
            r"\bhồ sơ\b",
            r"\bgiới thiệu\b",
            r"\bmô tả\b",
            r"\bdetails?\b",
            r"\bdetailed\b",
            r"\bprofile\b",
            r"\boverview\b",
            r"\btell me about\b",
            r"\binformation about\b",
            r"\bshow me\b",
        )
        return any(re.search(pattern, normalized) for pattern in detail_patterns)

    @staticmethod
    def _primary_record_groups(
        resources: Sequence[str],
        record_groups: Sequence[Sequence[dict[str, Any]]],
        entity_resolution: EntityResolutionResult,
    ) -> list[tuple[str, list[dict[str, Any]]]]:
        primary = entity_resolution.primary_entity
        if primary is None:
            return []
        matches = [
            row
            for resource, records in zip(resources, record_groups)
            if resource == primary.resource
            for row in records
            if str(row.get("id") or row.get("code") or "") == primary.record_id
            or (
                primary.code is not None
                and any(
                    str(row.get(field) or "") == primary.code
                    for field in (
                        "project_code",
                        "unit_code",
                        "opportunity_code",
                        "legal_entity_code",
                        "metric_code",
                    )
                )
            )
        ]
        return [(primary.resource, matches)] if matches else []

    @staticmethod
    def _retrieval_query(question: str) -> str:
        without_output_language = re.sub(
            r"\b(?:(?:in|on|into|using)\s+)?(?:vietnamese|english)\b"
            r"|bằng\s+tiếng\s+việt|sang\s+tiếng\s+việt|tiếng\s+việt",
            "",
            question,
            flags=re.IGNORECASE,
        )
        normalized = " ".join(without_output_language.split())
        return (
            normalized
            if EnterpriseChatService._search_terms(normalized)
            else "document overview main topics and key details"
        )

    @staticmethod
    def _cites_evidence(
        answer: str,
        evidence: Sequence[EnterpriseChatEvidence],
    ) -> bool:
        citations = set(re.findall(r"\[E\d+\]", answer))
        return any(f"[{item.reference}]" in citations for item in evidence)

    @staticmethod
    def _client() -> AIClient:
        return AIClient()

    @staticmethod
    def _resolve_agent_type(
        question: str,
        requested: EnterpriseAgentType | Literal["auto"],
    ) -> EnterpriseAgentType:
        if requested != "auto":
            return requested
        normalized = question.casefold()
        scores = {
            agent_type: sum(
                normalized.count(keyword.casefold())
                for keyword in config["keywords"]
            )
            for agent_type, config in ENTERPRISE_AGENT_CONFIG.items()
        }
        highest = max(scores.values(), default=0)
        if highest == 0:
            return "projects_inventory"
        return cast(EnterpriseAgentType, max(scores, key=lambda item: scores[item]))

    def _question_domain(self, question_id: str) -> EnterpriseAgentType | None:
        for group in self.QUESTION_CATALOG:
            if any(
                candidate_id == question_id
                for candidate_id, _text, _text_vi in group["questions"]
            ):
                domain = group["domain"]
                return cast(EnterpriseAgentType, domain)
        return None

    @staticmethod
    def _build_prompt(
        identity: TenantIdentity,
        question: str,
        language: str,
        agent_type: EnterpriseAgentType,
        facts: list[dict[str, Any]],
        executive_role: ExecutiveRole | None,
        entity_resolution: EntityResolutionResult | None = None,
    ) -> str:
        target_language = "Vietnamese" if language == "vi" else "English"
        authenticated_role = (
            executive_role
            or ", ".join(identity.roles)
            or "authorized executive"
        )
        detail_instruction = ""
        if (
            entity_resolution
            and entity_resolution.primary_entity
            and EnterpriseChatService._is_entity_detail_question(question)
        ):
            primary = entity_resolution.primary_entity
            detail_instruction = f"""
### Entity detail mode
The user is asking for details about one resolved entity:
- resource: {primary.resource}
- record_id: {primary.record_id}
- code: {primary.code or "not available"}
- title: {primary.title}
- location: {primary.location or "not available"}

Return a focused profile for this entity, not a portfolio summary and not a
comparison, unless the question explicitly asks for one. Use this structure:
1. A short identification and current-status paragraph.
2. Key operational facts available in the Internal Facts, grouped into concise
   bullets or a small table.
3. Important dates, approval/verification state, ownership, and evidence-quality
   caveats when available.
4. Linked project, unit, opportunity, source, or business relationship only when
   the relationship is explicitly supported.
5. A final "Missing or needs verification" line for fields the record does not
   establish.

Do not repeat every field verbatim. Do not include unrelated records. Preserve
units, currencies, codes, and dates exactly as provided.
"""
        return f"""
Authenticated executive role: {authenticated_role}
Requested language: {target_language}
Selected specialist agent: {agent_type}

### Entity resolution
{json.dumps(
    entity_resolution.as_prompt_context()
    if entity_resolution
    else {"primary_entity": None, "entities": [], "knowledge_sources": []},
    ensure_ascii=False,
    indent=2,
    default=str,
)}

### Internal Facts
{json.dumps(facts, ensure_ascii=False, indent=2, default=str)}

### Executive question
{question}

{detail_instruction}
Use concise Markdown. Answer from the Internal Facts only. Cite every factual
claim with the relevant [E#] reference. If no relevant fact exists, say so and
identify the data needed. Lead directly with the substantive answer and do not
use generic or bilingual headings. Finish every paragraph, bullet, and table row.
Prefer a bounded executive summary over enumerating every retrieved record.
For calculations, use valid Markdown and MathJax-compatible LaTeX.
Use $...$ for inline expressions and $$...$$ for display expressions.
For example: Segment share: $\\frac{{544}}{{1013}} \\times 100 = 53.70\\%$.
"""

    @staticmethod
    def _entity_resolution_summary(
        resolution: EntityResolutionResult,
    ) -> EntityResolutionSummary | None:
        if not resolution.entities and not resolution.knowledge_sources:
            return None
        return EntityResolutionSummary(
            optimized_question=resolution.optimized_question,
            primary_entity=(
                resolution.primary_entity.model_dump(mode="json")
                if resolution.primary_entity
                else None
            ),
            entities=[
                entity.model_dump(mode="json")
                for entity in resolution.entities
            ],
            knowledge_sources=[
                {
                    "id": str(source["id"]),
                    "name": source.get("name"),
                    "code_name": source.get("code_name"),
                    "source_type": str(source.get("source_type") or ""),
                    "uri": source.get("uri"),
                }
                for source in resolution.knowledge_sources
                if source.get("id")
            ],
            ambiguous=resolution.ambiguous,
        )

    @staticmethod
    def _build_evidence(
        counts: Mapping[str, Any] | None,
        record_groups: Any,
        chunks: list[dict[str, Any]],
        *,
        executive_brief: Any,
        investment_pipeline: Any,
        project_performance: Any,
        metric_values: Any,
        profiles: Any = None,
        surveys: Any = None,
        analytics: Any = None,
    ) -> tuple[list[dict[str, Any]], list[EnterpriseChatEvidence]]:
        facts: list[dict[str, Any]] = []
        evidence: list[EnterpriseChatEvidence] = []

        def add_fact(
            *,
            kind: Literal["knowledge", "record"],
            title: str,
            content: Any,
            resource: str | None = None,
            record_id: Any | None = None,
            source_uri: str | None = None,
            code_name: str | None = None,
            source_type: str | None = None,
            data_quality: Mapping[str, Any] | None = None,
            lineage: Mapping[str, Any] | None = None,
        ) -> None:
            reference = f"E{len(facts) + 1}"
            fact = {
                "reference": reference,
                "kind": kind,
                "title": title,
                "resource": resource,
                "content": content,
            }
            if code_name is not None:
                fact["code_name"] = code_name
            if source_type is not None:
                fact["source_type"] = source_type
            if data_quality is not None:
                fact["data_quality"] = dict(data_quality)
            facts.append(fact)
            serialized = json.dumps(content, ensure_ascii=False, default=str)
            evidence.append(
                EnterpriseChatEvidence(
                    reference=reference,
                    kind=kind,
                    title=title,
                    resource=resource,
                    record_id=str(record_id) if record_id is not None else None,
                    source_uri=source_uri,
                    snippet=EnterpriseChatService._evidence_snippet(
                        kind, content, serialized
                    ),
                    lineage=dict(lineage or {}),
                )
            )

        if counts is not None:
            add_fact(
                kind="record",
                title="Portfolio overview",
                content=dict(counts),
                resource="overview",
            )
        brief, actions = executive_brief
        if brief:
            add_fact(
                kind="record",
                title=str(brief.get("title") or "Executive brief"),
                content=brief,
                resource="executive-brief",
                record_id=brief.get("id"),
            )
        if actions:
            add_fact(
                kind="record",
                title="Management actions",
                content=actions,
                resource="executive-brief",
            )
        if investment_pipeline:
            add_fact(
                kind="record",
                title="Investment pipeline",
                content=investment_pipeline,
                resource="investment-pipeline",
            )
        if project_performance:
            add_fact(
                kind="record",
                title="Project performance and KPI values",
                content=project_performance,
                resource="project-performance",
            )
        if metric_values:
            add_fact(
                kind="record",
                title="Latest organization business KPI values",
                content=metric_values,
                resource="metrics",
            )
        if profiles:
            add_fact(
                kind="record",
                title="Profile analytics",
                content=profiles,
                resource="customer-profiles",
            )
        if surveys:
            add_fact(
                kind="record",
                title="Survey analytics",
                content=surveys,
                resource="surveys",
            )
        if analytics:
            for report in analytics:
                add_fact(
                    kind="record",
                    title=f"SQL analytics: {report['title']}",
                    content={
                        "entity": report["entity"],
                        "rows": report["rows"],
                        "row_count": len(report["rows"]),
                        "aggregation_time": datetime.now(timezone.utc).isoformat(),
                        "scope": "tenant aggregate",
                    },
                    resource=report["entity"],
                )
        for resource, records in record_groups:
            for record in records:
                title = (
                    record.get("name")
                    or record.get("legal_name")
                    or record.get("unit_code")
                    or record.get("metric_code")
                    or f"{resource} record"
                )
                add_fact(
                    kind="record",
                    title=str(title),
                    content=record,
                    resource=resource,
                    record_id=record.get("id"),
                )
        for chunk in chunks:
            add_fact(
                kind="knowledge",
                title=str(chunk.get("source_name") or "Approved knowledge"),
                content=chunk.get("content") or "",
                source_uri=chunk.get("uri"),
                record_id=chunk.get("id"),
                resource="knowledge-sources",
                code_name=(
                    str(chunk["code_name"])
                    if chunk.get("code_name") is not None
                    else None
                ),
                source_type=(
                    str(chunk["source_type"])
                    if chunk.get("source_type") is not None
                    else None
                ),
                data_quality={
                    "source_updated_at": chunk.get("updated_at"),
                    "chunk_sequence": chunk.get("chunk_sequence"),
                    "content_version": chunk.get("content_version"),
                    "effective_from": chunk.get("effective_from"),
                    "effective_until": chunk.get("effective_until"),
                    "vector_distance": chunk.get("distance"),
                    "lexical_score": chunk.get("lexical_score"),
                    "embedding_seed": (
                        (chunk.get("metadata") or {}).get("embedding_seed")
                        if isinstance(chunk.get("metadata"), Mapping)
                        else None
                    ),
                    "embedding_provider": (
                        (chunk.get("metadata") or {}).get("embedding_provider")
                        if isinstance(chunk.get("metadata"), Mapping)
                        else None
                    ),
                    "embedding_model": (
                        (chunk.get("metadata") or {}).get("embedding_model")
                        if isinstance(chunk.get("metadata"), Mapping)
                        else None
                    ),
                },
                lineage={
                    "source_id": chunk.get("source_id"),
                    "chunk_id": chunk.get("id"),
                    "chunk_sequence": chunk.get("chunk_sequence"),
                    "content_version": chunk.get("content_version"),
                    "effective_from": chunk.get("effective_from"),
                    "effective_until": chunk.get("effective_until"),
                    "source_updated_at": chunk.get("updated_at"),
                    "chunk_metadata": (
                        dict(chunk["metadata"])
                        if isinstance(chunk.get("metadata"), Mapping)
                        else {}
                    ),
                },
            )
        return facts, evidence

    @staticmethod
    def _evidence_snippet(
        kind: str,
        content: Any,
        serialized: str,
    ) -> str:
        if isinstance(content, str):
            return " ".join(content.split())[:500]
        if isinstance(content, list):
            if not content:
                return "No records."
            names = []
            for item in content[:3]:
                if not isinstance(item, dict):
                    continue
                name = (
                    item.get("name")
                    or item.get("legal_name")
                    or item.get("metric_name")
                    or item.get("metric_code")
                    or item.get("title")
                    or item.get("unit_code")
                )
                if name:
                    names.append(str(name))
            summary = ", ".join(names)
            return (
                f"{len(content)} records"
                + (f": {summary}" if summary else "")
                + "."
            )
        if isinstance(content, dict):
            count_keys = (
                "legal_entities",
                "projects",
                "units",
                "active_units",
                "investment_opportunities",
                "knowledge_sources",
                "knowledge_chunks",
            )
            count_parts = [
                f"{content[key]} {key.replace('_', ' ')}"
                for key in count_keys
                if isinstance(content.get(key), int)
            ]
            if count_parts:
                return "; ".join(count_parts[:4]) + "."
            preferred = (
                "name",
                "legal_name",
                "title",
                "metric_name",
                "metric_code",
                "project_code",
                "opportunity_code",
                "unit_code",
                "status",
                "inventory_status",
                "value",
                "target_value",
                "previous_value",
                "quality_status",
                "verification_status",
            )
            parts = []
            for key in preferred:
                if content.get(key) is not None:
                    label = key.replace("_", " ").capitalize()
                    parts.append(f"{label}: {content[key]}")
                if len(parts) == 5:
                    break
            if parts:
                return "; ".join(parts)[:500] + "."
        return "Internal business record." if kind == "record" else "Approved source."

