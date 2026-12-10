import asyncio
import csv
import hashlib
import io
import json
import logging
import re
from datetime import datetime, timezone
from typing import Any, Literal, Mapping, Sequence, cast
from uuid import UUID

from openpyxl import load_workbook
from pydantic import BaseModel, ValidationError
from redis.exceptions import RedisError
from sqlalchemy.exc import IntegrityError
from uuid6 import uuid7

from leoai.ai_core import AIClient, get_embedding_model
from leoai.dashboard_overview_cache import DashboardOverviewCache
from leoai.db_utils import DEFAULT_EMBED_DIM, validate_embedding
from leoai.enterprise_chat_cache import EnterpriseChatCache
from leoai.enterprise_entity_resolver import (
    EnterpriseEntityResolver,
    EntityResolutionResult,
)
from leoai.agent_base_data.enterprise_chat import (
    ENTERPRISE_AGENT_CONFIG,
    ENTERPRISE_CHAT_SYSTEM_INSTRUCTION,
    ENTERPRISE_DOCUMENT_CHAT_INSTRUCTION,
)
from leoai.agent_base_data.enterprise_data_query import EnterpriseDataQuery
from leoai.agent_base_data.executive_questions import (
    EXECUTIVE_QUESTION_CATALOG,
    EXECUTIVE_QUESTION_ANALYTICS,
    EXECUTIVE_ROLE_QUESTION_PRIORITIES,
)
from leoai.tenant_knowledge_errors import (
    TenantKnowledgeConflictError,
    TenantKnowledgeError,
    TenantKnowledgeNotFoundError,
    TenantKnowledgeUnavailableError,
    TenantKnowledgeValidationError,
)
from leoai.tenant_knowledge_models import (
    AuditEventSummary,
    CustomerProfileDetail,
    CustomerProfileCreateRequest,
    CustomerProfilePage,
    CustomerProfileUpdateRequest,
    DataImportResult,
    EnterpriseAgentType,
    EnterpriseChatEvidence,
    EntityResolutionSummary,
    ExecutiveQuestionPreferences,
    EnterpriseChatResponse,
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
)
from leoai.tenant_knowledge_repository import TenantKnowledgeRepository
from leoai.knowledge_document_utils import (
    extract_uploaded_text,
    stage_upload,
    staged_upload_path,
    validate_uploaded_document_metadata,
)
from leoai.knowledge_ingestion_dagster import (
    get_knowledge_ingestion_dagster_status,
    trigger_knowledge_ingestion,
)
from leoai.knowledge_ingestion_events import publish_knowledge_ingestion_event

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
        self.overview_cache = overview_cache or DashboardOverviewCache()
        self.embedding_model = embedding_model

    async def overview(self, identity: TenantIdentity) -> TenantOverview:
        tenant_id = _tenant(identity)
        cached = await self.overview_cache.get(tenant_id)
        if cached is not None:
            try:
                return TenantOverview.model_validate(cached)
            except ValueError:
                logger.warning(
                    "Invalid dashboard overview cache entry for tenant %s; "
                    "loading fresh aggregates.",
                    tenant_id,
                )
        rows = await self.repository.overview(tenant_id)
        approval, ingestion, visibility = self._governance_dimensions(
            rows.governance
        )
        overview = TenantOverview(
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
        await self.overview_cache.set(
            tenant_id, overview.model_dump(mode="json")
        )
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
        records, total, normalized_filters = await self.repository.list_records(
            _tenant(identity),
            resource,
            page=page,
            page_size=page_size,
            search=search,
            filters=filters,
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
        return _row_dict(record)

    async def metric_related_reports(
        self, identity: TenantIdentity, metric_id: UUID
    ) -> list[dict[str, Any]]:
        if await self.repository.get_record(
            _tenant(identity), "metrics", metric_id
        ) is None:
            raise TenantKnowledgeNotFoundError("Metric not found.")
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
        payload = _validate_model(
            KnowledgeSourceCreateRequest, request_values
        ).model_dump(mode="python")
        source_id = uuid7()
        run_id = uuid7()
        checksum = hashlib.sha256(content).hexdigest()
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
            },
        }
        payload.update({
            "user_id": identity.subject,
            "status": "pending",
            "approval_status": "draft",
            "content_version": 1,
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
        result = await self.repository.legal_entity_relationships(
            _tenant(identity), entity_id
        )
        if result is None:
            raise TenantKnowledgeNotFoundError("Legal entity not found.")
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
            if expected_updated_at and current["updated_at"] != expected_updated_at:
                raise TenantKnowledgeConflictError(
                    "The knowledge source changed after it was loaded."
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

    async def answer(
        self,
        identity: TenantIdentity,
        question: str,
        language: str,
        agent_type: EnterpriseAgentType | Literal["auto"] = "auto",
        executive_role: ExecutiveRole | None = None,
        source_ids: Sequence[UUID] = (),
        question_id: str | None = None,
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
        selected_agent = self._resolve_agent_type(clean_question, agent_type)
        selected_source_ids = sorted({
            str(source_id) for source_id in source_ids
        })
        document_scoped = bool(selected_source_ids) and question_id is None
        if not identity_can_access(
            identity, ENTERPRISE_AGENT_CONFIG[selected_agent]["view"]
        ):
            raise TenantKnowledgeValidationError(
                f"The {active_role} role cannot access this executive question."
            )
        normalized_question = " ".join(clean_question.split()).casefold()
        cache_payload = {
            "question": normalized_question,
            "language": language,
            "agent_type": selected_agent,
            "source_ids": selected_source_ids,
            "question_id": question_id,
            "roles": [active_role] if active_role else sorted(identity.roles),
            "permissions": identity.permissions,
        }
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
                            identity, active_role, question_id
                        )
                    return response
                except ValueError:
                    logger.warning(
                        "Invalid enterprise chat cache entry for tenant %s; "
                        "processing a fresh response.",
                        tenant_id,
                    )
        terms = self._search_terms(clean_question)
        entity_resolution = EntityResolutionResult(
            original_question=clean_question,
            optimized_question=clean_question,
        )
        related_source_ids: list[str] = []
        try:
            if not document_scoped:
                allowed_resources = {
                    resource
                    for resource in ENTERPRISE_AGENT_CONFIG[selected_agent]["resources"]
                    if identity_can_access(identity, resource)
                }
                entity_resolution = await self.entity_resolver.resolve(
                    tenant_id,
                    clean_question,
                    ENTERPRISE_AGENT_CONFIG[selected_agent]["resources"],
                    allowed_resources,
                    include_knowledge_sources=identity_can_access(
                        identity, "knowledge-sources"
                    ),
                )
                if identity_can_access(identity, "knowledge-sources"):
                    related_source_ids = entity_resolution.knowledge_source_ids
            retrieval_query = (
                self._retrieval_query(clean_question)
                if document_scoped
                else entity_resolution.optimized_question
            )
            embedding_model = self.embedding_model or get_embedding_model()
            embedding = await asyncio.to_thread(
                embedding_model.encode,
                retrieval_query,
                normalize_embeddings=True,
            )
            if getattr(embedding_model, "dimensions", DEFAULT_EMBED_DIM) != DEFAULT_EMBED_DIM:
                raise TenantKnowledgeUnavailableError(
                    f"Knowledge embeddings must use {DEFAULT_EMBED_DIM} dimensions."
                )
            embedding_values = validate_embedding(embedding, DEFAULT_EMBED_DIM)
            chunks = await self.repository.retrieve_enterprise_chunks(
                tenant_id,
                embedding_values,
                retrieval_query,
                source_ids=selected_source_ids or related_source_ids,
            )
            agent_data: dict[str, Any] = {}
            if not document_scoped:
                agent_data = await self._load_agent_data(
                    tenant_id,
                    selected_agent,
                    terms,
                    question_id,
                    entity_resolution=entity_resolution,
                )
        except Exception as exc:
            logger.exception(
                "Enterprise knowledge retrieval failed for tenant %s.", tenant_id
            )
            raise TenantKnowledgeUnavailableError(
                "Enterprise knowledge is temporarily unavailable."
            ) from exc

        facts, evidence = self._build_evidence(
            None if document_scoped else agent_data["overview"].counts,
            ()
            if document_scoped
            else zip(
                ENTERPRISE_AGENT_CONFIG[selected_agent]["resources"],
                agent_data["record_groups"],
            ),
            chunks,
            executive_brief=agent_data.get("executive_brief", (None, [])),
            investment_pipeline=agent_data.get("investment_pipeline", []),
            project_performance=agent_data.get("project_performance", []),
            metric_values=agent_data.get("metric_values", []),
            profiles=agent_data.get("profiles"),
            surveys=agent_data.get("surveys"),
            analytics=agent_data.get("analytics", []),
        )
        if document_scoped and not chunks:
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
            if question_id:
                await self.record_question_use(
                    identity, active_role, question_id
                )
            return response

        deterministic_answer = self._deterministic_analytics_answer(
            selected_agent,
            clean_question,
            language,
            facts,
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
                    identity, active_role, question_id
                )
            return response

        prompt = self._build_prompt(
            identity,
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
                if document_scoped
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
                or (
                    document_scoped
                    and not self._cites_evidence(answer, evidence)
                )
            ):
                recovery_prompt = (
                    prompt
                    + "\n\nRegenerate a complete, concise answer. Every substantive "
                    "claim must cite at least one supplied selected-document "
                    "reference, such as [E1]. Use no unsupported facts, and do not "
                    "end mid-record or mid-sentence."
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
        if document_scoped and not self._cites_evidence(answer, evidence):
            raise TenantKnowledgeUnavailableError(
                "Enterprise AI did not ground its answer in the selected documents."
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
                identity, active_role, question_id
            )
        return persisted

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
        return {
            "role": role,
            "domains": ordered,
            "preferences": ExecutiveQuestionPreferences.model_validate({
                "pinned_ids": preferences.get("pinned_ids", []),
                "expanded_domains": preferences.get("expanded_domains", []),
            }).model_dump(),
        }

    async def save_question_preferences(
        self,
        identity: TenantIdentity,
        role: ExecutiveRole,
        preferences: ExecutiveQuestionPreferences,
    ) -> dict[str, Any]:
        valid_ids = {
            question[0]
            for group in self.QUESTION_CATALOG
            for question in group["questions"]
        }
        valid_domains = {group["domain"] for group in self.QUESTION_CATALOG}
        if (
            set(preferences.pinned_ids) - valid_ids
            or set(preferences.expanded_domains) - valid_domains
        ):
            raise TenantKnowledgeValidationError(
                "Unknown executive question preference."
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
        tenant_id: str,
        agent_type: EnterpriseAgentType,
        terms: list[str],
        question_id: str | None = None,
        entity_resolution: EntityResolutionResult | None = None,
    ) -> dict[str, Any]:
        resources = ENTERPRISE_AGENT_CONFIG[agent_type]["resources"]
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
            analytics_queries = self.data_query.compile(
                " ".join(terms),
                ENTERPRISE_AGENT_CONFIG[agent_type]["data_entities"],
                EXECUTIVE_QUESTION_ANALYTICS.get(question_id, ()),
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
        if agent_type in {"projects_inventory", "investment_deals", "business_kpis"}:
            tasks.append(self.repository.executive_brief(tenant_id))
            names.append("executive_brief")
        if agent_type == "projects_inventory":
            tasks.append(self.repository.project_performance(tenant_id))
            names.append("project_performance")
        elif agent_type == "investment_deals":
            tasks.append(self.repository.investment_pipeline(tenant_id))
            names.append("investment_pipeline")
        elif agent_type == "business_kpis":
            tasks.extend((
                self.repository.project_performance(tenant_id),
                self.repository.enterprise_metric_values(tenant_id),
            ))
            names.extend(("project_performance", "metric_values"))
        elif agent_type == "profiles":
            tasks.append(self.repository.customer_profiles(
                tenant_id, page=1, page_size=12, search=None,
                profile_kind=None, profile_status=None,
            ))
            names.append("profiles")
        elif agent_type == "surveys":
            tasks.append(self.repository.enterprise_survey_summary(tenant_id))
            names.append("surveys")
        elif agent_type == "executive_overview":
            tasks.extend((
                self.repository.executive_brief(tenant_id),
                self.repository.investment_pipeline(tenant_id),
                self.repository.project_performance(tenant_id),
                self.repository.enterprise_metric_values(tenant_id),
                self.repository.customer_profiles(
                    tenant_id, page=1, page_size=6, search=None,
                    profile_kind=None, profile_status=None,
                ),
                self.repository.enterprise_survey_summary(tenant_id),
            ))
            names.extend((
                "executive_brief", "investment_pipeline", "project_performance",
                "metric_values", "profiles", "surveys",
            ))
        elif agent_type == "sales_project_performance":
            tasks.extend((
                self.repository.executive_brief(tenant_id),
                self.repository.project_performance(tenant_id),
                self.repository.enterprise_metric_values(tenant_id),
            ))
            names.extend(("executive_brief", "project_performance", "metric_values"))
        values = await asyncio.gather(*tasks)
        loaded = dict(zip(names, values))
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
        return loaded

    async def invalidate_tenant(self, tenant_id: str) -> None:
        await self.cache.invalidate_tenant(tenant_id)

    @staticmethod
    def _looks_incomplete(answer: str) -> bool:
        if not answer.strip():
            return False
        final_line = answer.rstrip().splitlines()[-1].strip()
        if not final_line:
            return False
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

Use concise Markdown. Answer from the Internal Facts only. Cite every factual
claim with the relevant [E#] reference. If no relevant fact exists, say so and
identify the data needed. Lead directly with the substantive answer and do not
use generic or bilingual headings. Finish every paragraph, bullet, and table row.
Prefer a bounded executive summary over enumerating every retrieved record.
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

