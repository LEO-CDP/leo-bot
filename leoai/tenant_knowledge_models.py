from datetime import date, datetime
from enum import Enum
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import (
    ARRAY,
    Boolean,
    Column,
    Date,
    DateTime,
    Integer,
    MetaData,
    Numeric,
    SmallInteger,
    String,
    Table,
    Text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID as PGUUID
from sqlalchemy.types import NullType


tenant_metadata = MetaData()


legal_entities = Table(
    "legal_entities",
    tenant_metadata,
    Column("id", PGUUID(as_uuid=True), primary_key=True),
    Column("tenant_id", String(50), nullable=False),
    Column("legal_entity_code", String(100), nullable=False),
    Column("legal_name", Text, nullable=False),
    Column("trading_name", Text),
    Column("registration_number", String(100)),
    Column("tax_code", String(100)),
    Column("country", String(100), nullable=False),
    Column("timezone", String(100), nullable=False),
    Column("default_currency", String(10), nullable=False),
    Column("parent_legal_entity_code", String(100)),
    Column("status", String(20), nullable=False),
    Column("metadata", JSONB, nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("updated_at", DateTime(timezone=True), nullable=False),
)

real_estate_projects = Table(
    "real_estate_projects",
    tenant_metadata,
    Column("id", PGUUID(as_uuid=True), primary_key=True),
    Column("tenant_id", String(50), nullable=False),
    Column("project_code", String(100), nullable=False),
    Column("legal_entity_code", String(100)),
    Column("name", Text, nullable=False),
    Column("project_type", String(50)),
    Column("status", String(30), nullable=False),
    Column("address", Text),
    Column("district", Text),
    Column("city", Text),
    Column("region_id", Text),
    Column("latitude", Numeric(9, 6)),
    Column("longitude", Numeric(9, 6)),
    Column("geom", NullType),
    Column("description", Text),
    Column("sales_approval_status", String(30), nullable=False),
    Column("published_at", DateTime(timezone=True)),
    Column("source_system", Text),
    Column("source_record_id", Text),
    Column("source_updated_at", DateTime(timezone=True)),
    Column("attributes", JSONB, nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("updated_at", DateTime(timezone=True), nullable=False),
)

real_estate_units = Table(
    "real_estate_units",
    tenant_metadata,
    Column("id", PGUUID(as_uuid=True), primary_key=True),
    Column("tenant_id", String(50), nullable=False),
    Column("project_id", PGUUID(as_uuid=True), nullable=False),
    Column("unit_code", String(100), nullable=False),
    Column("block_code", String(50)),
    Column("floor_number", Integer),
    Column("unit_type", String(50)),
    Column("bedroom_count", SmallInteger),
    Column("bathroom_count", SmallInteger),
    Column("net_area_m2", Numeric(12, 2)),
    Column("gross_area_m2", Numeric(12, 2)),
    Column("orientation", Text),
    Column("view_description", Text),
    Column("list_price", Numeric(18, 2)),
    Column("currency", String(10), nullable=False),
    Column("price_version", Integer, nullable=False),
    Column("inventory_status", String(30), nullable=False),
    Column("status_as_of", DateTime(timezone=True), nullable=False),
    Column("is_public", Boolean, nullable=False),
    Column("attributes", JSONB, nullable=False),
    Column("source_system", Text),
    Column("source_record_id", Text),
    Column("source_updated_at", DateTime(timezone=True)),
    Column("version", Integer, nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("updated_at", DateTime(timezone=True), nullable=False),
)

investment_opportunities = Table(
    "investment_opportunities",
    tenant_metadata,
    Column("id", PGUUID(as_uuid=True), primary_key=True),
    Column("tenant_id", String(50), nullable=False),
    Column("project_id", PGUUID(as_uuid=True)),
    Column("opportunity_code", String(100), nullable=False),
    Column("legal_entity_code", String(100), nullable=False),
    Column("name", Text, nullable=False),
    Column("address", Text, nullable=False),
    Column("latitude", Numeric(9, 6)),
    Column("longitude", Numeric(9, 6)),
    Column("geom", NullType),
    Column("land_area_m2", Numeric(14, 2)),
    Column("asking_price", Numeric(20, 2)),
    Column("currency", String(10), nullable=False),
    Column("owner_subject", Text, nullable=False),
    Column("owner_unit", Text, nullable=False),
    Column("status", String(30), nullable=False),
    Column("verification_status", String(30), nullable=False),
    Column("source_system", Text),
    Column("source_record_id", Text),
    Column("attributes", JSONB, nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("updated_at", DateTime(timezone=True), nullable=False),
)

business_metric_definitions = Table(
    "business_metric_definitions",
    tenant_metadata,
    Column("id", PGUUID(as_uuid=True), primary_key=True),
    Column("tenant_id", String(50), nullable=False),
    Column("metric_code", String(100), nullable=False),
    Column("name", Text, nullable=False),
    Column("category", String(50)),
    Column("unit", String(30)),
    Column("direction", String(20)),
    Column("aggregation_rule", JSONB, nullable=False),
    Column("freshness_sla_minutes", Integer),
    Column("owner_unit", Text),
    Column("source_systems", ARRAY(Text), nullable=False),
    Column("status", String(20), nullable=False),
    Column("version", Integer, nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("updated_at", DateTime(timezone=True), nullable=False),
)

investment_scenarios = Table(
    "investment_scenarios",
    tenant_metadata,
    Column("id", PGUUID(as_uuid=True), primary_key=True),
    Column("tenant_id", String(50), nullable=False),
    Column("opportunity_id", PGUUID(as_uuid=True), nullable=False),
    Column("scenario_code", String(50), nullable=False),
    Column("version", Integer, nullable=False),
    Column("calculation_version", Text, nullable=False),
    Column("assumptions", JSONB, nullable=False),
    Column("results", JSONB, nullable=False),
    Column("currency", String(10), nullable=False),
    Column("input_evidence_ids", ARRAY(PGUUID(as_uuid=True)), nullable=False),
    Column("status", String(30), nullable=False),
    Column("calculated_at", DateTime(timezone=True), nullable=False),
    Column("created_by", Text, nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
)

investment_reports = Table(
    "investment_reports",
    tenant_metadata,
    Column("id", PGUUID(as_uuid=True), primary_key=True),
    Column("tenant_id", String(50), nullable=False),
    Column("opportunity_id", PGUUID(as_uuid=True), nullable=False),
    Column("version", Integer, nullable=False),
    Column("analysis_run_id", PGUUID(as_uuid=True)),
    Column("status", String(30), nullable=False),
    Column("title", Text, nullable=False),
    Column("content", JSONB, nullable=False),
    Column("citation_ids", ARRAY(PGUUID(as_uuid=True)), nullable=False),
    Column("source_snapshot", JSONB, nullable=False),
    Column("quality_summary", JSONB, nullable=False),
    Column("generated_at", DateTime(timezone=True), nullable=False),
    Column("submitted_by", Text),
    Column("submitted_at", DateTime(timezone=True)),
    Column("reviewed_by", Text),
    Column("reviewed_at", DateTime(timezone=True)),
    Column("approved_by", Text),
    Column("approved_at", DateTime(timezone=True)),
    Column("rejection_reason", Text),
    Column("created_at", DateTime(timezone=True), nullable=False),
)

business_metric_values = Table(
    "business_metric_values",
    tenant_metadata,
    Column("id", PGUUID(as_uuid=True), primary_key=True),
    Column("tenant_id", String(50), nullable=False),
    Column("metric_definition_id", PGUUID(as_uuid=True), nullable=False),
    Column("period_type", String(20), nullable=False),
    Column("period_start", Date, nullable=False),
    Column("period_end", Date, nullable=False),
    Column("legal_entity_code", String(100)),
    Column("project_id", PGUUID(as_uuid=True)),
    Column("value", Numeric(20, 6)),
    Column("target_value", Numeric(20, 6)),
    Column("previous_value", Numeric(20, 6)),
    Column("unit", String(30)),
    Column("currency", String(10)),
    Column("data_status", String(20), nullable=False),
    Column("quality_status", String(20), nullable=False),
    Column("as_of", DateTime(timezone=True), nullable=False),
    Column("source_system", Text, nullable=False),
    Column("source_record_id", Text, nullable=False),
    Column("source_updated_at", DateTime(timezone=True), nullable=False),
    Column("ingested_at", DateTime(timezone=True), nullable=False),
    Column("snapshot_version", Integer, nullable=False),
    Column("lineage", JSONB, nullable=False),
)

executive_briefs = Table(
    "executive_briefs",
    tenant_metadata,
    Column("id", PGUUID(as_uuid=True), primary_key=True),
    Column("tenant_id", String(50), nullable=False),
    Column("brief_date", Date, nullable=False),
    Column("audience_role", String(100), nullable=False),
    Column("legal_entity_code", String(100)),
    Column("project_id", PGUUID(as_uuid=True)),
    Column("version", Integer, nullable=False),
    Column("status", String(30), nullable=False),
    Column("title", Text, nullable=False),
    Column("content", JSONB, nullable=False),
    Column("source_snapshot", JSONB, nullable=False),
    Column("quality_summary", JSONB, nullable=False),
    Column("generated_by_run_id", PGUUID(as_uuid=True)),
    Column("generated_at", DateTime(timezone=True)),
    Column("reviewed_by", Text),
    Column("reviewed_at", DateTime(timezone=True)),
    Column("created_at", DateTime(timezone=True), nullable=False),
)

management_actions = Table(
    "management_actions",
    tenant_metadata,
    Column("id", PGUUID(as_uuid=True), primary_key=True),
    Column("tenant_id", String(50), nullable=False),
    Column("brief_id", PGUUID(as_uuid=True)),
    Column("project_id", PGUUID(as_uuid=True)),
    Column("metric_value_id", PGUUID(as_uuid=True)),
    Column("title", Text, nullable=False),
    Column("description", Text),
    Column("owner_subject", Text, nullable=False),
    Column("owner_unit", Text),
    Column("priority", String(20), nullable=False),
    Column("status", String(30), nullable=False),
    Column("due_at", DateTime(timezone=True)),
    Column("source_ref", JSONB, nullable=False),
    Column("created_by", Text, nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("updated_at", DateTime(timezone=True), nullable=False),
    Column("resolved_at", DateTime(timezone=True)),
    Column("resolution", Text),
    Column("external_system", Text),
    Column("external_task_id", Text),
)

knowledge_sources = Table(
    "knowledge_sources",
    tenant_metadata,
    Column("id", PGUUID(as_uuid=True), primary_key=True),
    Column("tenant_id", String(50), nullable=False),
    Column("user_id", String(255), nullable=False),
    Column("source_type", String(50)),
    Column("name", Text, nullable=False),
    Column("code_name", String(50)),
    Column("uri", Text),
    Column("status", String(30), nullable=False),
    Column("visibility_scope", Text, nullable=False),
    Column("approval_status", Text, nullable=False),
    Column("owner_unit", Text),
    Column("content_version", Integer, nullable=False),
    Column("effective_from", DateTime(timezone=True)),
    Column("effective_until", DateTime(timezone=True)),
    Column("approved_by", Text),
    Column("approved_at", DateTime(timezone=True)),
    Column("source_record_id", Text),
    Column("legal_entity_code", String(100)),
    Column("project_id", PGUUID(as_uuid=True)),
    Column("opportunity_id", PGUUID(as_uuid=True)),
    Column("checksum_sha256", Text),
    Column("metadata", JSONB),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("updated_at", DateTime(timezone=True), nullable=False),
)

knowledge_chunks = Table(
    "knowledge_chunks",
    tenant_metadata,
    Column("id", PGUUID(as_uuid=True), primary_key=True),
    Column("tenant_id", String(50), nullable=False),
    Column("source_id", PGUUID(as_uuid=True), nullable=False),
    Column("content", Text, nullable=False),
    Column("embedding", NullType, nullable=False),
    Column("chunk_sequence", Integer),
    Column("metadata", JSONB),
    Column("created_at", DateTime(timezone=True)),
)

domain_audit_events = Table(
    "domain_audit_events",
    tenant_metadata,
    Column("id", PGUUID(as_uuid=True), primary_key=True),
    Column("tenant_id", String(50), nullable=False),
    Column("actor_subject", Text, nullable=False),
    Column("action", String(100), nullable=False),
    Column("entity_type", String(100), nullable=False),
    Column("entity_id", PGUUID(as_uuid=True), nullable=False),
    Column("request_id", Text),
    Column("work_run_id", PGUUID(as_uuid=True)),
    Column("before_hash", Text),
    Column("after_hash", Text),
    Column("detail", JSONB, nullable=False),
    Column("occurred_at", DateTime(timezone=True), nullable=False),
)

ai_work_runs = Table(
    "ai_work_runs",
    tenant_metadata,
    Column("id", PGUUID(as_uuid=True), primary_key=True),
    Column("tenant_id", String(50), nullable=False),
    Column("work_type", String(50), nullable=False),
    Column("resource_type", String(50), nullable=False),
    Column("resource_id", PGUUID(as_uuid=True), nullable=False),
    Column("external_run_id", Text),
    Column("requested_by", Text, nullable=False),
    Column("idempotency_key", Text),
    Column("input_snapshot_hash", Text, nullable=False),
    Column("model_provider", Text),
    Column("model_name", Text),
    Column("prompt_version", Text),
    Column("policy_version", Text),
    Column("status", String(30), nullable=False),
    Column("progress", SmallInteger, nullable=False),
    Column("error_code", Text),
    Column("error_detail", Text),
    Column("started_at", DateTime(timezone=True)),
    Column("completed_at", DateTime(timezone=True)),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("updated_at", DateTime(timezone=True), nullable=False),
)

class LegalEntityStatus(str, Enum):
    ACTIVE = "active"
    INACTIVE = "inactive"
    MERGED = "merged"
    ARCHIVED = "archived"


class ProjectStatus(str, Enum):
    DRAFT = "draft"
    PLANNING = "planning"
    SELLING = "selling"
    UNDER_REVIEW = "under_review"
    COMPLETED = "completed"
    ARCHIVED = "archived"


class SalesApprovalStatus(str, Enum):
    DRAFT = "draft"
    PENDING_REVIEW = "pending_review"
    APPROVED = "approved"
    SUSPENDED = "suspended"
    WITHDRAWN = "withdrawn"


class UnitInventoryStatus(str, Enum):
    DRAFT = "draft"
    AVAILABLE = "available"
    HOLD = "hold"
    RESERVED = "reserved"
    BOOKING = "booking"
    CONTRACTED = "contracted"
    SOLD = "sold"
    BLOCKED = "blocked"
    WITHDRAWN = "withdrawn"


class OpportunityStatus(str, Enum):
    NEW = "new"
    SCREENING = "screening"
    NEEDS_INPUT = "needs_input"
    READY_FOR_REVIEW = "ready_for_review"
    REJECTED = "rejected"
    APPROVED = "approved"
    CONVERTED = "converted"
    ARCHIVED = "archived"


class OpportunityVerificationStatus(str, Enum):
    UNVERIFIED = "unverified"
    PARTIALLY_VERIFIED = "partially_verified"
    VERIFIED = "verified"
    CONFLICTING = "conflicting"
    STALE = "stale"


class MetricDataStatus(str, Enum):
    FINAL = "final"
    PROVISIONAL = "provisional"
    FORECAST = "forecast"
    MISSING = "missing"
    RESTATED = "restated"


class MetricQualityStatus(str, Enum):
    FRESH = "fresh"
    STALE = "stale"
    PARTIAL = "partial"
    CONFLICT = "conflict"
    FAILED = "failed"


class GovernanceAction(str, Enum):
    SUBMIT_REVIEW = "submit_review"
    APPROVE = "approve"
    REJECT = "reject"
    WITHDRAW = "withdraw"
    EXPIRE = "expire"
    SET_VISIBILITY = "set_visibility"


class TenantIdentity(BaseModel):
    tenant_id: str = Field(min_length=1, max_length=50)
    subject: str = Field(min_length=1)
    authentication_provider: str = "keycloak"
    roles: list[str] = Field(default_factory=list)
    permissions: dict[str, dict[str, bool]] = Field(default_factory=dict)

    model_config = ConfigDict(frozen=True)


class TenantCounts(BaseModel):
    legal_entities: int = 0
    projects: int = 0
    units: int = 0
    active_units: int = 0
    investment_opportunities: int = 0
    knowledge_sources: int = 0
    knowledge_chunks: int = 0
    customer_profiles: int = 0
    surveys: int = 0


class KnowledgeGovernanceSummary(BaseModel):
    approval: dict[str, int] = Field(default_factory=dict)
    ingestion: dict[str, int] = Field(default_factory=dict)
    visibility: dict[str, int] = Field(default_factory=dict)
    versioned: int = 0
    effective_dated: int = 0
    with_citations: int = 0
    with_audit: int = 0


class AuditEventSummary(BaseModel):
    id: UUID
    actor_subject: str
    action: str
    entity_type: str
    entity_id: UUID
    detail: dict[str, Any] = Field(default_factory=dict)
    occurred_at: datetime

    model_config = ConfigDict(from_attributes=True)


class TenantOverview(BaseModel):
    tenant_id: str
    tenant_name: str
    as_of: datetime
    counts: TenantCounts
    governance: KnowledgeGovernanceSummary
    recent_activity: list[AuditEventSummary]


class PaginatedRecords(BaseModel):
    items: list[dict[str, Any]]
    total: int
    page: int
    page_size: int
    has_next: bool
    filters: dict[str, str] = Field(default_factory=dict)


class GovernanceTransitionRequest(BaseModel):
    action: GovernanceAction
    reason: str | None = Field(default=None, max_length=2000)
    visibility_scope: Literal["internal", "partner", "public"] | None = None
    expected_updated_at: datetime | None = None

    @model_validator(mode="after")
    def require_visibility_for_action(self):
        if (
            self.action == GovernanceAction.SET_VISIBILITY
            and self.visibility_scope is None
        ):
            raise ValueError("visibility_scope is required for set_visibility.")
        return self


class GovernanceTransitionResult(BaseModel):
    id: UUID
    approval_status: str
    visibility_scope: str
    status: str
    approved_by: str | None
    approved_at: datetime | None
    updated_at: datetime


class ExecutiveBriefWorkspace(BaseModel):
    tenant_id: str
    as_of: datetime
    brief: dict[str, Any] | None = None
    actions: list[dict[str, Any]] = Field(default_factory=list)


class InvestmentPipelineWorkspace(BaseModel):
    tenant_id: str
    as_of: datetime
    opportunities: list[dict[str, Any]] = Field(default_factory=list)


class InvestmentOpportunityDetail(BaseModel):
    opportunity: dict[str, Any]
    scenarios: list[dict[str, Any]] = Field(default_factory=list)
    reports: list[dict[str, Any]] = Field(default_factory=list)


class ProjectPerformanceWorkspace(BaseModel):
    tenant_id: str
    as_of: datetime
    projects: list[dict[str, Any]] = Field(default_factory=list)


class ProjectCustomerProfilePage(BaseModel):
    project_id: UUID
    project_name: str
    items: list[dict[str, Any]] = Field(default_factory=list)
    total: int = 0
    page: int = 1
    page_size: int = 20
    has_next: bool = False
    lead_count: int = 0
    customer_count: int = 0


class CustomerProfilePage(BaseModel):
    items: list[dict[str, Any]] = Field(default_factory=list)
    total: int = 0
    page: int = 1
    page_size: int = 20
    has_next: bool = False
    kind_counts: dict[str, int] = Field(default_factory=dict)
    status_counts: dict[str, int] = Field(default_factory=dict)


class CustomerProfileDetail(BaseModel):
    profile: dict[str, Any]
    recent_activity: list[dict[str, Any]] = Field(default_factory=list)


class CustomerProfileUpdateRequest(BaseModel):
    full_name: str | None = Field(default=None, max_length=255)
    email: str | None = Field(default=None, max_length=255)
    phone: str | None = Field(default=None, max_length=100)
    country: str | None = Field(default=None, max_length=100)
    age: int | None = Field(default=None, ge=0, le=130)
    gender: str | None = Field(default=None, max_length=50)
    preferred_language: str | None = Field(default=None, max_length=20)
    profile_kind: Literal[
        "customer", "lead", "partner", "employee", "anonymous"
    ] | None = None
    profile_status: Literal[
        "active", "inactive", "archived", "blocked"
    ] | None = None

    @model_validator(mode="after")
    def require_update(self):
        if not self.model_fields_set:
            raise ValueError("At least one profile field is required.")
        return self


class CustomerProfileDeleteRequest(BaseModel):
    confirmation: Literal["delete"]


class LegalEntityRelationshipSummary(BaseModel):
    entity: dict[str, Any]
    parent: dict[str, Any] | None = None
    subsidiaries: list[dict[str, Any]] = Field(default_factory=list)
    projects: list[dict[str, Any]] = Field(default_factory=list)
    opportunities: list[dict[str, Any]] = Field(default_factory=list)
    metrics: dict[str, int | float] = Field(default_factory=dict)


EnterpriseAgentType = Literal[
    "projects_inventory",
    "investment_deals",
    "legal_entities",
    "business_kpis",
]
ExecutiveRole = Literal["CEO", "Director", "Sales"]
EXECUTIVE_VIEW_ROLES: dict[str, frozenset[ExecutiveRole]] = {
    "enterprise-chat": frozenset({"CEO", "Director", "Sales"}),
    "work-runs": frozenset({"CEO", "Director", "Sales"}),
    "overview": frozenset({"CEO", "Director", "Sales"}),
    "executive-brief": frozenset({"CEO", "Director", "Sales"}),
    "investment-pipeline": frozenset({"CEO", "Director"}),
    "project-performance": frozenset({"CEO", "Director", "Sales"}),
    "legal-entities": frozenset({"CEO"}),
    "projects": frozenset({"CEO", "Director", "Sales"}),
    "units": frozenset({"CEO", "Director", "Sales"}),
    "opportunities": frozenset({"CEO", "Director"}),
    "metrics": frozenset({"CEO", "Director", "Sales"}),
    "knowledge-sources": frozenset({"CEO", "Director", "Sales"}),
    "customer-profiles": frozenset({"CEO", "Director", "Sales"}),
    "surveys": frozenset({"CEO", "Director", "Sales"}),
    "audit-events": frozenset({"CEO", "Director"}),
    "user-management": frozenset({"CEO"}),
}
EXECUTIVE_PERMISSION_ENTITIES = frozenset(EXECUTIVE_VIEW_ROLES)


def default_executive_permissions(
    role: ExecutiveRole,
) -> dict[str, dict[str, bool]]:
    permissions: dict[str, dict[str, bool]] = {}
    for entity, allowed_roles in EXECUTIVE_VIEW_ROLES.items():
        can_view = role in allowed_roles
        can_manage = (
            can_view
            and (
                (entity == "knowledge-sources" and role in {"CEO", "Director"})
                or (entity == "surveys" and role in {"CEO", "Director"})
                or (entity == "customer-profiles" and role == "CEO")
                or (entity == "user-management" and role == "CEO")
            )
        )
        permissions[entity] = {
            "view": can_view,
            "manage": can_manage,
        }
    return permissions


def normalize_executive_permissions(
    role: ExecutiveRole,
    permissions: dict[str, dict[str, bool]] | None,
) -> dict[str, dict[str, bool]]:
    normalized = default_executive_permissions(role)
    for entity, actions in (permissions or {}).items():
        if entity not in EXECUTIVE_PERMISSION_ENTITIES:
            raise ValueError(f"Unknown dashboard permission entity: {entity}.")
        if not isinstance(actions, dict):
            raise ValueError(f"Permissions for {entity} must be an object.")
        view = bool(actions.get("view", normalized[entity]["view"]))
        manage = bool(actions.get("manage", normalized[entity]["manage"]))
        normalized[entity] = {
            "view": view,
            "manage": manage and view,
        }
    return normalized


def normalize_executive_role(role: str) -> ExecutiveRole | None:
    normalized = role.strip().casefold()
    roles: dict[str, ExecutiveRole] = {
        "ceo": "CEO",
        "director": "Director",
        "sales": "Sales",
    }
    return roles.get(normalized)


def executive_role_can_access(
    role: ExecutiveRole,
    view: str,
) -> bool:
    return role in EXECUTIVE_VIEW_ROLES.get(view, frozenset())


def identity_can_access(
    identity: TenantIdentity,
    view: str,
    action: str = "view",
) -> bool:
    if view == "enterprise-chat":
        return bool(identity.permissions.get(view, {}).get("view"))
    if not identity.permissions:
        role = next(
            (
                normalized
                for value in identity.roles
                if (normalized := normalize_executive_role(value)) is not None
            ),
            None,
        )
        return (
            role is not None
            and executive_role_can_access(role, view)
            and action == "view"
        )
    return bool(identity.permissions.get(view, {}).get(action, False))


class EnterpriseChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=4000)
    language: Literal["en", "vi"] = "en"
    agent_type: EnterpriseAgentType | Literal["auto"] = "auto"
    role: ExecutiveRole | None = None


class EnterpriseChatEvidence(BaseModel):
    reference: str
    kind: Literal["knowledge", "record"]
    title: str
    resource: str | None = None
    record_id: str | None = None
    source_uri: str | None = None
    snippet: str = Field(max_length=500)


class EnterpriseChatResponse(BaseModel):
    tenant_id: str
    question: str
    agent_type: EnterpriseAgentType
    answer: str
    evidence: list[EnterpriseChatEvidence] = Field(default_factory=list)
    generated_at: datetime
