from datetime import date, datetime
from enum import Enum
from decimal import Decimal
from typing import Any, Literal, cast
from uuid import UUID

from pydantic import (
    AliasChoices,
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)
from sqlalchemy import (
    ARRAY,
    Boolean,
    BigInteger,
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
from sqlalchemy.dialects.postgresql import ENUM as PGEnum, JSONB, UUID as PGUUID
from sqlalchemy.types import NullType

from leoai.enterprise.auth import EXECUTIVE_ROLE_ALIASES, EXECUTIVE_ROLE_ORDER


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
    Column("address", Text),
    Column("district", Text),
    Column("city", Text),
    Column("latitude", Numeric(9, 6)),
    Column("longitude", Numeric(9, 6)),
    Column("geom", NullType),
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
    Column(
        "source_type",
        PGEnum(
            "book_summary",
            "ebook",
            "report_analytics",
            "uploaded_document",
            "web_page",
            "research_paper",
            "knowledge_base_article",
            "textbook",
            "white_paper",
            "news_article",
            "manual",
            "faq",
            "policy_document",
            "course_lecture",
            "presentation_slides",
            "property_listing",
            "project_brochure",
            "floor_plan",
            "property_valuation",
            "market_analysis",
            "sales_contract",
            "lease_agreement",
            "zoning_approval",
            "construction_spec",
            "handover_document",
            "hotel_property_profile",
            "room_inventory",
            "travel_itinerary",
            "tour_package",
            "reservation_policy",
            "guest_review",
            "hospitality_sop",
            "destination_guide",
            "homestay_guesthouse_profile",
            "restaurant_profile",
            "cafe_bar_profile",
            "banquet_service",
            "travel_agency_profile",
            "travel_transport",
            "amusement_park_profile",
            "spa_wellness_profile",
            "cruise_profile",
            "event_service",
            "course_syllabus",
            "lesson_plan",
            "lecture_notes",
            "exam_paper",
            "student_handbook",
            "admissions_guide",
            "curriculum",
            "training_material",
            "dataset",
            "code_repository",
            "api_documentation",
            "system_log",
            "conversation_log",
            "meeting_transcript",
            "social_media_post",
            "image",
            "video_transcript",
            "audio_transcript",
            "other",
            name="knowledge_source_type",
            create_type=False,
        ),
    ),
    Column("name", Text, nullable=False),
    Column("summary", String(500)),
    Column("code_name", String(50)),
    Column("uri", Text),
    Column("public_slug", String(120)),
    Column("qr_enabled", Boolean, nullable=False),
    Column("qr_label", String(255)),
    Column(
        "status",
        PGEnum(
            "pending",
            "processing",
            "active",
            "failed",
            "archived",
            name="processing_status",
            create_type=False,
        ),
        nullable=False,
    ),
    Column("visibility_scope", Text, nullable=False),
    Column("approval_status", Text, nullable=False),
    Column("owner_unit", Text),
    Column("content_version", Integer, nullable=False),
    Column("chunk_count", Integer, nullable=False),
    Column("logical_source_id", PGUUID(as_uuid=True), nullable=False),
    Column("supersedes_source_id", PGUUID(as_uuid=True)),
    Column("is_current", Boolean, nullable=False),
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
    Column("tenant_id", String(50), nullable=False, primary_key=True),
    Column("source_id", PGUUID(as_uuid=True), nullable=False),
    Column("content", Text, nullable=False),
    Column("embedding", NullType, nullable=False),
    Column("chunk_sequence", Integer),
    Column("retrievable", Boolean, nullable=False),
    Column("metadata", JSONB),
    Column("created_at", DateTime(timezone=True)),
)

