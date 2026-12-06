import hashlib
import json
from datetime import datetime, timezone
from typing import Any, Mapping
from uuid import UUID

from uuid6 import uuid7

from leoai.tenant_knowledge_errors import (
    TenantKnowledgeConflictError,
    TenantKnowledgeError,
    TenantKnowledgeNotFoundError,
    TenantKnowledgeValidationError,
)
from leoai.tenant_knowledge_models import (
    AuditEventSummary,
    ExecutiveBriefWorkspace,
    GovernanceAction,
    InvestmentOpportunityDetail,
    InvestmentPipelineWorkspace,
    KnowledgeGovernanceSummary,
    PaginatedRecords,
    TenantCounts,
    TenantIdentity,
    TenantOverview,
    ProjectPerformanceWorkspace,
)
from leoai.tenant_knowledge_repository import TenantKnowledgeRepository

__all__ = [
    "TenantKnowledgeConflictError",
    "TenantKnowledgeError",
    "TenantKnowledgeNotFoundError",
    "TenantKnowledgeService",
    "TenantKnowledgeValidationError",
]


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


class TenantKnowledgeService:
    """Tenant-scoped orchestration; database queries remain in the repository."""

    def __init__(self, repository: TenantKnowledgeRepository | None = None):
        self.repository = repository or TenantKnowledgeRepository()

    async def overview(self, identity: TenantIdentity) -> TenantOverview:
        tenant_id = _tenant(identity)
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
                    key: int(rows.counts[key] or 0)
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

            now = datetime.now(timezone.utc)
            run_id = uuid7()
            input_hash = _hash_record(
                {"source_id": str(source_id), "updated_at": source["updated_at"]}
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
        return _row_dict(run)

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
                action == GovernanceAction.APPROVE
                and current["user_id"] == identity.subject
            ):
                raise TenantKnowledgeValidationError(
                    "A source creator cannot approve their own source."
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