data_connectors = Table(
    "data_connectors",
    tenant_metadata,
    Column("id", PGUUID(as_uuid=True), primary_key=True),
    Column("tenant_id", String(50), nullable=False),
    Column("connector_key", String(150), nullable=False),
    Column("name", String(255), nullable=False),
    Column("connector_type", String(50), nullable=False),
    Column("description", Text),
    Column("secret_ref", String(500)),
    Column("enabled", Boolean, nullable=False),
    Column("status", String(30), nullable=False),
    Column("metadata", JSONB, nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("updated_at", DateTime(timezone=True), nullable=False),
    schema="connector_metadata",
)

connector_resources = Table(
    "connector_resources",
    tenant_metadata,
    Column("id", PGUUID(as_uuid=True), primary_key=True),
    Column("tenant_id", String(50), nullable=False),
    Column("connector_id", PGUUID(as_uuid=True), nullable=False),
    Column("resource_key", String(150), nullable=False),
    Column("name", String(255), nullable=False),
    Column("source_kind", String(30), nullable=False),
    Column("extraction_revision", BigInteger, nullable=False),
    Column("extraction_hash", Text),
    Column("connection_config", JSONB, nullable=False),
    Column("extraction_config", JSONB, nullable=False),
    Column("mapping_config", JSONB, nullable=False),
    Column("approval_status", String(30), nullable=False),
    Column("approved_by", Text),
    Column("approved_at", DateTime(timezone=True)),
    Column("enabled", Boolean, nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("updated_at", DateTime(timezone=True), nullable=False),
    schema="connector_metadata",
)

connector_resource_revisions = Table(
    "connector_resource_revisions",
    tenant_metadata,
    Column("id", PGUUID(as_uuid=True), primary_key=True),
    Column("tenant_id", String(50), nullable=False),
    Column("resource_id", PGUUID(as_uuid=True), nullable=False),
    Column("revision", BigInteger, nullable=False),
    Column("extraction_hash", String(64), nullable=False),
    Column("extraction_config", JSONB, nullable=False),
    Column("mapping_config", JSONB, nullable=False),
    Column("approval_status", String(30), nullable=False),
    Column("created_by", Text, nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("approved_by", Text),
    Column("approved_at", DateTime(timezone=True)),
    schema="connector_metadata",
)

connector_schedules = Table(
    "connector_schedules",
    tenant_metadata,
    Column("id", PGUUID(as_uuid=True), primary_key=True),
    Column("tenant_id", String(50), nullable=False),
    Column("resource_id", PGUUID(as_uuid=True), nullable=False),
    Column("schedule_type", String(30), nullable=False),
    Column("cron_expression", String(100)),
    Column("interval_seconds", Integer),
    Column("timezone", String(100), nullable=False),
    Column("batch_size", Integer, nullable=False),
    Column("max_concurrency", Integer, nullable=False),
    Column("enabled", Boolean, nullable=False),
    Column("next_run_at", DateTime(timezone=True)),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("updated_at", DateTime(timezone=True), nullable=False),
    schema="connector_metadata",
)

connector_sync_runs = Table(
    "connector_sync_runs",
    tenant_metadata,
    Column("id", PGUUID(as_uuid=True), primary_key=True),
    Column("tenant_id", String(50), nullable=False, primary_key=True),
    Column("resource_id", PGUUID(as_uuid=True), nullable=False),
    Column("schedule_id", PGUUID(as_uuid=True)),
    Column("dagster_run_id", String(255)),
    Column("sync_mode", String(30), nullable=False),
    Column("extraction_revision", BigInteger, nullable=False),
    Column("status", String(30), nullable=False),
    Column("records_extracted", BigInteger, nullable=False),
    Column("records_processed", BigInteger, nullable=False),
    Column("records_skipped", BigInteger, nullable=False),
    Column("records_failed", BigInteger, nullable=False),
    Column("started_at", DateTime(timezone=True)),
    Column("completed_at", DateTime(timezone=True)),
    Column("error_message", Text),
    Column("execution_metadata", JSONB, nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("updated_at", DateTime(timezone=True), nullable=False),
    schema="connector_metadata",
)

connector_sync_batches = Table(
    "connector_sync_batches",
    tenant_metadata,
    Column("id", PGUUID(as_uuid=True), primary_key=True),
    Column("tenant_id", String(50), nullable=False, primary_key=True),
    Column("run_id", PGUUID(as_uuid=True), nullable=False),
    Column("batch_number", Integer, nullable=False),
    Column("record_count", Integer, nullable=False),
    Column("status", String(30), nullable=False),
    Column("processing_request_id", String(255)),
    Column("acknowledged_at", DateTime(timezone=True)),
    Column("started_at", DateTime(timezone=True)),
    Column("completed_at", DateTime(timezone=True)),
    Column("error_message", Text),
    Column("created_at", DateTime(timezone=True), nullable=False),
    schema="connector_metadata",
)

connector_sync_checkpoints = Table(
    "connector_sync_checkpoints",
    tenant_metadata,
    Column("tenant_id", String(50), nullable=False, primary_key=True),
    Column("resource_id", PGUUID(as_uuid=True), nullable=False, primary_key=True),
    Column("extraction_revision", BigInteger, nullable=False),
    Column("extraction_hash", String(64)),
    Column("watermark", JSONB),
    Column("primary_key_cursor", JSONB),
    Column("object_cursor", JSONB),
    Column("last_success_run_id", PGUUID(as_uuid=True)),
    Column("last_success_at", DateTime(timezone=True)),
    Column("updated_at", DateTime(timezone=True), nullable=False),
    schema="connector_metadata",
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

access_grants = Table(
    "access_grants",
    tenant_metadata,
    Column("id", PGUUID(as_uuid=True), primary_key=True),
    Column("tenant_id", String(50), nullable=False),
    Column("principal_type", String(20), nullable=False),
    Column("principal_subject", Text, nullable=False),
    Column("resource_type", String(50), nullable=False),
    Column("resource_id", PGUUID(as_uuid=True)),
    Column("resource_key", Text),
    Column("legal_entity_code", String(100)),
    Column("project_id", PGUUID(as_uuid=True)),
    Column("role", String(50), nullable=False),
    Column("permissions", ARRAY(Text), nullable=False),
    Column("valid_from", DateTime(timezone=True), nullable=False),
    Column("valid_until", DateTime(timezone=True)),
    Column("granted_by", Text),
    Column("revoked_at", DateTime(timezone=True)),
    Column("revoked_by", Text),
    Column("created_at", DateTime(timezone=True), nullable=False),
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


class ManagementActionCreateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    description: str | None = Field(default=None, max_length=4000)
    owner_subject: str | None = Field(default=None, max_length=255)
    owner_unit: str | None = Field(default=None, max_length=100)
    priority: Literal["low", "medium", "high", "critical"] = "medium"
    due_at: datetime | None = None
    source_ref: dict[str, Any] = Field(default_factory=dict)

    @field_validator("title")
    @classmethod
    def clean_management_action_title(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Action title cannot be blank.")
        return cleaned

    @field_validator("owner_subject", "owner_unit")
    @classmethod
    def clean_optional_management_action_owner(
        cls,
        value: str | None,
    ) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class ManagementActionUpdateRequest(BaseModel):
    status: Literal["open", "assigned", "in_progress", "blocked", "resolved", "cancelled"]
    title: str | None = Field(default=None, min_length=1, max_length=300)
    description: str | None = Field(default=None, max_length=4000)
    owner_subject: str | None = Field(default=None, max_length=255)
    owner_unit: str | None = Field(default=None, max_length=100)
    priority: Literal["low", "medium", "high", "critical"] | None = None
    due_at: datetime | None = None
    resolution: str | None = Field(default=None, max_length=4000)

    @field_validator("title")
    @classmethod
    def clean_management_action_update_title(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Action title cannot be blank.")
        return cleaned

    @field_validator("owner_subject", "owner_unit")
    @classmethod
    def clean_management_action_update_owner(
        cls,
        value: str | None,
    ) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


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


class DataManagementModel(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
        populate_by_name=True,
    )

    @model_validator(mode="before")
    @classmethod
    def reject_tenant_id(cls, value: Any) -> Any:
        if isinstance(value, dict) and "tenant_id" in value:
            raise ValueError("tenant_id cannot be supplied.")
        return value

    @field_validator("owner_unit", check_fields=False)
    @classmethod
    def normalize_owner_unit(cls, value: str | None) -> str | None:
        return _canonical_responsible_role(value)


RESPONSIBLE_TEAM_ALIASES = {
    "Executive Office": "CEO / Executive",
    "Khối Kinh doanh": "Sales",
    "Khối Đầu tư": "CEO / Executive",
    "Khối Đầu tư & Kinh doanh": "Business Director",
    "Khối Tài chính": "Finance",
    "Ban Quản lý Dự án": "Business Director",
    "Pháp chế": "Legal & Compliance",
}


def _canonical_responsible_role(value: str | None) -> str | None:
    if value is None:
        return None
    clean = value.strip()
    if not clean:
        raise ValueError("Responsible team cannot be empty.")
    canonical = RESPONSIBLE_TEAM_ALIASES.get(clean)
    if canonical is None:
        canonical = next(
            (
                role
                for role in EXECUTIVE_ROLE_ORDER
                if role.casefold() == clean.casefold()
            ),
            None,
        )
    if canonical is None:
        allowed = ", ".join(EXECUTIVE_ROLE_ORDER)
        raise ValueError(f"Responsible team must be a user role: {allowed}.")
    return canonical


KnowledgeSourceTypeValue = Literal[
    "book_summary",
    "ebook",
    "report_analytics",
    "uploaded_document",
    "web_page",
    "research_paper",
    "knowledge_base_article",
    "textbook",
    "white_paper",
    "news_article",
    "manual",
    "faq",
    "policy_document",
    "course_lecture",
    "presentation_slides",
    "property_listing",
    "project_brochure",
    "floor_plan",
    "property_valuation",
    "market_analysis",
    "sales_contract",
    "lease_agreement",
    "zoning_approval",
    "construction_spec",
    "handover_document",
    "hotel_property_profile",
    "room_inventory",
    "travel_itinerary",
    "tour_package",
    "reservation_policy",
    "guest_review",
    "hospitality_sop",
    "destination_guide",
    "homestay_guesthouse_profile",
    "restaurant_profile",
    "cafe_bar_profile",
    "banquet_service",
    "travel_agency_profile",
    "travel_transport",
    "amusement_park_profile",
    "spa_wellness_profile",
    "cruise_profile",
    "event_service",
    "course_syllabus",
    "lesson_plan",
    "lecture_notes",
    "exam_paper",
    "student_handbook",
    "admissions_guide",
    "curriculum",
    "training_material",
    "dataset",
    "code_repository",
    "api_documentation",
    "system_log",
    "conversation_log",
    "meeting_transcript",
    "social_media_post",
    "image",
    "video_transcript",
    "audio_transcript",
    "other",
]


class KnowledgeSourceCreateRequest(DataManagementModel):
    name: str = Field(min_length=1, max_length=500)
    summary: str | None = Field(default=None, max_length=500)
    source_type: KnowledgeSourceTypeValue = "other"
    code_name: str | None = Field(default=None, min_length=1, max_length=50)
    uri: str | None = None
    public_slug: str | None = Field(default=None, min_length=2, max_length=120)
    qr_enabled: bool = True
    qr_label: str | None = Field(default=None, max_length=255)
    visibility_scope: Literal["internal"] = "internal"
    owner_unit: str | None = None
    effective_from: datetime | None = None
    effective_until: datetime | None = None
    source_record_id: str | None = None
    legal_entity_code: str | None = Field(default=None, max_length=100)
    project_id: UUID | None = None
    opportunity_id: UUID | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)

    @field_validator("public_slug")
    @classmethod
    def normalize_public_slug(cls, value: str | None) -> str | None:
        if value is None:
            return None
        slug = value.strip().lower()
        if not slug or not all(character.isalnum() or character in "-_" for character in slug):
            raise ValueError("Public slug may contain only letters, numbers, '_' and '-'.")
        return slug

    @model_validator(mode="after")
    def validate_effectivity(self):
        if (
            self.effective_from is not None
            and self.effective_until is not None
            and self.effective_until <= self.effective_from
        ):
            raise ValueError("effective_until must be later than effective_from.")
        if self.summary is not None:
            self.summary = self.summary.strip()
            if not self.summary:
                raise ValueError("summary cannot be blank.")
        else:
            self.summary = self.name.strip()
        return self


class KnowledgeSourceUpdateRequest(DataManagementModel):
    name: str | None = Field(default=None, min_length=1, max_length=500)
    summary: str | None = Field(default=None, max_length=500)
    source_type: KnowledgeSourceTypeValue | None = None
    code_name: str | None = Field(default=None, min_length=1, max_length=50)
    uri: str | None = None
    public_slug: str | None = Field(default=None, min_length=2, max_length=120)
    qr_enabled: bool | None = None
    qr_label: str | None = Field(default=None, max_length=255)
    visibility_scope: Literal["internal"] | None = None
    owner_unit: str | None = None
    effective_from: datetime | None = None
    effective_until: datetime | None = None
    source_record_id: str | None = None
    legal_entity_code: str | None = Field(default=None, max_length=100)
    project_id: UUID | None = None
    opportunity_id: UUID | None = None
    metadata: dict[str, Any] | None = None

    @field_validator("public_slug")
    @classmethod
    def normalize_public_slug(cls, value: str | None) -> str | None:
        if value is None:
            return None
        slug = value.strip().lower()
        if not slug or not all(character.isalnum() or character in "-_" for character in slug):
            raise ValueError("Public slug may contain only letters, numbers, '_' and '-'.")
        return slug

    @model_validator(mode="after")
    def validate_update(self):
        if not self.model_fields_set:
            raise ValueError("At least one knowledge source field is required.")
        if "summary" in self.model_fields_set and (
            self.summary is None or not self.summary.strip()
        ):
            raise ValueError("summary cannot be blank.")
        if self.summary is not None:
            self.summary = self.summary.strip()
        required = {"name", "source_type", "visibility_scope"} & self.model_fields_set
        if any(getattr(self, field) is None for field in required):
            raise ValueError("Required knowledge source fields cannot be null.")
        if (
            self.effective_from is not None
            and self.effective_until is not None
            and self.effective_until <= self.effective_from
        ):
            raise ValueError("effective_until must be later than effective_from.")
        return self


class LegalEntityCreateRequest(DataManagementModel):
    legal_entity_code: str = Field(min_length=1, max_length=100)
    legal_name: str = Field(min_length=1)
    trading_name: str | None = None
    registration_number: str | None = Field(default=None, max_length=100)
    tax_code: str | None = Field(default=None, max_length=100)
    country: str = Field(default="VN", min_length=1, max_length=100)
    timezone: str = Field(
        default="Asia/Ho_Chi_Minh", min_length=1, max_length=100
    )
    default_currency: str = Field(default="VND", min_length=3, max_length=10)
    parent_legal_entity_code: str | None = Field(default=None, max_length=100)
    status: LegalEntityStatus = LegalEntityStatus.ACTIVE
    metadata: dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_parent(self):
        if self.parent_legal_entity_code == self.legal_entity_code:
            raise ValueError(
                "A legal entity cannot reference itself as its parent."
            )
        return self


class LegalEntityUpdateRequest(DataManagementModel):
    legal_entity_code: str | None = Field(default=None, min_length=1, max_length=100)
    legal_name: str | None = Field(default=None, min_length=1)
    trading_name: str | None = None
    registration_number: str | None = Field(default=None, max_length=100)
    tax_code: str | None = Field(default=None, max_length=100)
    country: str | None = Field(default=None, min_length=1, max_length=100)
    timezone: str | None = Field(default=None, min_length=1, max_length=100)
    default_currency: str | None = Field(
        default=None, min_length=3, max_length=10
    )
    parent_legal_entity_code: str | None = Field(default=None, max_length=100)
    status: LegalEntityStatus | None = None
    metadata: dict[str, Any] | None = None

    @model_validator(mode="after")
    def require_update(self):
        if not self.model_fields_set:
            raise ValueError("At least one legal entity field is required.")
        required = {
            "legal_entity_code",
            "legal_name",
            "country",
            "timezone",
            "default_currency",
            "status",
        } & self.model_fields_set
        if any(getattr(self, field) is None for field in required):
            raise ValueError("Required legal entity fields cannot be null.")
        return self


class ProjectCreateRequest(DataManagementModel):
    project_code: str = Field(min_length=1, max_length=100)
    legal_entity_code: str | None = Field(default=None, max_length=100)
    name: str = Field(min_length=1)
    project_type: str | None = Field(default=None, max_length=50)
    status: ProjectStatus = ProjectStatus.DRAFT
    address: str | None = None
    district: str | None = None
    city: str | None = None
    region_id: str | None = None
    latitude: Decimal | None = Field(default=None, ge=-90, le=90)
    longitude: Decimal | None = Field(default=None, ge=-180, le=180)
    description: str | None = None
    attributes: dict[str, Any] = Field(default_factory=dict)
    sales_approval_status: SalesApprovalStatus = SalesApprovalStatus.DRAFT
    published_at: datetime | None = None
    source_system: str | None = None
    source_record_id: str | None = None
    source_updated_at: datetime | None = None

    @model_validator(mode="after")
    def validate_coordinates(self):
        if (self.latitude is None) != (self.longitude is None):
            raise ValueError("latitude and longitude must be provided together.")
        return self


class ProjectUpdateRequest(DataManagementModel):
    project_code: str | None = Field(default=None, min_length=1, max_length=100)
    legal_entity_code: str | None = Field(default=None, max_length=100)
    name: str | None = Field(default=None, min_length=1)
    project_type: str | None = Field(default=None, max_length=50)
    status: ProjectStatus | None = None
    address: str | None = None
    district: str | None = None
    city: str | None = None
    region_id: str | None = None
    latitude: Decimal | None = Field(default=None, ge=-90, le=90)
    longitude: Decimal | None = Field(default=None, ge=-180, le=180)
    description: str | None = None
    attributes: dict[str, Any] | None = None
    sales_approval_status: SalesApprovalStatus | None = None
    published_at: datetime | None = None
    source_system: str | None = None
    source_record_id: str | None = None
    source_updated_at: datetime | None = None

    @model_validator(mode="after")
    def validate_update(self):
        if not self.model_fields_set:
            raise ValueError("At least one project field is required.")
        required = {
            "project_code",
            "name",
            "status",
            "sales_approval_status",
        } & self.model_fields_set
        if any(getattr(self, field) is None for field in required):
            raise ValueError("Required project fields cannot be null.")
        coordinate_fields = {"latitude", "longitude"} & self.model_fields_set
        if coordinate_fields and len(coordinate_fields) != 2:
            raise ValueError("latitude and longitude must be updated together.")
        return self


class MetricCreateRequest(DataManagementModel):
    metric_code: str = Field(min_length=1, max_length=100)
    name: str = Field(min_length=1)
    category: str | None = Field(default=None, max_length=50)
    unit: str | None = Field(default=None, max_length=30)
    direction: Literal["higher", "lower", "target", "none"] | None = None
    aggregation_rule: dict[str, Any] = Field(default_factory=dict)
    freshness_sla_minutes: int | None = Field(default=None, gt=0)
    owner_unit: str = Field(min_length=1)
    source_systems: list[str] = Field(default_factory=list)
    status: Literal["draft", "active", "retired"] = "active"
    version: int = Field(default=1, ge=1)

    @field_validator("source_systems")
    @classmethod
    def normalize_source_systems(cls, value: list[str]) -> list[str]:
        return list(dict.fromkeys(
            item.strip() for item in value if item and item.strip()
        ))

    @field_validator("aggregation_rule")
    @classmethod
    def validate_aggregation_rule(cls, value: dict[str, Any]) -> dict[str, Any]:
        return _validated_metric_aggregation_rule(value)


class MetricUpdateRequest(DataManagementModel):
    expected_version: int = Field(
        ge=1, validation_alias=AliasChoices("expected_version", "version")
    )
    metric_code: str | None = Field(default=None, min_length=1, max_length=100)
    name: str | None = Field(default=None, min_length=1)
    category: str | None = Field(default=None, max_length=50)
    unit: str | None = Field(default=None, max_length=30)
    direction: Literal["higher", "lower", "target", "none"] | None = None
    aggregation_rule: dict[str, Any] | None = None
    freshness_sla_minutes: int | None = Field(default=None, gt=0)
    owner_unit: str | None = None
    source_systems: list[str] | None = None
    status: Literal["draft", "active", "retired"] | None = None

    @field_validator("source_systems")
    @classmethod
    def normalize_source_systems(
        cls, value: list[str] | None
    ) -> list[str] | None:
        if value is None:
            return None
        return list(dict.fromkeys(
            item.strip() for item in value if item and item.strip()
        ))

    @field_validator("aggregation_rule")
    @classmethod
    def validate_aggregation_rule(
        cls, value: dict[str, Any] | None
    ) -> dict[str, Any] | None:
        return value if value is None else _validated_metric_aggregation_rule(value)

    @model_validator(mode="after")
    def require_update(self):
        if self.model_fields_set <= {"expected_version"}:
            raise ValueError("At least one metric field is required.")
        required = {
            "metric_code",
            "name",
            "status",
            "owner_unit",
        } & self.model_fields_set
        if any(getattr(self, field) is None for field in required):
            raise ValueError("Required metric fields cannot be null.")
        return self


def _validated_metric_aggregation_rule(
    rule: dict[str, Any],
) -> dict[str, Any]:
    aggregation = rule.get("aggregation")
    if aggregation is not None and (
        not isinstance(aggregation, str) or not aggregation.strip()
    ):
        raise ValueError("aggregation must be a non-empty string.")
    timezone = rule.get("timezone")
    if timezone is not None and (
        not isinstance(timezone, str) or not timezone.strip()
    ):
        raise ValueError("timezone must be a non-empty string.")
    grain = rule.get("grain")
    if grain is not None and (
        not isinstance(grain, list)
        or not grain
        or any(not isinstance(item, str) or not item.strip() for item in grain)
    ):
        raise ValueError("grain must contain at least one non-empty string.")
    missing_is_zero = rule.get("missing_is_zero")
    if missing_is_zero is not None and not isinstance(missing_is_zero, bool):
        raise ValueError("missing_is_zero must be a boolean.")
    return rule


class UnitCreateRequest(DataManagementModel):
    project_id: UUID
    unit_code: str = Field(min_length=1, max_length=100)
    block_code: str | None = Field(default=None, max_length=50)
    floor_number: int | None = None
    unit_type: str | None = Field(default=None, max_length=50)
    bedroom_count: int | None = Field(default=None, ge=0, le=32767)
    bathroom_count: int | None = Field(default=None, ge=0, le=32767)
    net_area_m2: Decimal | None = Field(default=None, gt=0)
    gross_area_m2: Decimal | None = Field(default=None, gt=0)
    orientation: str | None = None
    view_description: str | None = None
    address: str | None = None
    district: str | None = None
    city: str | None = None
    latitude: Decimal | None = Field(default=None, ge=-90, le=90)
    longitude: Decimal | None = Field(default=None, ge=-180, le=180)
    list_price: Decimal | None = Field(default=None, ge=0)
    currency: str = Field(default="VND", min_length=3, max_length=10)
    price_version: int = Field(default=1, ge=1)
    inventory_status: UnitInventoryStatus = UnitInventoryStatus.DRAFT
    status_as_of: datetime = Field(
        default_factory=lambda: datetime.now().astimezone()
    )
    is_public: bool = False
    attributes: dict[str, Any] = Field(default_factory=dict)
    source_system: str | None = None
    source_record_id: str | None = None
    source_updated_at: datetime | None = None

    @model_validator(mode="after")
    def validate_coordinates(self):
        if (self.latitude is None) != (self.longitude is None):
            raise ValueError("latitude and longitude must be provided together.")
        return self


class UnitUpdateRequest(DataManagementModel):
    expected_version: int = Field(
        ge=1, validation_alias=AliasChoices("expected_version", "version")
    )
    project_id: UUID | None = None
    unit_code: str | None = Field(default=None, min_length=1, max_length=100)
    block_code: str | None = Field(default=None, max_length=50)
    floor_number: int | None = None
    unit_type: str | None = Field(default=None, max_length=50)
    bedroom_count: int | None = Field(default=None, ge=0, le=32767)
    bathroom_count: int | None = Field(default=None, ge=0, le=32767)
    net_area_m2: Decimal | None = Field(default=None, gt=0)
    gross_area_m2: Decimal | None = Field(default=None, gt=0)
    orientation: str | None = None
    view_description: str | None = None
    address: str | None = None
    district: str | None = None
    city: str | None = None
    latitude: Decimal | None = Field(default=None, ge=-90, le=90)
    longitude: Decimal | None = Field(default=None, ge=-180, le=180)
    list_price: Decimal | None = Field(default=None, ge=0)
    currency: str | None = Field(default=None, min_length=3, max_length=10)
    price_version: int | None = Field(default=None, ge=1)
    inventory_status: UnitInventoryStatus | None = None
    status_as_of: datetime | None = None
    is_public: bool | None = None
    attributes: dict[str, Any] | None = None
    source_system: str | None = None
    source_record_id: str | None = None
    source_updated_at: datetime | None = None

    @model_validator(mode="after")
    def require_update(self):
        if self.model_fields_set <= {"expected_version"}:
            raise ValueError("At least one unit field is required.")
        required = {
            "project_id",
            "unit_code",
            "currency",
            "price_version",
            "inventory_status",
            "status_as_of",
            "is_public",
        } & self.model_fields_set
        if any(getattr(self, field) is None for field in required):
            raise ValueError("Required unit fields cannot be null.")
        coordinate_fields = {"latitude", "longitude"} & self.model_fields_set
        if coordinate_fields and len(coordinate_fields) != 2:
            raise ValueError("latitude and longitude must be updated together.")
        return self


class OpportunityCreateRequest(DataManagementModel):
    project_id: UUID | None = None
    opportunity_code: str = Field(min_length=1, max_length=100)
    legal_entity_code: str = Field(min_length=1, max_length=100)
    name: str = Field(min_length=1)
    address: str = Field(min_length=1)
    latitude: Decimal | None = Field(default=None, ge=-90, le=90)
    longitude: Decimal | None = Field(default=None, ge=-180, le=180)
    land_area_m2: Decimal | None = Field(default=None, gt=0)
    asking_price: Decimal | None = Field(default=None, ge=0)
    currency: str = Field(default="VND", min_length=3, max_length=10)
    owner_subject: str = Field(min_length=1)
    owner_unit: str = Field(min_length=1)
    status: OpportunityStatus = OpportunityStatus.NEW
    verification_status: OpportunityVerificationStatus = (
        OpportunityVerificationStatus.UNVERIFIED
    )
    source_system: str | None = None
    source_record_id: str | None = None
    attributes: dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_coordinates(self):
        if (self.latitude is None) != (self.longitude is None):
            raise ValueError("latitude and longitude must be provided together.")
        return self


class OpportunityUpdateRequest(DataManagementModel):
    project_id: UUID | None = None
    opportunity_code: str | None = Field(
        default=None, min_length=1, max_length=100
    )
    legal_entity_code: str | None = Field(
        default=None, min_length=1, max_length=100
    )
    name: str | None = Field(default=None, min_length=1)
    address: str | None = Field(default=None, min_length=1)
    latitude: Decimal | None = Field(default=None, ge=-90, le=90)
    longitude: Decimal | None = Field(default=None, ge=-180, le=180)
    land_area_m2: Decimal | None = Field(default=None, gt=0)
    asking_price: Decimal | None = Field(default=None, ge=0)
    currency: str | None = Field(default=None, min_length=3, max_length=10)
    owner_subject: str | None = Field(default=None, min_length=1)
    owner_unit: str | None = Field(default=None, min_length=1)
    status: OpportunityStatus | None = None
    verification_status: OpportunityVerificationStatus | None = None
    source_system: str | None = None
    source_record_id: str | None = None
    attributes: dict[str, Any] | None = None

    @model_validator(mode="after")
    def require_update(self):
        if not self.model_fields_set:
            raise ValueError("At least one opportunity field is required.")
        required = {
            "opportunity_code",
            "legal_entity_code",
            "name",
            "address",
            "currency",
            "owner_subject",
            "owner_unit",
            "status",
            "verification_status",
        } & self.model_fields_set
        if any(getattr(self, field) is None for field in required):
            raise ValueError("Required opportunity fields cannot be null.")
        coordinate_fields = {"latitude", "longitude"} & self.model_fields_set
        if coordinate_fields and len(coordinate_fields) != 2:
            raise ValueError("latitude and longitude must be updated together.")
        return self


class CustomerProfileCreateRequest(DataManagementModel):
    cdp_profile_id: str = Field(min_length=1, max_length=50)
    full_name: str | None = Field(default=None, max_length=255)
    email: str | None = Field(default=None, max_length=255)
    phone: str | None = Field(default=None, max_length=100)
    country: str | None = Field(default=None, max_length=100)
    age: int | None = Field(default=None, ge=0, le=130)
    gender: str | None = Field(default=None, max_length=50)
    preferred_language: str | None = Field(default=None, max_length=20)
    profile_kind: Literal[
        "customer", "lead", "partner", "employee", "anonymous"
    ] = "customer"
    profile_status: Literal[
        "active", "inactive", "archived", "blocked"
    ] = "active"
    last_contact_at: datetime | None = None
    data_classification: Literal[
        "public", "internal", "confidential", "restricted"
    ] = "confidential"
    metadata: dict[str, Any] = Field(default_factory=dict)

    @field_validator("cdp_profile_id")
    @classmethod
    def normalize_profile_id(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("cdp_profile_id must not be blank.")
        return value.strip()


class CustomerProfileUpdateRequest(DataManagementModel):
    cdp_profile_id: str | None = Field(
        default=None, exclude=True, max_length=50
    )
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
    last_contact_at: datetime | None = None
    data_classification: Literal[
        "public", "internal", "confidential", "restricted"
    ] | None = None
    metadata: dict[str, Any] | None = None

    @model_validator(mode="after")
    def require_update(self):
        effective_fields = self.model_fields_set - {"cdp_profile_id"}
        if not effective_fields:
            raise ValueError("At least one profile field is required.")
        required = {
            "profile_kind",
            "profile_status",
            "data_classification",
        } & effective_fields
        if any(getattr(self, field) is None for field in required):
            raise ValueError("Required customer profile fields cannot be null.")
        return self


class CustomerProfileDeleteRequest(BaseModel):
    confirmation: Literal["delete"]


class DataImportResult(BaseModel):
    resource: str
    imported: int
    items: list[dict[str, Any]] = Field(default_factory=list)


class LegalEntityRelationshipSummary(BaseModel):
    entity: dict[str, Any]
    parent: dict[str, Any] | None = None
    subsidiaries: list[dict[str, Any]] = Field(default_factory=list)
    projects: list[dict[str, Any]] = Field(default_factory=list)
    opportunities: list[dict[str, Any]] = Field(default_factory=list)
    metrics: dict[str, int | float] = Field(default_factory=dict)


EnterpriseAgentType = Literal[
    "executive_overview",
    "sales_project_performance",
    "projects_inventory",
    "unit_inventory",
    "investment_deals",
    "legal_entities",
    "business_kpis",
    "profiles",
    "surveys",
]
EnterpriseDataSourceId = Literal[
    "projects",
    "units",
    "investment_deals",
    "business_kpis",
    "customer_profile",
    "surveys",
]
ExecutiveRole = Literal[
    "Super Admin",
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
]
EXECUTIVE_ROLE_DEFAULT_VIEWS: dict[ExecutiveRole, frozenset[str]] = {
    "Super Admin": frozenset({
        "enterprise-chat", "work-runs", "overview", "executive-brief",
        "investment-pipeline", "project-performance", "legal-entities",
        "projects", "units", "opportunities", "metrics", "knowledge-sources",
        "customer-profiles", "surveys", "audit-events", "user-management",
    }),
    "CEO / Executive": frozenset({
        "enterprise-chat", "work-runs", "overview", "executive-brief",
        "investment-pipeline", "project-performance", "legal-entities",
        "projects", "units", "opportunities", "metrics", "knowledge-sources",
        "customer-profiles", "surveys", "audit-events", "user-management",
    }),
    "Business Director": frozenset({
        "enterprise-chat", "work-runs", "overview", "executive-brief",
        "investment-pipeline", "project-performance", "projects", "units",
        "opportunities", "metrics", "knowledge-sources", "customer-profiles",
        "surveys", "audit-events",
    }),
    "Sales": frozenset({
        "enterprise-chat", "work-runs", "overview", "executive-brief",
        "project-performance", "projects", "units", "metrics",
        "knowledge-sources", "customer-profiles", "surveys",
    }),
    "PR, Branding & Marketing": frozenset({
        "enterprise-chat", "overview", "project-performance", "projects",
        "metrics", "knowledge-sources", "customer-profiles", "surveys",
    }),
    "HR": frozenset({
        "enterprise-chat", "work-runs", "overview", "knowledge-sources",
        "surveys", "audit-events", "user-management",
    }),
    "IT & Security": frozenset({
        "work-runs", "overview", "audit-events", "user-management",
    }),
    "Finance": frozenset({
        "enterprise-chat", "overview", "executive-brief",
        "investment-pipeline", "project-performance", "projects",
        "opportunities", "metrics", "knowledge-sources", "audit-events",
    }),
    "Accounting": frozenset({
        "overview", "project-performance", "projects", "units",
        "opportunities", "metrics", "knowledge-sources", "audit-events",
    }),
    "Legal & Compliance": frozenset({
        "enterprise-chat", "work-runs", "overview", "executive-brief",
        "investment-pipeline", "project-performance", "legal-entities",
        "projects", "units", "opportunities", "knowledge-sources",
        "audit-events",
    }),
    "Office Administration": frozenset({
        "overview", "projects", "units", "knowledge-sources", "surveys",
    }),
    "Business Partner": frozenset({
        "enterprise-chat", "project-performance", "projects", "units",
        "opportunities", "knowledge-sources", "surveys",
    }),
}
EXECUTIVE_ROLE_DEFAULT_MANAGE: dict[ExecutiveRole, frozenset[str]] = {
    "Super Admin": EXECUTIVE_ROLE_DEFAULT_VIEWS["Super Admin"],
    "CEO / Executive": EXECUTIVE_ROLE_DEFAULT_VIEWS["CEO / Executive"],
    "Business Director": frozenset({
        "projects", "units", "opportunities", "metrics", "knowledge-sources",
        "customer-profiles", "surveys",
    }),
    "Sales": frozenset({
        "projects", "units", "customer-profiles",
    }),
    "PR, Branding & Marketing": frozenset(),
    "HR": frozenset({
        "user-management",
    }),
    "IT & Security": frozenset({
        "user-management",
    }),
    "Finance": frozenset({"metrics"}),
    "Accounting": frozenset(),
    "Legal & Compliance": frozenset({
        "legal-entities", "knowledge-sources",
    }),
    "Office Administration": frozenset(),
    "Business Partner": frozenset(),
}
KNOWLEDGE_APPROVER_ROLES: frozenset[ExecutiveRole] = frozenset({
    "Super Admin",
    "CEO / Executive",
    "Business Director",
    "Legal & Compliance",
})
EXECUTIVE_VIEW_ROLES: dict[str, frozenset[ExecutiveRole]] = {
    entity: frozenset(
        cast(ExecutiveRole, role)
        for role in EXECUTIVE_ROLE_ORDER
        if entity in EXECUTIVE_ROLE_DEFAULT_VIEWS[cast(ExecutiveRole, role)]
    )
    for entity in frozenset().union(*EXECUTIVE_ROLE_DEFAULT_VIEWS.values())
}
EXECUTIVE_PERMISSION_ENTITIES = frozenset(EXECUTIVE_VIEW_ROLES)
PRIVILEGED_EXECUTIVE_ROLES: frozenset[ExecutiveRole] = frozenset({
    "Super Admin",
    "CEO / Executive",
})


def default_executive_permissions(
    role: ExecutiveRole,
) -> dict[str, dict[str, bool]]:
    permissions: dict[str, dict[str, bool]] = {}
    canonical_role = normalize_executive_role(role)
    if canonical_role is None:
        raise ValueError(f"Unknown executive role: {role}.")
    for entity in EXECUTIVE_PERMISSION_ENTITIES:
        can_view = entity in EXECUTIVE_ROLE_DEFAULT_VIEWS[canonical_role]
        can_manage = (
            can_view
            and entity in EXECUTIVE_ROLE_DEFAULT_MANAGE[canonical_role]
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
    defaults = default_executive_permissions(role)
    normalized = {entity: dict(actions) for entity, actions in defaults.items()}
    legacy_permission_payload = (
        isinstance(permissions, dict)
        and "customer-profiles" not in permissions
        and all(
            permissions.get(entity, {}).get("manage") is False
            for entity in ("legal-entities", "projects", "units", "opportunities")
        )
    )
    for entity, actions in (permissions or {}).items():
        if entity not in EXECUTIVE_PERMISSION_ENTITIES:
            raise ValueError(f"Unknown dashboard permission entity: {entity}.")
        if not isinstance(actions, dict):
            raise ValueError(f"Permissions for {entity} must be an object.")
        view = bool(actions.get("view", normalized[entity]["view"]))
        manage = bool(actions.get("manage", normalized[entity]["manage"]))
        if legacy_permission_payload and entity in {
            "legal-entities",
            "projects",
            "units",
            "opportunities",
        }:
            manage = defaults[entity]["manage"]
        normalized[entity] = {
            "view": view,
            "manage": manage and view,
        }
    canonical_role = normalize_executive_role(role)
    if canonical_role in PRIVILEGED_EXECUTIVE_ROLES:
        return {
            entity: {"view": True, "manage": True}
            for entity in EXECUTIVE_PERMISSION_ENTITIES
        }
    return normalized


def normalize_executive_role(role: str) -> ExecutiveRole | None:
    normalized = EXECUTIVE_ROLE_ALIASES.get(
        role.strip().casefold(), role.strip()
    )
    if normalized not in EXECUTIVE_ROLE_ORDER:
        return None
    return cast(ExecutiveRole, normalized)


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
            and default_executive_permissions(role)
            .get(view, {})
            .get(action, False)
        )
    return bool(identity.permissions.get(view, {}).get(action, False))


class EnterpriseChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=4000)
    language: Literal["en", "vi"] = "en"
    agent_type: EnterpriseAgentType | Literal["auto"] = "auto"
    role: str | None = None
    source_ids: list[UUID] = Field(default_factory=list, max_length=100)
    data_source_ids: list[EnterpriseDataSourceId] = Field(
        default_factory=list, max_length=6
    )
    question_id: str | None = Field(default=None, max_length=100)

    @field_validator("role")
    @classmethod
    def normalize_role(cls, value: str | None) -> ExecutiveRole | None:
        if value is None:
            return None
        normalized = normalize_executive_role(value)
        if normalized is None:
            raise ValueError("Unknown executive role.")
        return normalized


class PublicKnowledgeChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=4000)
    language: Literal["en", "vi"] = "vi"


class PublicKnowledgeChatResponse(BaseModel):
    source_id: UUID
    source_name: str
    question: str
    answer: str
    evidence: list["EnterpriseChatEvidence"] = Field(default_factory=list)
    generated_at: datetime


class EnterpriseChatEvidence(BaseModel):
    reference: str
    kind: Literal["knowledge", "record"]
    title: str
    resource: str | None = None
    record_id: str | None = None
    source_uri: str | None = None
    snippet: str = Field(max_length=500)
    lineage: dict[str, Any] = Field(default_factory=dict)


class EntityResolutionSummary(BaseModel):
    optimized_question: str
    primary_entity: dict[str, Any] | None = None
    entities: list[dict[str, Any]] = Field(default_factory=list)
    knowledge_sources: list[dict[str, Any]] = Field(default_factory=list)
    ambiguous: bool = False


class EnterpriseChatResponse(BaseModel):
    tenant_id: str
    question: str
    agent_type: EnterpriseAgentType
    answer: str
    evidence: list[EnterpriseChatEvidence] = Field(default_factory=list)
    entity_resolution: EntityResolutionSummary | None = None
    generated_at: datetime


class ExecutiveQuestionPreferences(BaseModel):
    pinned_ids: list[str] = Field(default_factory=list, max_length=100)
    expanded_domains: list[str] = Field(default_factory=list, max_length=20)
