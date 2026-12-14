import hashlib
import json
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, AsyncGenerator, Callable, Mapping, Sequence, cast as type_cast
from uuid import UUID, uuid5, NAMESPACE_URL

from sqlalchemy import (
    ColumnElement,
    String,
    and_,
    cast,
    delete,
    exists,
    func,
    insert,
    or_,
    select,
    text,
    update,
)
from sqlalchemy.engine import CursorResult, URL, make_url
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from uuid6 import uuid7

from leoai.infrastructure.database import DATABASE_URL, DEFAULT_EMBED_DIM, to_pgvector
from leobot_apps.main_config import CHAT_HISTORY_RETENTION_DAYS
from leoai.enterprise.data.enterprise_data_query import EnterpriseAnalyticsQuery
from leoai.surveys.models import customer_survey_responses, customer_surveys
from leoai.enterprise.errors import (
    TenantKnowledgeConflictError,
    TenantKnowledgeNotFoundError,
    TenantKnowledgeValidationError,
)
from leoai.enterprise.models import (
    ai_work_runs,
    access_grants,
    business_metric_definitions,
    business_metric_values,
    domain_audit_events,
    executive_briefs,
    investment_reports,
    investment_scenarios,
    investment_opportunities,
    knowledge_chunks,
    knowledge_sources,
    legal_entities,
    management_actions,
    real_estate_projects,
    real_estate_units,
    LegalEntityStatus,
    OpportunityStatus,
    OpportunityVerificationStatus,
    ProjectStatus,
    SalesApprovalStatus,
    UnitInventoryStatus,
)


MAX_FILTERS = 12
MAX_FILTER_LENGTH = 200

OVERVIEW_COUNTS_SQL = text(
    """
    SELECT
        (SELECT count(*) FROM legal_entities
         WHERE tenant_id = :tenant_id) AS legal_entities,
        (SELECT count(*) FROM real_estate_projects
         WHERE tenant_id = :tenant_id) AS projects,
        (SELECT count(*) FROM real_estate_units
         WHERE tenant_id = :tenant_id) AS units,
        (SELECT count(*) FROM real_estate_units
         WHERE tenant_id = :tenant_id
           AND inventory_status IN ('available', 'hold')) AS active_units,
        (SELECT count(*) FROM investment_opportunities
         WHERE tenant_id = :tenant_id) AS investment_opportunities,
        (SELECT count(*) FROM customer_surveys
         WHERE tenant_id = :tenant_id) AS surveys,
        (SELECT count(*) FROM customer_profile
         WHERE tenant_id = :tenant_id) AS customer_profiles
    """
)

OVERVIEW_KNOWLEDGE_GOVERNANCE_SQL = text(
    """
    SELECT
        approval_status,
        visibility_scope,
        status,
        GROUPING(approval_status)::int AS grouping_approval,
        GROUPING(visibility_scope)::int AS grouping_visibility,
        GROUPING(status)::int AS grouping_status,
        count(*) AS row_count
    FROM knowledge_sources
    WHERE tenant_id = :tenant_id
    GROUP BY GROUPING SETS (
        (approval_status),
        (visibility_scope),
        (status)
    )
    """
)

OVERVIEW_KNOWLEDGE_QUALITY_SQL = text(
    """
    SELECT
        count(*) AS source_count,
        coalesce(sum(chunk_count), 0) AS chunk_count,
        count(*) FILTER (
            WHERE source_record_id IS NOT NULL
              AND content_version > 0
        ) AS versioned,
        count(*) FILTER (
            WHERE effective_from IS NOT NULL
               OR effective_until IS NOT NULL
        ) AS effective_dated,
        count(*) FILTER (
            WHERE metadata ? 'citation_ids'
               OR metadata ? 'citations'
        ) AS with_citations,
        count(*) FILTER (
            WHERE EXISTS (
                SELECT 1
                FROM domain_audit_events AS audit
                WHERE audit.tenant_id = knowledge_sources.tenant_id
                  AND audit.entity_type = 'knowledge_sources'
                  AND audit.entity_id = knowledge_sources.id
            )
        ) AS with_audit
    FROM knowledge_sources
    WHERE tenant_id = :tenant_id
    """
)

CUSTOMER_PROFILE_PROJECT_SQL = text(
    """
    SELECT id, name
    FROM real_estate_projects
    WHERE tenant_id = :tenant_id AND id = :project_id
    """
)

CUSTOMER_PROFILE_DETAIL_SQL = text(
    """
    SELECT cp.cdp_profile_id, cp.profile_kind, cp.profile_status,
           cp.full_name, cp.email, cp.phone, cp.country, cp.age,
           cp.gender, cp.preferred_language, cp.last_contact_at,
           cp.data_classification, cp.metadata, cp.created_at,
           cp.updated_at, rp.name AS project_name
    FROM customer_profile AS cp
    LEFT JOIN real_estate_projects AS rp
      ON rp.tenant_id = cp.tenant_id
     AND rp.id::text = cp.metadata ->> 'project_id'
    WHERE cp.tenant_id = :tenant_id
      AND cp.cdp_profile_id = :cdp_profile_id
    """
)

CUSTOMER_PROFILE_ACTIVITY_SQL = text(
    """
    SELECT event_type, title, description, occurred_at, metadata
    FROM (
        SELECT 'survey'::text AS event_type,
               cs.name AS title,
               csr.response_code AS description,
               coalesce(csr.submitted_at, csr.started_at) AS occurred_at,
               jsonb_build_object(
                   'survey_id', csr.survey_id::text,
                   'response_id', csr.id::text,
                   'survey_type', cs.survey_type,
                   'status', csr.status
               ) AS metadata
        FROM customer_survey_responses AS csr
        JOIN customer_surveys AS cs
          ON cs.tenant_id = csr.tenant_id
         AND cs.id = csr.survey_id
        WHERE csr.tenant_id = :tenant_id
          AND csr.customer_profile_id = :cdp_profile_id

        UNION ALL

        SELECT CASE cm.touchpoint_id
                   WHEN 'document_agent' THEN 'document_query'
                   ELSE 'knowledge_question'
               END AS event_type,
               left(cm.message, 180) AS title,
               cm.channel AS description,
               cm.created_at AS occurred_at,
               jsonb_build_object(
                   'session_id', cm.chat_session_id,
                   'touchpoint_id', cm.touchpoint_id,
                   'intent', cm.last_intent_label
               ) AS metadata
        FROM chat_messages AS cm
        WHERE cm.tenant_id = :tenant_id
          AND cm.cdp_profile_id = :cdp_profile_id
          AND cm.role = 'user'
          AND cm.created_at >= NOW()
              - (:chat_retention_days * INTERVAL '1 day')
    ) AS profile_activity
    ORDER BY occurred_at DESC
    LIMIT 30
    """
)

RETRIEVE_ENTERPRISE_CHUNKS_SQL = text(
    """
    WITH vector_candidates AS (
        SELECT kc.tenant_id, kc.id
        FROM knowledge_chunks AS kc
        JOIN knowledge_sources AS ks
          ON ks.tenant_id = kc.tenant_id
         AND ks.id = kc.source_id
        WHERE kc.tenant_id IN (:tenant_id, 'global')
          AND ks.tenant_id IN (:tenant_id, 'global')
          AND kc.retrievable
          AND ks.is_current
          AND ks.status = 'active'
          AND ks.approval_status = 'approved'
          AND (
              (ks.tenant_id = :tenant_id
               AND ks.visibility_scope IN ('internal', 'partner', 'public'))
              OR (ks.tenant_id = 'global'
                  AND ks.visibility_scope = 'public')
          )
          AND (ks.effective_from IS NULL OR ks.effective_from <= NOW())
          AND (ks.effective_until IS NULL OR ks.effective_until >= NOW())
          AND (
              CAST(:restrict_sources AS boolean) = FALSE
              OR kc.source_id::text IN (
                  SELECT jsonb_array_elements_text(CAST(:source_ids AS jsonb))
              )
          )
        ORDER BY kc.embedding <=> CAST(:query_vector AS vector)
        LIMIT :candidate_limit
    ),
    lexical_chunk_candidates AS (
        SELECT kc.tenant_id, kc.id
        FROM knowledge_chunks AS kc
        JOIN knowledge_sources AS ks
          ON ks.tenant_id = kc.tenant_id
         AND ks.id = kc.source_id
        WHERE kc.tenant_id IN (:tenant_id, 'global')
          AND ks.tenant_id IN (:tenant_id, 'global')
          AND kc.retrievable
          AND ks.is_current
          AND ks.status = 'active'
          AND ks.approval_status = 'approved'
          AND (
              (ks.tenant_id = :tenant_id
               AND ks.visibility_scope IN ('internal', 'partner', 'public'))
              OR (ks.tenant_id = 'global'
                  AND ks.visibility_scope = 'public')
          )
          AND (ks.effective_from IS NULL OR ks.effective_from <= NOW())
          AND (ks.effective_until IS NULL OR ks.effective_until >= NOW())
          AND to_tsvector('simple', kc.content)
              @@ plainto_tsquery('simple', :search_text)
          AND (
              CAST(:restrict_sources AS boolean) = FALSE
              OR kc.source_id::text IN (
                  SELECT jsonb_array_elements_text(CAST(:source_ids AS jsonb))
              )
          )
        ORDER BY ts_rank_cd(
            to_tsvector('simple', kc.content),
            plainto_tsquery('simple', :search_text)
        ) DESC
        LIMIT :candidate_limit
    ),
    lexical_source_candidates AS (
        SELECT kc.tenant_id, kc.id
        FROM knowledge_sources AS ks
        JOIN knowledge_chunks AS kc
          ON kc.tenant_id = ks.tenant_id
         AND kc.source_id = ks.id
        WHERE ks.tenant_id IN (:tenant_id, 'global')
          AND kc.tenant_id = ks.tenant_id
          AND kc.retrievable
          AND ks.is_current
          AND ks.status = 'active'
          AND ks.approval_status = 'approved'
          AND (
              (ks.tenant_id = :tenant_id
               AND ks.visibility_scope IN ('internal', 'partner', 'public'))
              OR (ks.tenant_id = 'global'
                  AND ks.visibility_scope = 'public')
          )
          AND (ks.effective_from IS NULL OR ks.effective_from <= NOW())
          AND (ks.effective_until IS NULL OR ks.effective_until >= NOW())
          AND to_tsvector(
              'simple',
              coalesce(ks.name, '') || ' ' ||
              coalesce(ks.summary, '') || ' ' ||
              coalesce(ks.code_name, '') || ' ' ||
              coalesce(ks.metadata::text, '')
          ) @@ plainto_tsquery('simple', :search_text)
          AND (
              CAST(:restrict_sources AS boolean) = FALSE
              OR ks.id::text IN (
                  SELECT jsonb_array_elements_text(CAST(:source_ids AS jsonb))
              )
          )
        ORDER BY ts_rank_cd(
            to_tsvector(
                'simple',
                coalesce(ks.name, '') || ' ' ||
                coalesce(ks.summary, '') || ' ' ||
                coalesce(ks.code_name, '') || ' ' ||
                coalesce(ks.metadata::text, '')
            ),
            plainto_tsquery('simple', :search_text)
        ) DESC
        LIMIT :candidate_limit
    ),
    candidate_chunks AS (
        SELECT tenant_id, id FROM vector_candidates
        UNION
        SELECT tenant_id, id FROM lexical_chunk_candidates
        UNION
        SELECT tenant_id, id FROM lexical_source_candidates
    )
    SELECT
        kc.id,
        kc.source_id,
        kc.content,
        kc.chunk_sequence,
        kc.metadata,
        ks.content_version,
        ks.effective_from,
        ks.effective_until,
        ks.name AS source_name,
        ks.code_name,
        ks.source_type::text AS source_type,
        ks.uri,
        ks.updated_at,
        (kc.embedding <=> CAST(:query_vector AS vector)) AS distance,
        ts_rank_cd(
            to_tsvector(
                'simple',
                coalesce(ks.name, '') || ' ' ||
                coalesce(ks.code_name, '') || ' ' ||
                coalesce(ks.source_type::text, '') || ' ' ||
                kc.content
            ),
            plainto_tsquery('simple', :search_text)
        ) AS lexical_score
    FROM knowledge_chunks AS kc
    JOIN candidate_chunks AS candidate
      ON candidate.tenant_id = kc.tenant_id
     AND candidate.id = kc.id
    JOIN knowledge_sources AS ks
      ON ks.tenant_id = kc.tenant_id
     AND ks.id = kc.source_id
    WHERE kc.tenant_id IN (:tenant_id, 'global')
      AND ks.tenant_id IN (:tenant_id, 'global')
      AND kc.retrievable
      AND ks.is_current
      AND ks.status = 'active'
      AND ks.approval_status = 'approved'
      AND (
          (ks.tenant_id = :tenant_id
           AND ks.visibility_scope IN ('internal', 'partner', 'public'))
          OR (ks.tenant_id = 'global'
              AND ks.visibility_scope = 'public')
      )
      AND (ks.effective_from IS NULL OR ks.effective_from <= NOW())
      AND (ks.effective_until IS NULL OR ks.effective_until >= NOW())
      AND (
          CAST(:restrict_sources AS boolean) = FALSE
          OR kc.source_id::text IN (
              SELECT jsonb_array_elements_text(CAST(:source_ids AS jsonb))
          )
      )
    ORDER BY
        (ts_rank_cd(
            to_tsvector(
                'simple',
                coalesce(ks.name, '') || ' ' ||
                coalesce(ks.code_name, '') || ' ' ||
                coalesce(ks.source_type::text, '') || ' ' ||
                kc.content
            ),
            plainto_tsquery('simple', :search_text)
        ) > 0) DESC,
        CASE
            WHEN coalesce(kc.metadata->>'embedding_seed', '')
                = 'deterministic'
            THEN 1 ELSE 0
        END ASC,
        ts_rank_cd(
            to_tsvector(
                'simple',
                coalesce(ks.name, '') || ' ' ||
                coalesce(ks.code_name, '') || ' ' ||
                coalesce(ks.source_type::text, '') || ' ' ||
                kc.content
            ),
            plainto_tsquery('simple', :search_text)
        ) DESC,
        kc.embedding <=> CAST(:query_vector AS vector)
    LIMIT :limit
    """
)


class FilterKind(str, Enum):
    TEXT = "text"
    UUID = "uuid"
    BOOLEAN = "boolean"
    CHOICE = "choice"


@dataclass(frozen=True)
class FilterDefinition:
    column: ColumnElement[Any] | None = None
    kind: FilterKind = FilterKind.TEXT
    choices: Mapping[str, str] = field(default_factory=dict)
    predicates: Mapping[str, ColumnElement[bool]] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.predicates and self.column is not None:
            raise ValueError("A filter cannot define both a column and predicates.")
        if not self.predicates and self.column is None:
            raise ValueError("A filter requires a column or predicates.")


@dataclass(frozen=True)
class ResourceDefinition:
    fields: tuple[ColumnElement[Any], ...]
    search_fields: tuple[ColumnElement[Any], ...]
    filters: Mapping[str, FilterDefinition]
    order_by: tuple[ColumnElement[Any], ...]
    extra_select: tuple[ColumnElement[Any], ...] = ()

    @property
    def table(self):
        return self.fields[0].table

    @property
    def selected_fields(self) -> tuple[ColumnElement[Any], ...]:
        return (*self.fields, *self.extra_select)


@dataclass(frozen=True)
class ListQuery:
    count_statement: Any
    rows_statement: Any
    filters: dict[str, str]
    page: int
    page_size: int


@dataclass(frozen=True)
class OverviewRows:
    counts: Mapping[str, Any]
    governance: Sequence[Mapping[str, Any]]
    quality: Mapping[str, Any]
    activity: Sequence[Mapping[str, Any]]


def _choice(values: Sequence[str] | type[Enum]) -> Mapping[str, str]:
    if isinstance(values, type):
        values = [item.value for item in values]
    return {value: value for value in values}


def _work_run_source_name() -> ColumnElement[Any]:
    return (
        select(knowledge_sources.c.name)
        .where(
            knowledge_sources.c.tenant_id == ai_work_runs.c.tenant_id,
            knowledge_sources.c.id == ai_work_runs.c.resource_id,
        )
        .correlate(ai_work_runs)
        .scalar_subquery()
        .label("source_name")
    )


def _work_run_source_file_name() -> ColumnElement[Any]:
    return (
        select(knowledge_sources.c.metadata["document"]["file_name"].as_string())
        .where(
            knowledge_sources.c.tenant_id == ai_work_runs.c.tenant_id,
            knowledge_sources.c.id == ai_work_runs.c.resource_id,
        )
        .correlate(ai_work_runs)
        .scalar_subquery()
        .label("source_file_name")
    )


def _record_hash(value: Mapping[str, Any]) -> str:
    payload = repr(
        sorted(
            (key, str(item))
            for key, item in value.items()
            if key not in {"geom"}
        )
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


_audit_source_exists = exists(
    select(domain_audit_events.c.id).where(
        domain_audit_events.c.tenant_id == knowledge_sources.c.tenant_id,
        domain_audit_events.c.entity_type == "knowledge_sources",
        domain_audit_events.c.entity_id == knowledge_sources.c.id,
    )
)


RESOURCE_CATALOG = {
    "legal-entities": ResourceDefinition(
        fields=(
            legal_entities.c.id,
            legal_entities.c.legal_entity_code,
            legal_entities.c.legal_name,
            legal_entities.c.trading_name,
            legal_entities.c.registration_number,
            legal_entities.c.tax_code,
            legal_entities.c.country,
            legal_entities.c.timezone,
            legal_entities.c.default_currency,
            legal_entities.c.parent_legal_entity_code,
            legal_entities.c.status,
            legal_entities.c.metadata,
            legal_entities.c.created_at,
            legal_entities.c.updated_at,
        ),
        search_fields=(
            legal_entities.c.legal_entity_code,
            legal_entities.c.legal_name,
            legal_entities.c.trading_name,
            legal_entities.c.tax_code,
        ),
        filters={
            "status": FilterDefinition(
                legal_entities.c.status,
                FilterKind.CHOICE,
                _choice(LegalEntityStatus),
            )
        },
        order_by=(
            legal_entities.c.updated_at.desc(),
            legal_entities.c.legal_name.asc(),
        ),
    ),
    "projects": ResourceDefinition(
        fields=(
            real_estate_projects.c.id,
            real_estate_projects.c.project_code,
            real_estate_projects.c.legal_entity_code,
            real_estate_projects.c.name,
            real_estate_projects.c.project_type,
            real_estate_projects.c.status,
            real_estate_projects.c.address,
            real_estate_projects.c.district,
            real_estate_projects.c.city,
            real_estate_projects.c.region_id,
            real_estate_projects.c.latitude,
            real_estate_projects.c.longitude,
            real_estate_projects.c.description,
            real_estate_projects.c.sales_approval_status,
            real_estate_projects.c.published_at,
            real_estate_projects.c.source_system,
            real_estate_projects.c.source_record_id,
            real_estate_projects.c.source_updated_at,
            real_estate_projects.c.attributes,
            real_estate_projects.c.created_at,
            real_estate_projects.c.updated_at,
        ),
        search_fields=(
            real_estate_projects.c.project_code,
            real_estate_projects.c.name,
            real_estate_projects.c.address,
            real_estate_projects.c.district,
            real_estate_projects.c.city,
        ),
        filters={
            "status": FilterDefinition(
                real_estate_projects.c.status,
                FilterKind.CHOICE,
                _choice(ProjectStatus),
            ),
            "sales_approval_status": FilterDefinition(
                real_estate_projects.c.sales_approval_status,
                FilterKind.CHOICE,
                _choice(SalesApprovalStatus),
            ),
            "legal_entity_code": FilterDefinition(
                real_estate_projects.c.legal_entity_code
            ),
            "city": FilterDefinition(real_estate_projects.c.city),
        },
        order_by=(
            real_estate_projects.c.updated_at.desc(),
            real_estate_projects.c.name.asc(),
        ),
    ),
    "units": ResourceDefinition(
        fields=(
            real_estate_units.c.id,
            real_estate_units.c.project_id,
            real_estate_units.c.unit_code,
            real_estate_units.c.block_code,
            real_estate_units.c.floor_number,
            real_estate_units.c.unit_type,
            real_estate_units.c.bedroom_count,
            real_estate_units.c.bathroom_count,
            real_estate_units.c.net_area_m2,
            real_estate_units.c.gross_area_m2,
            real_estate_units.c.orientation,
            real_estate_units.c.view_description,
            real_estate_units.c.address,
            real_estate_units.c.district,
            real_estate_units.c.city,
            real_estate_units.c.latitude,
            real_estate_units.c.longitude,
            real_estate_units.c.list_price,
            real_estate_units.c.currency,
            real_estate_units.c.price_version,
            real_estate_units.c.inventory_status,
            real_estate_units.c.status_as_of,
            real_estate_units.c.is_public,
            real_estate_units.c.attributes,
            real_estate_units.c.source_system,
            real_estate_units.c.source_record_id,
            real_estate_units.c.source_updated_at,
            real_estate_units.c.version,
            real_estate_units.c.updated_at,
        ),
        search_fields=(
            real_estate_units.c.unit_code,
            real_estate_units.c.block_code,
            real_estate_units.c.unit_type,
            real_estate_units.c.orientation,
            real_estate_units.c.address,
            real_estate_units.c.district,
            real_estate_units.c.city,
        ),
        filters={
            "project_id": FilterDefinition(
                real_estate_units.c.project_id, FilterKind.UUID
            ),
            "inventory_status": FilterDefinition(
                real_estate_units.c.inventory_status,
                FilterKind.CHOICE,
                _choice(UnitInventoryStatus),
            ),
            "is_public": FilterDefinition(
                real_estate_units.c.is_public, FilterKind.BOOLEAN
            ),
        },
        order_by=(
            real_estate_units.c.updated_at.desc(),
            real_estate_units.c.unit_code.asc(),
        ),
    ),
    "opportunities": ResourceDefinition(
        fields=(
            investment_opportunities.c.id,
            investment_opportunities.c.project_id,
            investment_opportunities.c.opportunity_code,
            investment_opportunities.c.legal_entity_code,
            investment_opportunities.c.name,
            investment_opportunities.c.address,
            investment_opportunities.c.latitude,
            investment_opportunities.c.longitude,
            investment_opportunities.c.land_area_m2,
            investment_opportunities.c.asking_price,
            investment_opportunities.c.currency,
            investment_opportunities.c.owner_subject,
            investment_opportunities.c.owner_unit,
            investment_opportunities.c.status,
            investment_opportunities.c.verification_status,
            investment_opportunities.c.source_system,
            investment_opportunities.c.source_record_id,
            investment_opportunities.c.attributes,
            investment_opportunities.c.created_at,
            investment_opportunities.c.updated_at,
        ),
        search_fields=(
            investment_opportunities.c.opportunity_code,
            investment_opportunities.c.name,
            investment_opportunities.c.address,
            investment_opportunities.c.owner_subject,
        ),
        filters={
            "status": FilterDefinition(
                investment_opportunities.c.status,
                FilterKind.CHOICE,
                _choice(OpportunityStatus),
            ),
            "verification_status": FilterDefinition(
                investment_opportunities.c.verification_status,
                FilterKind.CHOICE,
                _choice(OpportunityVerificationStatus),
            ),
            "legal_entity_code": FilterDefinition(
                investment_opportunities.c.legal_entity_code
            ),
            "project_id": FilterDefinition(
                investment_opportunities.c.project_id, FilterKind.UUID
            ),
            "owner_subject": FilterDefinition(
                investment_opportunities.c.owner_subject
            ),
        },
        order_by=(
            investment_opportunities.c.updated_at.desc(),
            investment_opportunities.c.name.asc(),
        ),
    ),
    "metrics": ResourceDefinition(
        fields=(
            business_metric_definitions.c.id,
            business_metric_definitions.c.metric_code,
            business_metric_definitions.c.name,
            business_metric_definitions.c.category,
            business_metric_definitions.c.unit,
            business_metric_definitions.c.direction,
            business_metric_definitions.c.aggregation_rule,
            business_metric_definitions.c.freshness_sla_minutes,
            business_metric_definitions.c.owner_unit,
            business_metric_definitions.c.source_systems,
            business_metric_definitions.c.status,
            business_metric_definitions.c.version,
            business_metric_definitions.c.created_at,
            business_metric_definitions.c.updated_at,
        ),
        search_fields=(
            business_metric_definitions.c.metric_code,
            business_metric_definitions.c.name,
            business_metric_definitions.c.category,
            business_metric_definitions.c.owner_unit,
        ),
        filters={
            "status": FilterDefinition(
                business_metric_definitions.c.status,
                FilterKind.CHOICE,
                _choice(["draft", "active", "retired"]),
            ),
            "category": FilterDefinition(business_metric_definitions.c.category),
            "metric_code": FilterDefinition(
                business_metric_definitions.c.metric_code
            ),
            "direction": FilterDefinition(
                business_metric_definitions.c.direction
            ),
            "owner_unit": FilterDefinition(
                business_metric_definitions.c.owner_unit
            ),
        },
        order_by=(
            business_metric_definitions.c.updated_at.desc(),
            business_metric_definitions.c.name.asc(),
            business_metric_definitions.c.version.desc(),
        ),
    ),
    "knowledge-sources": ResourceDefinition(
        fields=(
            knowledge_sources.c.id,
            knowledge_sources.c.user_id,
            knowledge_sources.c.source_type,
            knowledge_sources.c.name,
            knowledge_sources.c.summary,
            knowledge_sources.c.code_name,
            knowledge_sources.c.uri,
            knowledge_sources.c.public_slug,
            knowledge_sources.c.qr_enabled,
            knowledge_sources.c.qr_label,
            knowledge_sources.c.status,
            knowledge_sources.c.visibility_scope,
            knowledge_sources.c.approval_status,
            knowledge_sources.c.owner_unit,
            knowledge_sources.c.content_version,
            knowledge_sources.c.chunk_count,
            knowledge_sources.c.logical_source_id,
            knowledge_sources.c.supersedes_source_id,
            knowledge_sources.c.is_current,
            knowledge_sources.c.effective_from,
            knowledge_sources.c.effective_until,
            knowledge_sources.c.approved_by,
            knowledge_sources.c.approved_at,
            knowledge_sources.c.source_record_id,
            knowledge_sources.c.legal_entity_code,
            knowledge_sources.c.project_id,
            knowledge_sources.c.opportunity_id,
            knowledge_sources.c.checksum_sha256,
            knowledge_sources.c.metadata,
            knowledge_sources.c.created_at,
            knowledge_sources.c.updated_at,
        ),
        search_fields=(
            knowledge_sources.c.name,
            knowledge_sources.c.code_name,
            knowledge_sources.c.uri,
            knowledge_sources.c.public_slug,
            knowledge_sources.c.source_record_id,
            knowledge_sources.c.owner_unit,
            knowledge_sources.c.summary,
        ),
        filters={
            "status": FilterDefinition(
                knowledge_sources.c.status,
                FilterKind.CHOICE,
                _choice(["pending", "processing", "active", "failed", "archived"]),
            ),
            "approval_status": FilterDefinition(
                knowledge_sources.c.approval_status,
                FilterKind.CHOICE,
                _choice([
                    "draft", "pending_review", "approved", "rejected",
                    "expired", "withdrawn",
                ]),
            ),
            "visibility_scope": FilterDefinition(
                knowledge_sources.c.visibility_scope,
                FilterKind.CHOICE,
                _choice(["internal", "partner", "public"]),
            ),
            "source_type": FilterDefinition(knowledge_sources.c.source_type),
            "legal_entity_code": FilterDefinition(
                knowledge_sources.c.legal_entity_code
            ),
            "project_id": FilterDefinition(
                knowledge_sources.c.project_id, FilterKind.UUID
            ),
            "opportunity_id": FilterDefinition(
                knowledge_sources.c.opportunity_id, FilterKind.UUID
            ),
            "owner_unit": FilterDefinition(knowledge_sources.c.owner_unit),
            "quality": FilterDefinition(
                kind=FilterKind.CHOICE,
                predicates={
                    "versioning": and_(
                        knowledge_sources.c.source_record_id.is_not(None),
                        knowledge_sources.c.content_version > 0,
                    ),
                    "effective-dated": or_(
                        knowledge_sources.c.effective_from.is_not(None),
                        knowledge_sources.c.effective_until.is_not(None),
                    ),
                    "citations": or_(
                        knowledge_sources.c.metadata.has_key("citation_ids"),
                        knowledge_sources.c.metadata.has_key("citations"),
                    ),
                    "audit": _audit_source_exists,
                },
            ),
        },
        order_by=(
            knowledge_sources.c.updated_at.desc(),
            knowledge_sources.c.id.desc(),
            knowledge_sources.c.name.asc(),
        ),
    ),
    "audit-events": ResourceDefinition(
        fields=(
            domain_audit_events.c.id,
            domain_audit_events.c.actor_subject,
            domain_audit_events.c.action,
            domain_audit_events.c.entity_type,
            domain_audit_events.c.entity_id,
            domain_audit_events.c.request_id,
            domain_audit_events.c.work_run_id,
            domain_audit_events.c.detail,
            domain_audit_events.c.occurred_at,
        ),
        search_fields=(
            domain_audit_events.c.action,
            domain_audit_events.c.entity_type,
            domain_audit_events.c.actor_subject,
        ),
        filters={
            "entity_type": FilterDefinition(domain_audit_events.c.entity_type),
            "action": FilterDefinition(domain_audit_events.c.action),
        },
        order_by=(domain_audit_events.c.occurred_at.desc(),),
    ),
    "work-runs": ResourceDefinition(
        fields=(
            ai_work_runs.c.id,
            ai_work_runs.c.work_type,
            ai_work_runs.c.resource_type,
            ai_work_runs.c.resource_id,
            ai_work_runs.c.external_run_id,
            ai_work_runs.c.requested_by,
            ai_work_runs.c.status,
            ai_work_runs.c.progress,
            ai_work_runs.c.error_code,
            ai_work_runs.c.error_detail,
            ai_work_runs.c.started_at,
            ai_work_runs.c.completed_at,
            ai_work_runs.c.created_at,
            ai_work_runs.c.updated_at,
        ),
        search_fields=(
            ai_work_runs.c.work_type,
            ai_work_runs.c.resource_type,
            ai_work_runs.c.requested_by,
            ai_work_runs.c.error_code,
            _work_run_source_name(),
            _work_run_source_file_name(),
        ),
        filters={
            "work_type": FilterDefinition(ai_work_runs.c.work_type),
            "resource_type": FilterDefinition(ai_work_runs.c.resource_type),
            "resource_id": FilterDefinition(
                ai_work_runs.c.resource_id, FilterKind.UUID
            ),
            "status": FilterDefinition(
                ai_work_runs.c.status,
                FilterKind.CHOICE,
                _choice([
                    "queued", "running", "needs_input", "ready_for_review",
                    "failed", "cancelled", "completed", "superseded",
                ]),
            ),
        },
        order_by=(ai_work_runs.c.updated_at.desc(),),
        extra_select=(
            _work_run_source_name(),
            _work_run_source_file_name(),
        ),
    ),
}


class ResourceQueryBuilder:
    def definition(self, resource: str) -> ResourceDefinition:
        definition = RESOURCE_CATALOG.get(resource)
        if definition is None:
            raise TenantKnowledgeValidationError(
                f"Unsupported resource '{resource}'."
            )
        return definition

    def build_list_query(
        self,
        resource: str,
        tenant_id: str,
        *,
        page: int,
        page_size: int,
        search: str | None,
        filters: Mapping[str, str] | None,
    ) -> ListQuery:
        definition = self.definition(resource)
        raw_filters = dict(filters or {})
        if len(raw_filters) > MAX_FILTERS:
            raise TenantKnowledgeValidationError("Too many resource filters.")
        unknown = sorted(set(raw_filters) - set(definition.filters))
        if unknown:
            raise TenantKnowledgeValidationError(
                f"Unsupported filter '{unknown[0]}'."
            )

        clauses: list[ColumnElement[bool]] = [
            definition.table.c.tenant_id == tenant_id
        ]
        normalized: dict[str, str] = {}
        for name, filter_definition in definition.filters.items():
            raw_value = raw_filters.get(name)
            if raw_value is None or not raw_value.strip():
                continue
            value = self._validate_text(name, raw_value)
            normalized[name] = value
            if filter_definition.predicates:
                predicate = filter_definition.predicates.get(value)
                if predicate is None:
                    raise TenantKnowledgeValidationError(
                        f"Unsupported value '{value}' for filter '{name}'."
                    )
                clauses.append(predicate)
                continue
            parsed = self._parse_filter_value(name, filter_definition, value)
            clauses.append(filter_definition.column == parsed)

        if search and search.strip():
            pattern = f"%{self._escape_like(self._validate_text('search', search))}%"
            clauses.append(
                or_(*[
                    cast(column, String).ilike(pattern, escape="\\")
                    for column in definition.search_fields
                ])
            )

        where_clause = and_(*clauses)
        return ListQuery(
            count_statement=select(func.count()).select_from(definition.table).where(
                where_clause
            ),
            rows_statement=(
                select(*definition.selected_fields)
                .where(where_clause)
                .order_by(*definition.order_by)
                .limit(page_size)
                .offset((page - 1) * page_size)
            ),
            filters=normalized,
            page=page,
            page_size=page_size,
        )

    @staticmethod
    def _validate_text(name: str, raw: str) -> str:
        value = raw.strip()
        if not value or len(value) > MAX_FILTER_LENGTH or "\x00" in value:
            raise TenantKnowledgeValidationError(
                f"Filter '{name}' must be 1-{MAX_FILTER_LENGTH} characters."
            )
        return value

    @staticmethod
    def _escape_like(value: str) -> str:
        return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")

    @staticmethod
    def _parse_filter_value(
        name: str, definition: FilterDefinition, value: str
    ) -> Any:
        if definition.kind == FilterKind.UUID:
            try:
                return UUID(value)
            except ValueError as exc:
                raise TenantKnowledgeValidationError(
                    f"Filter '{name}' must be a UUID."
                ) from exc
        if definition.kind == FilterKind.BOOLEAN:
            lowered = value.casefold()
            if lowered not in {"true", "false"}:
                raise TenantKnowledgeValidationError(
                    f"Filter '{name}' must be true or false."
                )
            return lowered == "true"
        if definition.kind == FilterKind.CHOICE:
            canonical = definition.choices.get(value)
            if canonical is None:
                raise TenantKnowledgeValidationError(
                    f"Unsupported value '{value}' for filter '{name}'."
                )
            return canonical
        return value


def async_database_url(database_url: str = DATABASE_URL) -> str:
    value = database_url.strip().strip('"').strip("'")
    url: URL = make_url(value)
    if not url.drivername.startswith("postgresql"):
        raise ValueError(
            "Tenant Knowledge requires a PostgreSQL SQLAlchemy database URL."
        )
    return url.set(drivername="postgresql+asyncpg").render_as_string(
        hide_password=False
    )


class TenantKnowledgeUnitOfWork:
    def __init__(self, session: AsyncSession, tenant_id: str):
        self.session = session
        self.tenant_id = tenant_id

    async def assert_ingestion_work_run(
        self, source_id: UUID, work_run_id: UUID
    ) -> None:
        result = await self.session.execute(
            select(ai_work_runs.c.id).where(
                ai_work_runs.c.tenant_id == self.tenant_id,
                ai_work_runs.c.id == work_run_id,
                ai_work_runs.c.work_type == "knowledge_ingestion",
                ai_work_runs.c.resource_type == "knowledge_sources",
                ai_work_runs.c.resource_id == source_id,
            )
        )
        if result.scalar_one_or_none() is None:
            raise TenantKnowledgeConflictError(
                "Work run does not belong to the knowledge source."
            )

    async def lock_source(self, source_id: UUID) -> Mapping[str, Any] | None:
        result = await self.session.execute(
            select(knowledge_sources)
            .where(
                knowledge_sources.c.tenant_id == self.tenant_id,
                knowledge_sources.c.id == source_id,
            )
            .with_for_update()
        )
        row = result.mappings().one_or_none()
        return dict(row) if row else None

    async def source_ingestion_ready(self, source_id: UUID) -> bool:
        result = await self.session.execute(
            select(
                knowledge_sources.c.status,
                knowledge_sources.c.chunk_count,
            )
            .where(
                knowledge_sources.c.tenant_id == self.tenant_id,
                knowledge_sources.c.id == source_id,
            )
        )
        row = result.mappings().one_or_none()
        return bool(
            row
            and row["status"] == "active"
            and int(row["chunk_count"] or 0) > 0
        )

    async def lock_record(
        self, resource: str, record_id: UUID
    ) -> Mapping[str, Any] | None:
        definition = ResourceQueryBuilder().definition(resource)
        result = await self.session.execute(
            select(definition.table).where(
                definition.table.c.tenant_id == self.tenant_id,
                definition.table.c.id == record_id,
            ).with_for_update()
        )
        row = result.mappings().one_or_none()
        return dict(row) if row else None

    async def _assert_legal_entity_exists(self, code: str | None) -> None:
        if code is None:
            return
        result = await self.session.execute(
            select(legal_entities.c.id).where(
                legal_entities.c.tenant_id == self.tenant_id,
                legal_entities.c.legal_entity_code == code,
            )
        )
        if result.scalar_one_or_none() is None:
            raise TenantKnowledgeValidationError(
                f"Legal entity '{code}' does not belong to this tenant."
            )

    async def _assert_project_exists(self, project_id: UUID | None) -> None:
        if project_id is None:
            return
        result = await self.session.execute(
            select(real_estate_projects.c.id).where(
                real_estate_projects.c.tenant_id == self.tenant_id,
                real_estate_projects.c.id == project_id,
            )
        )
        if result.scalar_one_or_none() is None:
            raise TenantKnowledgeValidationError(
                "Project does not belong to this tenant."
            )

    async def _assert_opportunity_exists(
        self, opportunity_id: UUID | None
    ) -> None:
        if opportunity_id is None:
            return
        result = await self.session.execute(
            select(investment_opportunities.c.id).where(
                investment_opportunities.c.tenant_id == self.tenant_id,
                investment_opportunities.c.id == opportunity_id,
            )
        )
        if result.scalar_one_or_none() is None:
            raise TenantKnowledgeValidationError(
                "Opportunity does not belong to this tenant."
            )

    async def validate_record(
        self,
        resource: str,
        values: Mapping[str, Any],
        *,
        excluding_id: UUID | None = None,
    ) -> None:
        if resource not in {
            "legal-entities",
            "projects",
            "units",
            "opportunities",
            "metrics",
            "knowledge-sources",
        }:
            raise TenantKnowledgeValidationError(
                f"Resource '{resource}' is not manageable."
            )
        if resource == "legal-entities":
            code = type_cast(str | None, values.get("legal_entity_code"))
            parent_code = type_cast(
                str | None, values.get("parent_legal_entity_code")
            )
            if code and parent_code == code:
                raise TenantKnowledgeValidationError(
                    "A legal entity cannot reference itself as its parent."
                )
            await self._assert_legal_entity_exists(parent_code)
            table = legal_entities
            unique_clause = table.c.legal_entity_code == code
        elif resource == "projects":
            await self._assert_legal_entity_exists(
                type_cast(str | None, values.get("legal_entity_code"))
            )
            table = real_estate_projects
            unique_clause = (
                table.c.project_code == values.get("project_code")
            )
        elif resource == "units":
            await self._assert_project_exists(
                type_cast(UUID | None, values.get("project_id"))
            )
            table = real_estate_units
            unique_clause = and_(
                table.c.project_id == values.get("project_id"),
                table.c.unit_code == values.get("unit_code"),
            )
        elif resource == "opportunities":
            await self._assert_legal_entity_exists(
                type_cast(str | None, values.get("legal_entity_code"))
            )
            await self._assert_project_exists(
                type_cast(UUID | None, values.get("project_id"))
            )
            table = investment_opportunities
            unique_clause = (
                table.c.opportunity_code == values.get("opportunity_code")
            )
        elif resource == "metrics":
            table = business_metric_definitions
            unique_clause = and_(
                table.c.metric_code == values.get("metric_code"),
                table.c.version == values.get("version"),
            )
        else:
            await self._assert_legal_entity_exists(
                type_cast(str | None, values.get("legal_entity_code"))
            )
            await self._assert_project_exists(
                type_cast(UUID | None, values.get("project_id"))
            )
            await self._assert_opportunity_exists(
                type_cast(UUID | None, values.get("opportunity_id"))
            )
            effective_from = values.get("effective_from")
            effective_until = values.get("effective_until")
            if (
                effective_from is not None
                and effective_until is not None
                and effective_until <= effective_from
            ):
                raise TenantKnowledgeValidationError(
                    "effective_until must be later than effective_from."
                )
            checksum = values.get("checksum_sha256")
            if isinstance(checksum, str) and checksum:
                checksum_clauses = [
                    knowledge_sources.c.tenant_id == self.tenant_id,
                    knowledge_sources.c.checksum_sha256 == checksum,
                ]
                if excluding_id is not None:
                    checksum_clauses.append(knowledge_sources.c.id != excluding_id)
                duplicate = await self.session.execute(
                    select(knowledge_sources.c.id).where(*checksum_clauses).limit(1)
                )
                if duplicate.scalar_one_or_none() is not None:
                    raise TenantKnowledgeConflictError(
                        "A knowledge source with this checksum already exists."
                    )
            return

        clauses = [table.c.tenant_id == self.tenant_id, unique_clause]
        if excluding_id is not None:
            clauses.append(table.c.id != excluding_id)
        result = await self.session.execute(
            select(table.c.id).where(*clauses).limit(1)
        )
        if result.scalar_one_or_none() is not None:
            raise TenantKnowledgeConflictError(
                f"A {resource} record with this natural key already exists."
            )

    @staticmethod
    def _with_geometry(values: Mapping[str, Any]) -> dict[str, Any]:
        persisted = dict(values)
        latitude = persisted.get("latitude")
        longitude = persisted.get("longitude")
        if "latitude" in persisted or "longitude" in persisted:
            persisted["geom"] = (
                None
                if latitude is None or longitude is None
                else func.ST_SetSRID(
                    func.ST_MakePoint(longitude, latitude), 4326
                )
            )
        return persisted

    async def create_record(
        self,
        resource: str,
        *,
        record_id: UUID,
        values: Mapping[str, Any],
        subject: str,
    ) -> Mapping[str, Any]:
        definition = ResourceQueryBuilder().definition(resource)
        await self.validate_record(resource, values)
        persisted = self._with_geometry({
            **values,
            "id": record_id,
            "tenant_id": self.tenant_id,
        })
        result = await self.session.execute(
            insert(definition.table)
            .values(**persisted)
            .returning(*definition.selected_fields)
        )
        row = dict(result.mappings().one())
        await self.append_audit_event(
            subject=subject,
            action="created",
            entity_type=definition.table.name,
            entity_id=record_id,
            detail={"source": "data_management", "resource": resource},
            after_hash=_record_hash(row),
        )
        return row

    async def update_record(
        self,
        resource: str,
        record_id: UUID,
        *,
        values: Mapping[str, Any],
        subject: str,
        expected_version: int | None = None,
    ) -> Mapping[str, Any]:
        definition = ResourceQueryBuilder().definition(resource)
        current = await self.lock_record(resource, record_id)
        if current is None:
            raise TenantKnowledgeNotFoundError("Record not found.")
        if (
            resource == "knowledge-sources"
            and current["approval_status"] not in {"draft", "rejected"}
        ):
            raise TenantKnowledgeConflictError(
                "Approved or governed knowledge sources are immutable; "
                "create a new version for corrections."
            )
        if (
            resource in {"units", "metrics"}
            and current["version"] != expected_version
        ):
            raise TenantKnowledgeConflictError(
                f"The {resource[:-1]} changed after it was loaded."
            )
        merged = {**current, **values}
        await self.validate_record(resource, merged, excluding_id=record_id)
        persisted = self._with_geometry(values)
        persisted["updated_at"] = func.now()
        if resource in {"units", "metrics"}:
            persisted["version"] = current["version"] + 1
        if resource == "knowledge-sources":
            persisted["content_version"] = current["content_version"] + 1
        result = await self.session.execute(
            update(definition.table)
            .where(
                definition.table.c.tenant_id == self.tenant_id,
                definition.table.c.id == record_id,
            )
            .values(**persisted)
            .returning(*definition.selected_fields)
        )
        row = dict(result.mappings().one())
        await self.append_audit_event(
            subject=subject,
            action="updated",
            entity_type=definition.table.name,
            entity_id=record_id,
            detail={
                "source": "data_management",
                "resource": resource,
                "fields": sorted(values),
            },
            before_hash=_record_hash(current),
            after_hash=_record_hash(row),
        )
        return row

    async def delete_record(
        self,
        resource: str,
        record_id: UUID,
        *,
        subject: str,
    ) -> None:
        definition = ResourceQueryBuilder().definition(resource)
        current = await self.lock_record(resource, record_id)
        if current is None:
            raise TenantKnowledgeNotFoundError("Record not found.")
        if (
            resource == "knowledge-sources"
            and current["approval_status"] not in {"draft", "rejected"}
            and not (
                current["status"] == "failed"
                and current["approval_status"] != "approved"
            )
        ):
            raise TenantKnowledgeConflictError(
                "Only draft, rejected, or failed knowledge sources can be deleted."
            )
        result = await self.session.execute(
            delete(definition.table).where(
                definition.table.c.tenant_id == self.tenant_id,
                definition.table.c.id == record_id,
            )
        )
        if not type_cast(CursorResult[Any], result).rowcount:
            raise TenantKnowledgeNotFoundError("Record not found.")
        await self.append_audit_event(
            subject=subject,
            action="deleted",
            entity_type=definition.table.name,
            entity_id=record_id,
            detail={"source": "data_management", "resource": resource},
            before_hash=_record_hash(current),
        )

    async def replace_source_chunks(
        self,
        source_id: UUID,
        chunks: Sequence[str],
        embeddings: Sequence[Sequence[float]],
    ) -> None:
        if len(chunks) != len(embeddings):
            raise TenantKnowledgeValidationError(
                "Chunk and embedding counts must match."
            )
        source = await self.lock_source(source_id)
        if source is None:
            raise TenantKnowledgeNotFoundError("Knowledge source not found.")
        await self.session.execute(
            delete(knowledge_chunks).where(
                knowledge_chunks.c.tenant_id == self.tenant_id,
                knowledge_chunks.c.source_id == source_id,
            )
        )
        rows = []
        for sequence, (content, embedding) in enumerate(zip(chunks, embeddings)):
            vector = f"[{', '.join(map(str, embedding))}]"
            rows.append({
                "id": uuid7(),
                "tenant_id": self.tenant_id,
                "source_id": source_id,
                "content": content,
                "embedding": vector,
                "chunk_sequence": sequence,
                "metadata": json.dumps({"ingestion": "document_upload"}),
            })
        if rows:
            await self.session.execute(
                text(
                    """
                    INSERT INTO knowledge_chunks (
                        id, tenant_id, source_id, content, embedding,
                        chunk_sequence, retrievable, metadata
                    ) VALUES (
                        :id, :tenant_id, :source_id, :content,
                        CAST(:embedding AS vector), :chunk_sequence, FALSE,
                        CAST(:metadata AS JSONB)
                    )
                    """
                ),
                rows,
            )
        await self.session.execute(
            update(knowledge_chunks)
            .where(
                knowledge_chunks.c.tenant_id == self.tenant_id,
                knowledge_chunks.c.source_id == source_id,
            )
            .values(
                retrievable=select(
                    and_(
                        knowledge_sources.c.is_current,
                        knowledge_sources.c.status == "active",
                        knowledge_sources.c.approval_status == "approved",
                    )
                )
                .where(
                    knowledge_sources.c.tenant_id == self.tenant_id,
                    knowledge_sources.c.id == source_id,
                )
                .scalar_subquery()
            )
        )
        await self.session.execute(
            update(knowledge_sources)
            .where(
                knowledge_sources.c.tenant_id == self.tenant_id,
                knowledge_sources.c.id == source_id,
            )
        .values(
            chunk_count=select(func.count())
            .select_from(knowledge_chunks)
            .where(
                knowledge_chunks.c.tenant_id == self.tenant_id,
                knowledge_chunks.c.source_id == source_id,
            )
            .scalar_subquery()
        )
        )

    async def update_source(
        self,
        source_id: UUID,
        *,
        approval_status: str,
        visibility_scope: str,
        approved_by: str | None,
        approved_at: datetime | None,
        updated_at: datetime,
    ) -> Mapping[str, Any]:
        result = await self.session.execute(
            update(knowledge_sources)
            .where(
                knowledge_sources.c.tenant_id == self.tenant_id,
                knowledge_sources.c.id == source_id,
            )
            .values(
                approval_status=approval_status,
                visibility_scope=visibility_scope,
                approved_by=approved_by,
                approved_at=approved_at,
                updated_at=updated_at,
            )
            .returning(
                knowledge_sources.c.id,
                knowledge_sources.c.approval_status,
                knowledge_sources.c.visibility_scope,
                knowledge_sources.c.status,
                knowledge_sources.c.approved_by,
                knowledge_sources.c.approved_at,
                knowledge_sources.c.updated_at,
            )
        )
        await self.session.execute(
            update(knowledge_chunks)
            .where(
                knowledge_chunks.c.tenant_id == self.tenant_id,
                knowledge_chunks.c.source_id == source_id,
            )
            .values(retrievable=(approval_status == "approved"))
        )
        return dict(result.mappings().one())

    async def mark_source_pending(
        self, source_id: UUID, *, updated_at: datetime
    ) -> None:
        await self.session.execute(
            update(knowledge_sources)
            .where(
                knowledge_sources.c.tenant_id == self.tenant_id,
                knowledge_sources.c.id == source_id,
            )
            .values(status="pending", updated_at=updated_at)
        )

    async def mark_ingestion_submission_failed(
        self, source_id: UUID, work_run_id: UUID, error_detail: str
    ) -> None:
        await self.assert_ingestion_work_run(source_id, work_run_id)
        now = func.now()
        source_result = await self.session.execute(
            update(knowledge_sources)
            .where(
                knowledge_sources.c.tenant_id == self.tenant_id,
                knowledge_sources.c.id == source_id,
            )
            .values(status="failed", updated_at=now)
        )
        work_result = await self.session.execute(
            update(ai_work_runs)
            .where(
                ai_work_runs.c.tenant_id == self.tenant_id,
                ai_work_runs.c.id == work_run_id,
                ai_work_runs.c.work_type == "knowledge_ingestion",
                ai_work_runs.c.resource_type == "knowledge_sources",
                ai_work_runs.c.resource_id == source_id,
            )
            .values(
                status="failed",
                error_code="dagster_submission_failed",
                error_detail=error_detail,
                completed_at=now,
                updated_at=now,
            )
        )
        if type_cast(CursorResult[Any], source_result).rowcount != 1:
            raise TenantKnowledgeNotFoundError(
                "Knowledge source not found."
            )
        if type_cast(CursorResult[Any], work_result).rowcount != 1:
            raise TenantKnowledgeConflictError(
                "Work run does not belong to the knowledge source."
            )

    async def reconcile_ingestion_terminal_status(
        self,
        source_id: UUID,
        work_run_id: UUID,
        dagster_status: str,
    ) -> None:
        await self.assert_ingestion_work_run(source_id, work_run_id)
        now = func.now()
        if dagster_status == "SUCCESS":
            await self.session.execute(
                update(knowledge_sources)
                .where(
                    knowledge_sources.c.tenant_id == self.tenant_id,
                    knowledge_sources.c.id == source_id,
                    knowledge_sources.c.status.in_(["pending", "processing"]),
                )
                .values(status="active", updated_at=now)
            )
            await self.session.execute(
                update(ai_work_runs)
                .where(
                    ai_work_runs.c.tenant_id == self.tenant_id,
                    ai_work_runs.c.id == work_run_id,
                    ai_work_runs.c.work_type == "knowledge_ingestion",
                    ai_work_runs.c.resource_type == "knowledge_sources",
                    ai_work_runs.c.resource_id == source_id,
                    ai_work_runs.c.status.in_(["queued", "running"]),
                )
                .values(
                    status="completed",
                    progress=100,
                    error_code=None,
                    error_detail=None,
                    completed_at=now,
                    updated_at=now,
                )
            )
        elif dagster_status in {"FAILURE", "CANCELED"}:
            await self.session.execute(
                update(knowledge_sources)
                .where(
                    knowledge_sources.c.tenant_id == self.tenant_id,
                    knowledge_sources.c.id == source_id,
                    knowledge_sources.c.status.in_(["pending", "processing"]),
                )
                .values(status="failed", updated_at=now)
            )
            await self.session.execute(
                update(ai_work_runs)
                .where(
                    ai_work_runs.c.tenant_id == self.tenant_id,
                    ai_work_runs.c.id == work_run_id,
                    ai_work_runs.c.work_type == "knowledge_ingestion",
                    ai_work_runs.c.resource_type == "knowledge_sources",
                    ai_work_runs.c.resource_id == source_id,
                    ai_work_runs.c.status.in_(["queued", "running"]),
                )
                .values(
                    status="failed",
                    progress=100,
                    error_code="dagster_run_failed",
                    error_detail=f"Dagster run ended with status {dagster_status}.",
                    completed_at=now,
                    updated_at=now,
                )
            )

    async def set_work_run_external_id(
        self, work_run_id: UUID, external_run_id: str
    ) -> Mapping[str, Any]:
        result = await self.session.execute(
            update(ai_work_runs)
            .where(
                ai_work_runs.c.tenant_id == self.tenant_id,
                ai_work_runs.c.id == work_run_id,
                ai_work_runs.c.work_type == "knowledge_ingestion",
                ai_work_runs.c.resource_type == "knowledge_sources",
            )
            .values(external_run_id=external_run_id, updated_at=func.now())
            .returning(
                ai_work_runs.c.id,
                ai_work_runs.c.status,
                ai_work_runs.c.work_type,
                ai_work_runs.c.resource_type,
                ai_work_runs.c.resource_id,
                ai_work_runs.c.external_run_id,
                ai_work_runs.c.created_at,
                ai_work_runs.c.updated_at,
            )
        )
        row = result.mappings().one_or_none()
        if row is None:
            raise TenantKnowledgeConflictError(
                "Work run is not a knowledge ingestion run."
            )
        return dict(row)

    async def create_work_run(
        self,
        *,
        run_id: UUID,
        source_id: UUID,
        subject: str,
        idempotency_key: str,
        input_hash: str,
    ) -> Mapping[str, Any]:
        result = await self.session.execute(
            insert(ai_work_runs)
            .values(
                id=run_id,
                tenant_id=self.tenant_id,
                work_type="knowledge_ingestion",
                resource_type="knowledge_sources",
                resource_id=source_id,
                requested_by=subject,
                idempotency_key=idempotency_key,
                input_snapshot_hash=input_hash,
                status="queued",
                progress=0,
            )
            .returning(
                ai_work_runs.c.id,
                ai_work_runs.c.status,
                ai_work_runs.c.work_type,
                ai_work_runs.c.resource_type,
                ai_work_runs.c.resource_id,
                ai_work_runs.c.created_at,
            )
        )
        return dict(result.mappings().one())

    async def append_audit_event(
        self,
        *,
        subject: str,
        action: str,
        entity_id: UUID,
        detail: Mapping[str, Any],
        entity_type: str = "knowledge_sources",
        before_hash: str | None = None,
        after_hash: str | None = None,
        work_run_id: UUID | None = None,
    ) -> None:
        await self.session.execute(
            insert(domain_audit_events).values(
                id=uuid7(),
                tenant_id=self.tenant_id,
                actor_subject=subject,
                action=action,
                entity_type=entity_type,
                entity_id=entity_id,
                work_run_id=work_run_id,
                before_hash=before_hash,
                after_hash=after_hash,
                detail=dict(detail),
            )
        )


class TenantKnowledgeRepository:
    supports_entity_resolution_cache = True

    def __init__(
        self,
        engine: AsyncEngine | None = None,
        session_factory: Callable[[], Any] | None = None,
        query_builder: ResourceQueryBuilder | None = None,
    ):
        if engine is not None and session_factory is not None:
            raise ValueError("Provide either engine or session_factory, not both.")
        self.engine = engine
        if session_factory is None:
            self.engine = engine or create_async_engine(
                async_database_url(), pool_pre_ping=True
            )
            session_factory = async_sessionmaker(
                self.engine, expire_on_commit=False
            )
        self.session_factory = session_factory
        self.query_builder = query_builder or ResourceQueryBuilder()

    @asynccontextmanager
    async def transaction(
        self, tenant_id: str
    ) -> AsyncGenerator[TenantKnowledgeUnitOfWork, None]:
        async with self.session_factory() as session:
            async with session.begin():
                await session.execute(
                    select(func.set_config("app.tenant_id", tenant_id, True))
                )
                yield TenantKnowledgeUnitOfWork(session, tenant_id)

    async def overview(self, tenant_id: str) -> OverviewRows:
        async with self.transaction(tenant_id) as unit:
            session = unit.session
            counts_result = await session.execute(
                OVERVIEW_COUNTS_SQL,
                {"tenant_id": tenant_id},
            )
            counts = dict(counts_result.mappings().one())

            knowledge_result = await session.execute(
                OVERVIEW_KNOWLEDGE_GOVERNANCE_SQL,
                {"tenant_id": tenant_id},
            )
            governance: list[dict[str, Any]] = []
            counts["knowledge_sources"] = 0
            counts["knowledge_chunks"] = 0
            for row in knowledge_result.mappings():
                grouping = (
                    row["grouping_approval"],
                    row["grouping_visibility"],
                    row["grouping_status"],
                )
                if grouping == (0, 1, 1):
                    governance.append({
                        "approval_status": row["approval_status"],
                        "visibility_scope": None,
                        "status": None,
                        "count": row["row_count"],
                    })
                elif grouping == (1, 0, 1):
                    governance.append({
                        "approval_status": None,
                        "visibility_scope": row["visibility_scope"],
                        "status": None,
                        "count": row["row_count"],
                    })
                elif grouping == (1, 1, 0):
                    governance.append({
                        "approval_status": None,
                        "visibility_scope": None,
                        "status": row["status"],
                        "count": row["row_count"],
                    })

            quality_result = await session.execute(
                OVERVIEW_KNOWLEDGE_QUALITY_SQL,
                {"tenant_id": tenant_id},
            )
            quality_row = quality_result.mappings().one()
            counts["knowledge_sources"] = quality_row["source_count"]
            counts["knowledge_chunks"] = quality_row["chunk_count"]
            quality = {
                "versioned": quality_row["versioned"],
                "effective_dated": quality_row["effective_dated"],
                "with_citations": quality_row["with_citations"],
                "with_audit": quality_row["with_audit"],
            }

            activity_result = await session.execute(
                select(
                    domain_audit_events.c.id,
                    domain_audit_events.c.actor_subject,
                    domain_audit_events.c.action,
                    domain_audit_events.c.entity_type,
                    domain_audit_events.c.entity_id,
                    domain_audit_events.c.detail,
                    domain_audit_events.c.occurred_at,
                )
                .where(
                    domain_audit_events.c.tenant_id == tenant_id,
                    domain_audit_events.c.entity_type.in_([
                        "legal_entities",
                        "real_estate_projects",
                        "real_estate_units",
                        "investment_opportunities",
                        "customer_profiles",
                        "knowledge_sources",
                        "business_metric_definitions",
                    ]),
                )
                .order_by(domain_audit_events.c.occurred_at.desc())
                .limit(8)
            )
            activity = [dict(row) for row in activity_result.mappings()]
        return OverviewRows(counts, governance, quality, activity)

    async def effective_access_grants(
        self,
        tenant_id: str,
        principal_subject: str,
        role_names: Sequence[str] = (),
    ) -> list[dict[str, Any]]:
        now = func.now()
        async with self.transaction(tenant_id) as unit:
            result = await unit.session.execute(
                select(access_grants)
                .where(
                    access_grants.c.tenant_id == tenant_id,
                    or_(
                        access_grants.c.principal_subject == principal_subject,
                        and_(
                            access_grants.c.principal_type == "role",
                            access_grants.c.principal_subject.in_([
                                f"role:{role}" for role in role_names
                            ]),
                        ),
                    ),
                    access_grants.c.revoked_at.is_(None),
                    access_grants.c.valid_from <= now,
                    or_(
                        access_grants.c.valid_until.is_(None),
                        access_grants.c.valid_until > now,
                    ),
                )
                .order_by(access_grants.c.created_at.desc())
            )
            return [dict(row) for row in result.mappings()]

    async def list_access_grants(
        self, tenant_id: str, principal_subject: str | None = None
    ) -> list[dict[str, Any]]:
        statement = select(access_grants).where(
            access_grants.c.tenant_id == tenant_id
        )
        if principal_subject:
            statement = statement.where(
                access_grants.c.principal_subject == principal_subject
            )
        async with self.transaction(tenant_id) as unit:
            result = await unit.session.execute(
                statement.order_by(access_grants.c.created_at.desc())
            )
            return [dict(row) for row in result.mappings()]

    async def create_access_grant(
        self,
        tenant_id: str,
        *,
        actor_subject: str,
        principal_type: str,
        principal_subject: str,
        resource_type: str,
        resource_id: UUID | None,
        resource_key: str | None,
        legal_entity_code: str | None,
        project_id: UUID | None,
        role: str,
        permissions: Sequence[str],
        valid_until: datetime | None,
    ) -> dict[str, Any]:
        grant_id = uuid7()
        async with self.transaction(tenant_id) as unit:
            await unit._assert_legal_entity_exists(legal_entity_code)
            await unit._assert_project_exists(project_id)
            direct_tables = {
                "legal_entity": legal_entities,
                "project": real_estate_projects,
                "unit": real_estate_units,
                "opportunity": investment_opportunities,
                "business_metric": business_metric_definitions,
                "knowledge_source": knowledge_sources,
                "survey": customer_surveys,
                "work_run": ai_work_runs,
                "audit_event": domain_audit_events,
            }
            direct_table = direct_tables.get(resource_type)
            if resource_id is not None and direct_table is not None:
                exists_result = await unit.session.execute(
                    select(direct_table.c.id).where(
                        direct_table.c.tenant_id == tenant_id,
                        direct_table.c.id == resource_id,
                    )
                )
                if exists_result.scalar_one_or_none() is None:
                    raise TenantKnowledgeValidationError(
                        "The scoped resource does not belong to this tenant."
                    )
            if resource_type == "customer_profile" and resource_key:
                exists_result = await unit.session.execute(
                    text(
                        "SELECT 1 FROM customer_profile "
                        "WHERE tenant_id = :tenant_id "
                        "AND cdp_profile_id = :resource_key"
                    ),
                    {
                        "tenant_id": tenant_id,
                        "resource_key": resource_key,
                    },
                )
                if exists_result.scalar_one_or_none() is None:
                    raise TenantKnowledgeValidationError(
                        "The scoped customer profile does not belong to this tenant."
                    )
            result = await unit.session.execute(
                insert(access_grants)
                .values(
                    id=grant_id,
                    tenant_id=tenant_id,
                    principal_type=principal_type,
                    principal_subject=principal_subject,
                    resource_type=resource_type,
                    resource_id=resource_id,
                    resource_key=resource_key,
                    legal_entity_code=legal_entity_code,
                    project_id=project_id,
                    role=role,
                    permissions=list(permissions),
                    valid_until=valid_until,
                    granted_by=actor_subject,
                )
                .returning(*access_grants.c)
            )
            row = dict(result.mappings().one())
            await unit.append_audit_event(
                subject=actor_subject,
                action="access_grant.created",
                entity_type="access_grants",
                entity_id=grant_id,
                detail={
                    "principal_subject": principal_subject,
                    "principal_type": principal_type,
                    "resource_type": resource_type,
                    "resource_id": str(resource_id) if resource_id else None,
                    "resource_key": resource_key,
                    "legal_entity_code": legal_entity_code,
                    "project_id": str(project_id) if project_id else None,
                    "permissions": list(permissions),
                },
            )
            return row

    async def revoke_access_grant(
        self,
        tenant_id: str,
        grant_id: UUID,
        actor_subject: str,
    ) -> bool:
        async with self.transaction(tenant_id) as unit:
            result = await unit.session.execute(
                update(access_grants)
                .where(
                    access_grants.c.tenant_id == tenant_id,
                    access_grants.c.id == grant_id,
                    access_grants.c.revoked_at.is_(None),
                )
                .values(revoked_at=func.now(), revoked_by=actor_subject)
                .returning(
                    access_grants.c.principal_subject,
                    access_grants.c.resource_type,
                    access_grants.c.resource_id,
                    access_grants.c.permissions,
                )
            )
            row = result.mappings().one_or_none()
            if row is None:
                return False
            await unit.append_audit_event(
                subject=actor_subject,
                action="access_grant.revoked",
                entity_type="access_grants",
                entity_id=grant_id,
                detail={
                    "principal_subject": row["principal_subject"],
                    "resource_type": row["resource_type"],
                    "resource_id": (
                        str(row["resource_id"]) if row["resource_id"] else None
                    ),
                    "permissions": list(row["permissions"]),
                },
            )
            return True

    async def list_records(
        self,
        tenant_id: str,
        resource: str,
        *,
        page: int,
        page_size: int,
        search: str | None,
        filters: Mapping[str, str] | None,
    ) -> tuple[list[dict[str, Any]], int, dict[str, str]]:
        query = self.query_builder.build_list_query(
            resource,
            tenant_id,
            page=page,
            page_size=page_size,
            search=search,
            filters=filters,
        )
        async with self.transaction(tenant_id) as unit:
            count_result = await unit.session.execute(query.count_statement)
            total = type_cast(int | None, count_result.scalar_one_or_none()) or 0
            result = await unit.session.execute(query.rows_statement)
            rows = [dict(row) for row in result.mappings()]
        return rows, int(total), query.filters

    async def get_record(
        self, tenant_id: str, resource: str, record_id: UUID
    ) -> Mapping[str, Any] | None:
        definition = self.query_builder.definition(resource)
        async with self.transaction(tenant_id) as unit:
            result = await unit.session.execute(
                select(*definition.selected_fields).where(
                    definition.table.c.tenant_id == tenant_id,
                    definition.table.c.id == record_id,
                )
            )
            row = result.mappings().one_or_none()
        return dict(row) if row else None

    async def metric_related_reports(
        self,
        tenant_id: str,
        metric_id: UUID,
        *,
        limit: int = 25,
    ) -> list[dict[str, Any]]:
        statement = (
            select(
                business_metric_values.c.id,
                business_metric_values.c.period_type,
                business_metric_values.c.period_start,
                business_metric_values.c.period_end,
                business_metric_values.c.value,
                business_metric_values.c.target_value,
                business_metric_values.c.previous_value,
                business_metric_values.c.unit,
                business_metric_values.c.currency,
                business_metric_values.c.data_status,
                business_metric_values.c.quality_status,
                business_metric_values.c.as_of,
                business_metric_values.c.source_system,
                business_metric_values.c.source_record_id,
                business_metric_values.c.snapshot_version,
            )
            .where(
                business_metric_values.c.tenant_id == tenant_id,
                business_metric_values.c.metric_definition_id == metric_id,
            )
            .order_by(
                business_metric_values.c.as_of.desc(),
                business_metric_values.c.snapshot_version.desc(),
            )
            .limit(max(1, min(100, limit)))
        )
        async with self.transaction(tenant_id) as unit:
            result = await unit.session.execute(statement)
            return [dict(row) for row in result.mappings()]

    async def enterprise_survey_summary(
        self, tenant_id: str
    ) -> dict[str, Any]:
        async with self.transaction(tenant_id) as unit:
            result = await unit.session.execute(
                select(
                    customer_surveys.c.id,
                    customer_surveys.c.code,
                    customer_surveys.c.name,
                    customer_surveys.c.status,
                    func.count(customer_survey_responses.c.id).label(
                        "response_count"
                    ),
                    func.count(customer_survey_responses.c.id).filter(
                        customer_survey_responses.c.status == "submitted"
                    ).label("submitted_count"),
                )
                .select_from(customer_surveys)
                .outerjoin(
                    customer_survey_responses,
                    and_(
                        customer_survey_responses.c.tenant_id
                        == customer_surveys.c.tenant_id,
                        customer_survey_responses.c.survey_id
                        == customer_surveys.c.id,
                    ),
                )
                .where(customer_surveys.c.tenant_id == tenant_id)
                .group_by(
                    customer_surveys.c.id,
                    customer_surveys.c.code,
                    customer_surveys.c.name,
                    customer_surveys.c.status,
                )
                .order_by(customer_surveys.c.updated_at.desc())
                .limit(12)
            )
            surveys = [dict(row) for row in result.mappings()]
            answers_result = await unit.session.execute(
                select(
                    customer_survey_responses.c.survey_id,
                    customer_survey_responses.c.answers_jsonb,
                )
                .where(
                    customer_survey_responses.c.tenant_id == tenant_id,
                    customer_survey_responses.c.status == "submitted",
                )
                .order_by(customer_survey_responses.c.submitted_at.desc())
                .limit(200)
            )
            sample_sizes: dict[UUID, int] = {}
            answered_question_counts: dict[UUID, dict[str, int]] = {}
            for row in answers_result.mappings():
                survey_id = row["survey_id"]
                sample_sizes[survey_id] = sample_sizes.get(survey_id, 0) + 1
                answers = row["answers_jsonb"]
                if not isinstance(answers, dict):
                    continue
                survey_values = answered_question_counts.setdefault(survey_id, {})
                for question, value in answers.items():
                    answered = (
                        bool(value)
                        if not isinstance(value, list)
                        else any(item not in (None, "") for item in value)
                    )
                    if answered:
                        key = str(question)
                        survey_values[key] = survey_values.get(key, 0) + 1
        for survey in surveys:
            survey_id = survey["id"]
            survey["answer_sample_size"] = sample_sizes.get(survey_id, 0)
            survey["answered_question_counts"] = {
                question: count
                for question, count in sorted(
                    answered_question_counts.get(survey_id, {}).items()
                )[:50]
            }
        return {
            "surveys": surveys,
            "survey_count": len(surveys),
            "response_count": sum(
                int(item["response_count"]) for item in surveys
            ),
            "submitted_count": sum(
                int(item["submitted_count"]) for item in surveys
            ),
        }

    async def create_record(
        self,
        tenant_id: str,
        resource: str,
        values: Mapping[str, Any],
        subject: str,
    ) -> Mapping[str, Any]:
        record_id = uuid7()
        async with self.transaction(tenant_id) as unit:
            return await unit.create_record(
                resource,
                record_id=record_id,
                values=values,
                subject=subject,
            )

    async def create_knowledge_source_with_chunks(
        self,
        tenant_id: str,
        values: Mapping[str, Any],
        chunks: Sequence[str],
        embeddings: Sequence[Sequence[float]],
        subject: str,
    ) -> Mapping[str, Any]:
        source_id = uuid7()
        async with self.transaction(tenant_id) as unit:
            row = await unit.create_record(
                "knowledge-sources",
                record_id=source_id,
                values=values,
                subject=subject,
            )
            await unit.replace_source_chunks(source_id, chunks, embeddings)
            return row

    async def get_public_knowledge_source(
        self, tenant_id: str, public_slug: str
    ) -> dict[str, Any] | None:
        async with self.transaction(tenant_id) as unit:
            result = await unit.session.execute(
                select(
                    knowledge_sources.c.id,
                    knowledge_sources.c.name,
                    knowledge_sources.c.summary,
                    knowledge_sources.c.source_type,
                    knowledge_sources.c.code_name,
                    knowledge_sources.c.uri,
                    knowledge_sources.c.public_slug,
                    knowledge_sources.c.qr_enabled,
                    knowledge_sources.c.qr_label,
                    knowledge_sources.c.chunk_count,
                    knowledge_sources.c.updated_at,
                )
                .where(
                    knowledge_sources.c.tenant_id == tenant_id,
                    knowledge_sources.c.public_slug == public_slug,
                    knowledge_sources.c.is_current.is_(True),
                    knowledge_sources.c.status == "active",
                    knowledge_sources.c.approval_status == "approved",
                    knowledge_sources.c.visibility_scope == "public",
                    or_(
                        knowledge_sources.c.effective_from.is_(None),
                        knowledge_sources.c.effective_from <= func.now(),
                    ),
                    or_(
                        knowledge_sources.c.effective_until.is_(None),
                        knowledge_sources.c.effective_until >= func.now(),
                    ),
                )
                .limit(1)
            )
            row = result.mappings().one_or_none()
        return dict(row) if row is not None else None

    async def retrieve_public_knowledge_chunks(
        self,
        tenant_id: str,
        source_id: UUID,
        embedding: list[float],
        query: str,
        *,
        limit: int = 6,
    ) -> list[dict[str, Any]]:
        if len(embedding) != DEFAULT_EMBED_DIM:
            raise TenantKnowledgeValidationError(
                f"Enterprise knowledge embeddings must have "
                f"{DEFAULT_EMBED_DIM} dimensions."
            )
        statement = text(
            """
            SELECT
                kc.id,
                kc.source_id,
                kc.content,
                kc.chunk_sequence,
                kc.metadata,
                ks.content_version,
                ks.effective_from,
                ks.effective_until,
                ks.name AS source_name,
                ks.code_name,
                ks.source_type::text AS source_type,
                ks.uri,
                ks.updated_at
            FROM knowledge_chunks AS kc
            JOIN knowledge_sources AS ks
              ON ks.tenant_id = kc.tenant_id
             AND ks.id = kc.source_id
            WHERE kc.tenant_id = :tenant_id
              AND kc.source_id = :source_id
              AND kc.retrievable
              AND ks.is_current
              AND ks.status = 'active'
              AND ks.approval_status = 'approved'
              AND ks.visibility_scope = 'public'
              AND (ks.effective_from IS NULL OR ks.effective_from <= NOW())
              AND (ks.effective_until IS NULL OR ks.effective_until >= NOW())
            ORDER BY
                (kc.embedding <=> CAST(:query_vector AS vector))
                - 0.15 * ts_rank_cd(
                    to_tsvector(
                        'simple',
                        coalesce(ks.name, '') || ' ' || kc.content
                    ),
                    plainto_tsquery('simple', :search_text)
                )
            LIMIT :limit
            """
        )
        async with self.transaction(tenant_id) as unit:
            result = await unit.session.execute(
                statement,
                {
                    "tenant_id": tenant_id,
                    "source_id": source_id,
                    "query_vector": to_pgvector(embedding),
                    "search_text": query.strip(),
                    "limit": max(1, min(8, limit)),
                },
            )
            return [dict(row) for row in result.mappings()]

    async def create_pending_knowledge_source(
        self,
        tenant_id: str,
        values: Mapping[str, Any],
        *,
        source_id: UUID,
        work_run_id: UUID,
        subject: str,
        idempotency_key: str,
        input_hash: str,
    ) -> tuple[Mapping[str, Any], Mapping[str, Any]]:
        async with self.transaction(tenant_id) as unit:
            source = await unit.create_record(
                "knowledge-sources",
                record_id=source_id,
                values=values,
                subject=subject,
            )
            run = await unit.create_work_run(
                run_id=work_run_id,
                source_id=source_id,
                subject=subject,
                idempotency_key=idempotency_key,
                input_hash=input_hash,
            )
            await unit.append_audit_event(
                subject=subject,
                action="knowledge_source.ingestion_queued",
                entity_id=source_id,
                work_run_id=work_run_id,
                detail={"source_name": source["name"]},
            )
            return source, run

    async def get_knowledge_source_by_checksum(
        self, tenant_id: str, checksum: str
    ) -> Mapping[str, Any] | None:
        definition = self.query_builder.definition("knowledge-sources")
        async with self.transaction(tenant_id) as unit:
            result = await unit.session.execute(
                select(*definition.selected_fields)
                .where(
                    knowledge_sources.c.tenant_id == tenant_id,
                    knowledge_sources.c.checksum_sha256 == checksum,
                )
                .order_by(knowledge_sources.c.updated_at.desc())
                .limit(1)
            )
            row = result.mappings().one_or_none()
        return dict(row) if row else None

    async def set_ingestion_external_run(
        self, tenant_id: str, work_run_id: UUID, external_run_id: str
    ) -> Mapping[str, Any]:
        async with self.transaction(tenant_id) as unit:
            return await unit.set_work_run_external_id(
                work_run_id, external_run_id
            )

    async def reconcile_ingestion_terminal_status(
        self,
        tenant_id: str,
        source_id: UUID,
        work_run_id: UUID,
        dagster_status: str,
    ) -> None:
        async with self.transaction(tenant_id) as unit:
            await unit.reconcile_ingestion_terminal_status(
                source_id,
                work_run_id,
                dagster_status,
            )

    async def fail_ingestion_submission(
        self,
        tenant_id: str,
        source_id: UUID,
        work_run_id: UUID,
        error_detail: str,
    ) -> None:
        async with self.transaction(tenant_id) as unit:
            await unit.mark_ingestion_submission_failed(
                source_id, work_run_id, error_detail
            )

    async def ingestion_status(
        self, tenant_id: str, source_id: UUID
    ) -> dict[str, Any] | None:
        async with self.transaction(tenant_id) as unit:
            source_result = await unit.session.execute(
                select(
                    knowledge_sources.c.id,
                    knowledge_sources.c.status,
                    knowledge_sources.c.chunk_count,
                ).where(
                    knowledge_sources.c.tenant_id == tenant_id,
                    knowledge_sources.c.id == source_id,
                )
            )
            source = source_result.mappings().one_or_none()
            if source is None:
                return None
            run_result = await unit.session.execute(
                select(
                    ai_work_runs.c.id,
                    ai_work_runs.c.status,
                    ai_work_runs.c.external_run_id,
                    ai_work_runs.c.progress,
                    ai_work_runs.c.error_code,
                    ai_work_runs.c.error_detail,
                    ai_work_runs.c.started_at,
                    ai_work_runs.c.completed_at,
                    ai_work_runs.c.created_at,
                    ai_work_runs.c.updated_at,
                )
                .where(
                    ai_work_runs.c.tenant_id == tenant_id,
                    ai_work_runs.c.resource_type == "knowledge_sources",
                    ai_work_runs.c.resource_id == source_id,
                    ai_work_runs.c.work_type == "knowledge_ingestion",
                )
                .order_by(ai_work_runs.c.created_at.desc())
                .limit(1)
            )
            run = run_result.mappings().one_or_none()
        return {
            "status": source["status"],
            "chunk_count": int(source["chunk_count"] or 0),
            "work_run": dict(run) if run else None,
            "latest_error": (
                run["error_detail"] if run and run["error_detail"] else None
            ),
        }

    async def update_record(
        self,
        tenant_id: str,
        resource: str,
        record_id: UUID,
        values: Mapping[str, Any],
        subject: str,
        *,
        expected_version: int | None = None,
    ) -> Mapping[str, Any]:
        async with self.transaction(tenant_id) as unit:
            return await unit.update_record(
                resource,
                record_id,
                values=values,
                subject=subject,
                expected_version=expected_version,
            )

    async def delete_record(
        self,
        tenant_id: str,
        resource: str,
        record_id: UUID,
        subject: str,
    ) -> None:
        async with self.transaction(tenant_id) as unit:
            await unit.delete_record(
                resource, record_id, subject=subject
            )

    async def import_records(
        self,
        tenant_id: str,
        resource: str,
        rows: Sequence[Mapping[str, Any]],
        subject: str,
    ) -> list[Mapping[str, Any]]:
        imported: list[Mapping[str, Any]] = []
        async with self.transaction(tenant_id) as unit:
            for values in rows:
                imported.append(
                    await unit.create_record(
                        resource,
                        record_id=uuid7(),
                        values=values,
                        subject=subject,
                    )
                )
        return imported

    async def legal_entity_relationships(
        self,
        tenant_id: str,
        entity_id: UUID,
    ) -> dict[str, Any] | None:
        async with self.transaction(tenant_id) as unit:
            entity_result = await unit.session.execute(
                select(legal_entities).where(
                    legal_entities.c.tenant_id == tenant_id,
                    legal_entities.c.id == entity_id,
                )
            )
            entity = entity_result.mappings().one_or_none()
            if entity is None:
                return None
            entity = dict(entity)
            code = entity["legal_entity_code"]

            parent_result = await unit.session.execute(
                select(
                    legal_entities.c.id,
                    legal_entities.c.legal_entity_code,
                    legal_entities.c.legal_name,
                    legal_entities.c.trading_name,
                ).where(
                    legal_entities.c.tenant_id == tenant_id,
                    legal_entities.c.legal_entity_code
                    == entity.get("parent_legal_entity_code"),
                )
            )
            parent_row = parent_result.mappings().one_or_none()
            parent = dict(parent_row) if parent_row is not None else None
            subsidiaries_result = await unit.session.execute(
                select(legal_entities).where(
                    legal_entities.c.tenant_id == tenant_id,
                    legal_entities.c.parent_legal_entity_code == code,
                ).order_by(legal_entities.c.legal_name)
            )
            subsidiaries = [
                dict(row) for row in subsidiaries_result.mappings()
            ]
            descendant_codes = [
                code,
                *(row["legal_entity_code"] for row in subsidiaries),
            ]
            projects_result = await unit.session.execute(
                select(
                    real_estate_projects,
                    func.count(real_estate_units.c.id).label("unit_count"),
                    func.count(real_estate_units.c.id)
                    .filter(real_estate_units.c.inventory_status == "available")
                    .label("available_units"),
                    func.count(real_estate_units.c.id)
                    .filter(real_estate_units.c.inventory_status == "sold")
                    .label("sold_units"),
                )
                .outerjoin(
                    real_estate_units,
                    and_(
                        real_estate_units.c.tenant_id
                        == real_estate_projects.c.tenant_id,
                        real_estate_units.c.project_id
                        == real_estate_projects.c.id,
                    ),
                )
                .where(
                    real_estate_projects.c.tenant_id == tenant_id,
                    real_estate_projects.c.legal_entity_code.in_(
                        descendant_codes
                    ),
                )
                .group_by(real_estate_projects.c.id)
                .order_by(
                    real_estate_projects.c.status,
                    real_estate_projects.c.name,
                )
            )
            projects = [dict(row) for row in projects_result.mappings()]
            project_ids = [row["id"] for row in projects]
            opportunity_result = await unit.session.execute(
                select(investment_opportunities).where(
                    investment_opportunities.c.tenant_id == tenant_id,
                    or_(
                        investment_opportunities.c.legal_entity_code.in_(
                            descendant_codes
                        ),
                        investment_opportunities.c.project_id.in_(
                            project_ids
                        ) if project_ids else investment_opportunities.c.id.is_(None),
                    ),
                ).order_by(investment_opportunities.c.updated_at.desc())
            )
            opportunities = [
                dict(row) for row in opportunity_result.mappings()
            ]
        metrics = {
            "subsidiary_count": len(subsidiaries),
            "project_count": len(projects),
            "unit_count": sum(int(row["unit_count"]) for row in projects),
            "available_units": sum(
                int(row["available_units"]) for row in projects
            ),
            "sold_units": sum(int(row["sold_units"]) for row in projects),
            "opportunity_count": len(opportunities),
            "opportunity_value": float(sum(
                row["asking_price"] or 0 for row in opportunities
            )),
        }
        return {
            "entity": entity,
            "parent": parent,
            "subsidiaries": subsidiaries,
            "projects": projects,
            "opportunities": opportunities,
            "metrics": metrics,
        }

    async def retrieve_enterprise_chunks(
        self,
        tenant_id: str,
        embedding: list[float],
        query: str,
        *,
        limit: int = 6,
        source_ids: Sequence[str] = (),
    ) -> list[dict[str, Any]]:
        if len(embedding) != DEFAULT_EMBED_DIM:
            raise TenantKnowledgeValidationError(
                f"Enterprise knowledge embeddings must have "
                f"{DEFAULT_EMBED_DIM} dimensions."
            )
        clean_query = query.strip()
        async with self.transaction(tenant_id) as unit:
            result = await unit.session.execute(
                RETRIEVE_ENTERPRISE_CHUNKS_SQL,
                {
                    "tenant_id": tenant_id,
                    "query_vector": to_pgvector(embedding),
                    "search_text": clean_query,
                    "limit": max(1, min(12, limit)),
                    "candidate_limit": max(
                        100, min(500, max(1, limit) * 20)
                    ),
                    "restrict_sources": bool(source_ids),
                    "source_ids": json.dumps(
                        [str(value) for value in source_ids]
                    ),
                },
            )
            return [dict(row) for row in result.mappings()]

    async def search_enterprise_records(
        self,
        tenant_id: str,
        resource: str,
        terms: Sequence[str],
        *,
        limit: int = 3,
    ) -> list[dict[str, Any]]:
        definition = self.query_builder.definition(resource)
        normalized_terms = sorted(
            {
                term.strip()[:MAX_FILTER_LENGTH]
                for term in terms
                if isinstance(term, str) and term.strip()
            },
            key=lambda item: (-len(item), item),
        )[:8]
        clauses: list[ColumnElement[bool]] = [
            definition.table.c.tenant_id == tenant_id
        ]
        if normalized_terms:
            clauses.append(
                or_(
                    *[
                        cast(column, String).ilike(
                            f"%{self.query_builder._escape_like(term)}%",
                            escape="\\",
                        )
                        for term in normalized_terms
                        for column in definition.search_fields
                    ]
                )
            )
        statement = (
            select(*definition.selected_fields)
            .where(and_(*clauses))
            .order_by(*definition.order_by)
            .limit(max(1, min(10, limit)))
        )
        async with self.transaction(tenant_id) as unit:
            result = await unit.session.execute(statement)
            return [dict(row) for row in result.mappings()]

    async def find_related_enterprise_sources(
        self,
        tenant_id: str,
        *,
        entities: Sequence[dict[str, Any]],
        search_phrases: Sequence[str],
        limit: int = 6,
    ) -> list[dict[str, Any]]:
        opportunity_ids = [
            UUID(str(entity["record_id"]))
            for entity in entities
            if entity.get("resource") == "opportunities"
            and entity.get("record_id")
        ]
        project_ids = [
            UUID(str(entity["record_id"]))
            for entity in entities
            if entity.get("resource") == "projects"
            and entity.get("record_id")
        ]
        legal_entity_codes = [
            str(entity["code"])
            for entity in entities
            if entity.get("resource") == "legal-entities"
            and entity.get("code")
        ]
        relationship_filters: list[ColumnElement[bool]] = []
        if opportunity_ids:
            relationship_filters.append(
                knowledge_sources.c.opportunity_id.in_(opportunity_ids)
            )
        if project_ids:
            relationship_filters.append(
                knowledge_sources.c.project_id.in_(project_ids)
            )
        if legal_entity_codes:
            relationship_filters.append(
                knowledge_sources.c.legal_entity_code.in_(legal_entity_codes)
            )
        phrases = [
            phrase[:MAX_FILTER_LENGTH]
            for phrase in search_phrases
            if len(phrase.strip()) >= 3
        ][:8]
        if not relationship_filters and not phrases:
            return []
        lexical_filter = or_(
            *[
                cast(column, String).ilike(
                    f"%{self.query_builder._escape_like(phrase)}%",
                    escape="\\",
                )
                for phrase in phrases
                for column in (
                    knowledge_sources.c.name,
                    knowledge_sources.c.code_name,
                    knowledge_sources.c.source_type,
                )
            ]
        ) if phrases else None
        source_filters = list(relationship_filters)
        if lexical_filter is not None:
            source_filters.append(lexical_filter)
        statement = (
            select(
                knowledge_sources.c.id,
                knowledge_sources.c.name,
                knowledge_sources.c.code_name,
                knowledge_sources.c.source_type,
                knowledge_sources.c.uri,
                knowledge_sources.c.legal_entity_code,
                knowledge_sources.c.project_id,
                knowledge_sources.c.opportunity_id,
                knowledge_sources.c.updated_at,
            )
            .where(
                knowledge_sources.c.tenant_id == tenant_id,
                knowledge_sources.c.status == "active",
                knowledge_sources.c.approval_status == "approved",
                knowledge_sources.c.visibility_scope.in_(
                    ["internal", "partner", "public"]
                ),
                or_(*source_filters),
                or_(
                    knowledge_sources.c.effective_from.is_(None),
                    knowledge_sources.c.effective_from <= func.now(),
                ),
                or_(
                    knowledge_sources.c.effective_until.is_(None),
                    knowledge_sources.c.effective_until >= func.now(),
                ),
            )
            .order_by(knowledge_sources.c.updated_at.desc())
            .limit(max(1, min(12, limit)))
        )
        async with self.transaction(tenant_id) as unit:
            result = await unit.session.execute(statement)
            return [dict(row) for row in result.mappings()]

    async def enterprise_metric_values(
        self, tenant_id: str, *, limit: int = 30
    ) -> list[dict[str, Any]]:
        statement = (
            select(
                business_metric_values,
                business_metric_definitions.c.metric_code,
                business_metric_definitions.c.name.label("metric_name"),
                business_metric_definitions.c.category,
                business_metric_definitions.c.direction,
                business_metric_definitions.c.freshness_sla_minutes,
                business_metric_definitions.c.owner_unit,
            )
            .join(
                business_metric_definitions,
                and_(
                    business_metric_definitions.c.tenant_id
                    == business_metric_values.c.tenant_id,
                    business_metric_definitions.c.id
                    == business_metric_values.c.metric_definition_id,
                ),
            )
            .where(business_metric_values.c.tenant_id == tenant_id)
            .order_by(
                business_metric_values.c.as_of.desc(),
                business_metric_values.c.snapshot_version.desc(),
                business_metric_definitions.c.metric_code.asc(),
            )
            .limit(max(1, min(100, limit)))
        )
        async with self.transaction(tenant_id) as unit:
            result = await unit.session.execute(statement)
            return [dict(row) for row in result.mappings()]

    async def enterprise_analytics(
        self,
        tenant_id: str,
        query: EnterpriseAnalyticsQuery,
    ) -> dict[str, Any]:
        async with self.transaction(tenant_id) as unit:
            result = await unit.session.execute(
                query.statement,
                {"tenant_id": tenant_id},
            )
            rows = list(result.mappings())
        return {
            "entity": query.data_entity,
            "title": query.title,
            "rows": rows,
        }

    async def executive_brief(
        self, tenant_id: str
    ) -> tuple[Mapping[str, Any] | None, list[dict[str, Any]]]:
        async with self.transaction(tenant_id) as unit:
            brief_result = await unit.session.execute(
                select(executive_briefs)
                .where(executive_briefs.c.tenant_id == tenant_id)
                .order_by(
                    executive_briefs.c.brief_date.desc(),
                    executive_briefs.c.version.desc(),
                )
                .limit(1)
            )
            brief = brief_result.mappings().one_or_none()
            action_query = (
                select(
                    management_actions.c.id,
                    management_actions.c.brief_id,
                    management_actions.c.project_id,
                    management_actions.c.metric_value_id,
                    management_actions.c.title,
                    management_actions.c.description,
                    management_actions.c.owner_subject,
                    management_actions.c.owner_unit,
                    management_actions.c.priority,
                    management_actions.c.status,
                    management_actions.c.due_at,
                    management_actions.c.resolved_at,
                    management_actions.c.resolution,
                    management_actions.c.created_at,
                    management_actions.c.updated_at,
                )
                .where(management_actions.c.tenant_id == tenant_id)
                .order_by(
                    management_actions.c.priority.asc(),
                    management_actions.c.due_at.asc(),
                    management_actions.c.created_at.desc(),
                )
            )
            if brief is not None:
                action_query = action_query.where(
                    or_(
                        management_actions.c.brief_id == brief["id"],
                        management_actions.c.brief_id.is_(None),
                    )
                )
            action_result = await unit.session.execute(action_query)
            actions = [dict(row) for row in action_result.mappings()]
        return (dict(brief) if brief else None, actions)

    async def create_management_action(
        self,
        tenant_id: str,
        *,
        subject: str,
        title: str,
        description: str | None,
        owner_subject: str,
        owner_unit: str | None,
        priority: str,
        due_at: datetime | None,
        source_ref: Mapping[str, Any],
    ) -> dict[str, Any]:
        async with self.transaction(tenant_id) as unit:
            action_id = uuid7()
            brief_result = await unit.session.execute(
                select(executive_briefs.c.id)
                .where(executive_briefs.c.tenant_id == tenant_id)
                .order_by(
                    executive_briefs.c.brief_date.desc(),
                    executive_briefs.c.version.desc(),
                )
                .limit(1)
            )
            brief_id = brief_result.scalar_one_or_none()
            result = await unit.session.execute(
                insert(management_actions).values(
                    id=action_id,
                    tenant_id=tenant_id,
                    brief_id=brief_id,
                    title=title,
                    description=description,
                    owner_subject=owner_subject,
                    owner_unit=owner_unit,
                    priority=priority,
                    status="open",
                    due_at=due_at,
                    source_ref=dict(source_ref),
                    created_by=subject,
                ).returning(
                    management_actions.c.id,
                    management_actions.c.brief_id,
                    management_actions.c.title,
                    management_actions.c.description,
                    management_actions.c.owner_subject,
                    management_actions.c.owner_unit,
                    management_actions.c.priority,
                    management_actions.c.status,
                    management_actions.c.due_at,
                    management_actions.c.created_at,
                    management_actions.c.updated_at,
                )
            )
            row = result.mappings().one()
            await unit.append_audit_event(
                subject=subject,
                action="management_action.created",
                entity_type="management_actions",
                entity_id=action_id,
                detail={"title": title, "priority": priority, "status": "open"},
            )
            return dict(row)

    async def update_management_action(
        self,
        tenant_id: str,
        *,
        action_id: UUID,
        subject: str,
        status: str,
        resolution: str | None,
        field_updates: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        async with self.transaction(tenant_id) as unit:
            existing_result = await unit.session.execute(
                select(
                    management_actions.c.id,
                    management_actions.c.status,
                    management_actions.c.title,
                ).where(
                    management_actions.c.tenant_id == tenant_id,
                    management_actions.c.id == action_id,
                )
            )
            existing = existing_result.mappings().one_or_none()
            if existing is None:
                raise TenantKnowledgeNotFoundError("Management action not found.")

            allowed_transitions = {
                "open": {"assigned", "in_progress", "blocked", "resolved", "cancelled"},
                "assigned": {"in_progress", "blocked", "resolved", "cancelled"},
                "in_progress": {"blocked", "resolved", "cancelled"},
                "blocked": {"assigned", "in_progress", "resolved", "cancelled"},
                "resolved": set(),
                "cancelled": set(),
            }
            current_status = str(existing["status"])
            if status != current_status and status not in allowed_transitions.get(
                current_status,
                set(),
            ):
                raise TenantKnowledgeConflictError(
                    f"Cannot transition management action from {current_status} to {status}."
                )

            values: dict[str, Any] = {
                "status": status,
                "updated_at": func.now(),
            }
            if field_updates:
                for field_name, value in field_updates.items():
                    if field_name in {
                        "title",
                        "description",
                        "owner_subject",
                        "owner_unit",
                        "priority",
                        "due_at",
                    }:
                        values[field_name] = value
            if status == "resolved":
                if status != current_status:
                    values["resolved_at"] = func.now()
                if resolution is not None:
                    values["resolution"] = resolution
            elif status == "cancelled":
                if status != current_status:
                    values["resolved_at"] = func.now()
                if resolution is not None:
                    values["resolution"] = resolution
            else:
                values["resolved_at"] = None
                values["resolution"] = None

            result = await unit.session.execute(
                update(management_actions)
                .where(
                    management_actions.c.tenant_id == tenant_id,
                    management_actions.c.id == action_id,
                )
                .values(**values)
                .returning(
                    management_actions.c.id,
                    management_actions.c.title,
                    management_actions.c.description,
                    management_actions.c.owner_subject,
                    management_actions.c.owner_unit,
                    management_actions.c.priority,
                    management_actions.c.status,
                    management_actions.c.due_at,
                    management_actions.c.resolved_at,
                    management_actions.c.resolution,
                    management_actions.c.created_at,
                    management_actions.c.updated_at,
                )
            )
            row = result.mappings().one()
            await unit.append_audit_event(
                subject=subject,
                action="management_action.status_changed",
                entity_type="management_actions",
                entity_id=action_id,
                detail={
                    "title": existing["title"],
                    "before_status": existing["status"],
                    "after_status": status,
                },
            )
            return dict(row)

    async def investment_pipeline(
        self, tenant_id: str
    ) -> list[dict[str, Any]]:
        scenario_count = (
            select(func.count())
            .select_from(investment_scenarios)
            .where(
                investment_scenarios.c.tenant_id
                == investment_opportunities.c.tenant_id,
                investment_scenarios.c.opportunity_id
                == investment_opportunities.c.id,
            )
            .correlate(investment_opportunities)
            .scalar_subquery()
            .label("scenario_count")
        )
        report_count = (
            select(func.count())
            .select_from(investment_reports)
            .where(
                investment_reports.c.tenant_id
                == investment_opportunities.c.tenant_id,
                investment_reports.c.opportunity_id
                == investment_opportunities.c.id,
            )
            .correlate(investment_opportunities)
            .scalar_subquery()
            .label("report_count")
        )
        latest_report_status = (
            select(investment_reports.c.status)
            .where(
                investment_reports.c.tenant_id
                == investment_opportunities.c.tenant_id,
                investment_reports.c.opportunity_id
                == investment_opportunities.c.id,
            )
            .order_by(
                investment_reports.c.version.desc(),
                investment_reports.c.generated_at.desc(),
            )
            .limit(1)
            .correlate(investment_opportunities)
            .scalar_subquery()
            .label("latest_report_status")
        )
        async with self.transaction(tenant_id) as unit:
            result = await unit.session.execute(
                select(
                    investment_opportunities,
                    real_estate_projects.c.project_code,
                    real_estate_projects.c.name.label("project_name"),
                    scenario_count,
                    report_count,
                    latest_report_status,
                )
                .select_from(
                    investment_opportunities.outerjoin(
                        real_estate_projects,
                        and_(
                            real_estate_projects.c.tenant_id
                            == investment_opportunities.c.tenant_id,
                            real_estate_projects.c.id
                            == investment_opportunities.c.project_id,
                        ),
                    )
                )
                .where(investment_opportunities.c.tenant_id == tenant_id)
                .order_by(
                    investment_opportunities.c.updated_at.desc(),
                    investment_opportunities.c.name.asc(),
                )
            )
            return [dict(row) for row in result.mappings()]

    async def investment_opportunity_detail(
        self, tenant_id: str, opportunity_id: UUID
    ) -> tuple[Mapping[str, Any] | None, list[dict[str, Any]], list[dict[str, Any]]]:
        async with self.transaction(tenant_id) as unit:
            opportunity_result = await unit.session.execute(
                select(investment_opportunities).where(
                    investment_opportunities.c.tenant_id == tenant_id,
                    investment_opportunities.c.id == opportunity_id,
                )
            )
            opportunity = opportunity_result.mappings().one_or_none()
            if opportunity is None:
                return None, [], []
            scenario_result = await unit.session.execute(
                select(investment_scenarios)
                .where(
                    investment_scenarios.c.tenant_id == tenant_id,
                    investment_scenarios.c.opportunity_id == opportunity_id,
                )
                .order_by(
                    investment_scenarios.c.scenario_code.asc(),
                    investment_scenarios.c.version.desc(),
                )
            )
            report_result = await unit.session.execute(
                select(investment_reports)
                .where(
                    investment_reports.c.tenant_id == tenant_id,
                    investment_reports.c.opportunity_id == opportunity_id,
                )
                .order_by(
                    investment_reports.c.version.desc(),
                    investment_reports.c.generated_at.desc(),
                )
            )
            return (
                dict(opportunity),
                [dict(row) for row in scenario_result.mappings()],
                [dict(row) for row in report_result.mappings()],
            )

    async def project_performance(
        self, tenant_id: str
    ) -> list[dict[str, Any]]:
        inventory_counts = (
            select(
                real_estate_units.c.project_id,
                real_estate_units.c.inventory_status,
                func.count().label("count"),
            )
            .where(real_estate_units.c.tenant_id == tenant_id)
            .group_by(
                real_estate_units.c.project_id,
                real_estate_units.c.inventory_status,
            )
        )
        metric_values = (
            select(
                business_metric_values,
                business_metric_definitions.c.metric_code,
                business_metric_definitions.c.name.label("metric_name"),
                business_metric_definitions.c.category,
                business_metric_definitions.c.direction,
                business_metric_definitions.c.freshness_sla_minutes,
                business_metric_definitions.c.owner_unit,
            )
            .join(
                business_metric_definitions,
                and_(
                    business_metric_definitions.c.tenant_id
                    == business_metric_values.c.tenant_id,
                    business_metric_definitions.c.id
                    == business_metric_values.c.metric_definition_id,
                ),
            )
            .where(business_metric_values.c.tenant_id == tenant_id)
            .order_by(
                business_metric_values.c.as_of.desc(),
                business_metric_values.c.snapshot_version.desc(),
            )
        )
        async with self.transaction(tenant_id) as unit:
            project_result = await unit.session.execute(
                select(real_estate_projects)
                .where(real_estate_projects.c.tenant_id == tenant_id)
                .order_by(
                    real_estate_projects.c.status.asc(),
                    real_estate_projects.c.name.asc(),
                )
            )
            projects = [dict(row) for row in project_result.mappings()]
            inventory_result = await unit.session.execute(inventory_counts)
            metric_result = await unit.session.execute(metric_values)
            profile_count_result = await unit.session.execute(
                text("""
                    SELECT metadata ->> 'project_id' AS project_id,
                           count(*) AS customer_profile_count
                    FROM customer_profile
                    WHERE tenant_id = :tenant_id
                      AND metadata ->> 'project_id' IS NOT NULL
                    GROUP BY metadata ->> 'project_id'
                """),
                {"tenant_id": tenant_id},
            )

        inventory_by_project: dict[UUID, dict[str, int]] = {}
        for row in inventory_result.mappings():
            inventory_by_project.setdefault(row["project_id"], {})[
                row["inventory_status"]
            ] = int(row["count"])
        metrics_by_project: dict[UUID, dict[str, dict[str, Any]]] = {}
        profile_counts = {
            str(row["project_id"]): int(row["customer_profile_count"])
            for row in profile_count_result.mappings()
        }
        for row in metric_result.mappings():
            project_id = row["project_id"]
            if project_id is None:
                continue
            project_metrics = metrics_by_project.setdefault(project_id, {})
            project_metrics.setdefault(row["metric_code"], dict(row))
        for project in projects:
            project_id = project["id"]
            project["inventory_summary"] = inventory_by_project.get(project_id, {})
            project["metrics"] = list(
                metrics_by_project.get(project_id, {}).values()
            )
            project["customer_profile_count"] = profile_counts.get(
                str(project_id), 0
            )
        return projects

    async def project_customer_profiles(
        self,
        tenant_id: str,
        project_id: UUID,
        *,
        page: int,
        page_size: int,
        search: str | None = None,
        profile_kind: str | None = None,
    ) -> dict[str, Any] | None:
        async with self.transaction(tenant_id) as unit:
            project = await unit.session.execute(
                CUSTOMER_PROFILE_PROJECT_SQL,
                {"tenant_id": tenant_id, "project_id": project_id},
            )
            project_row = project.mappings().first()
            if project_row is None:
                return None
            search_sql = ""
            parameters: dict[str, Any] = {
                "tenant_id": tenant_id,
                "project_id": str(project_id),
                "page_size": page_size,
                "offset": (page - 1) * page_size,
            }
            if search:
                search_sql = """
                    AND (
                        coalesce(full_name, '') ILIKE :search
                        OR coalesce(email, '') ILIKE :search
                        OR coalesce(phone, '') ILIKE :search
                    )
                """
                parameters["search"] = f"%{search}%"
            kind_sql = ""
            if profile_kind:
                kind_sql = "AND profile_kind = :profile_kind"
                parameters["profile_kind"] = profile_kind
            kind_counts_result = await unit.session.execute(
                text("""
                    SELECT profile_kind, count(*) AS total
                    FROM customer_profile
                    WHERE tenant_id = :tenant_id
                      AND metadata ->> 'project_id' = :project_id
                      AND profile_kind IN ('lead', 'customer')
                    GROUP BY profile_kind
                """),
                parameters,
            )
            kind_counts = {
                str(row["profile_kind"]): int(row["total"])
                for row in kind_counts_result.mappings()
            }
            count_result = await unit.session.execute(
                text(f"""
                    SELECT count(*) AS total
                    FROM customer_profile
                    WHERE tenant_id = :tenant_id
                      AND metadata ->> 'project_id' = :project_id
                      {kind_sql}
                      {search_sql}
                """),
                parameters,
            )
            total = int(count_result.scalar_one())
            rows = await unit.session.execute(
                text(f"""
                    SELECT cdp_profile_id, profile_kind, profile_status,
                           full_name, email, phone, age, gender,
                           preferred_language, last_contact_at, metadata,
                           created_at, updated_at
                    FROM customer_profile
                    WHERE tenant_id = :tenant_id
                      AND metadata ->> 'project_id' = :project_id
                      {kind_sql}
                      {search_sql}
                    ORDER BY
                      CASE profile_kind WHEN 'customer' THEN 0 ELSE 1 END,
                      last_contact_at DESC NULLS LAST,
                      full_name
                    LIMIT :page_size OFFSET :offset
                """),
                parameters,
            )
        return {
            "project_id": project_row["id"],
            "project_name": project_row["name"],
            "items": [dict(row) for row in rows.mappings()],
            "total": total,
            "page": page,
            "page_size": page_size,
            "has_next": page * page_size < total,
            "lead_count": kind_counts.get("lead", 0),
            "customer_count": kind_counts.get("customer", 0),
        }

    async def customer_profiles(
        self,
        tenant_id: str,
        *,
        page: int,
        page_size: int,
        search: str | None = None,
        profile_kind: str | None = None,
        profile_status: str | None = None,
    ) -> dict[str, Any]:
        async with self.transaction(tenant_id) as unit:
            parameters: dict[str, Any] = {
                "tenant_id": tenant_id,
                "page_size": page_size,
                "offset": (page - 1) * page_size,
                "chat_retention_days": CHAT_HISTORY_RETENTION_DAYS,
            }
            filters = []
            if search:
                filters.append("""
                    AND (
                        coalesce(cp.full_name, '') ILIKE :search
                        OR coalesce(cp.email, '') ILIKE :search
                        OR coalesce(cp.phone, '') ILIKE :search
                        OR cp.cdp_profile_id ILIKE :search
                    )
                """)
                parameters["search"] = f"%{search}%"
            if profile_kind:
                filters.append("AND cp.profile_kind = :profile_kind")
                parameters["profile_kind"] = profile_kind
            if profile_status:
                filters.append("AND cp.profile_status = :profile_status")
                parameters["profile_status"] = profile_status
            filter_sql = "\n".join(filters)

            kind_counts_result = await unit.session.execute(
                text("""
                    SELECT profile_kind, count(*) AS total
                    FROM customer_profile
                    WHERE tenant_id = :tenant_id
                    GROUP BY profile_kind
                """),
                parameters,
            )
            status_counts_result = await unit.session.execute(
                text("""
                    SELECT profile_status, count(*) AS total
                    FROM customer_profile
                    WHERE tenant_id = :tenant_id
                    GROUP BY profile_status
                """),
                parameters,
            )
            count_result = await unit.session.execute(
                text(f"""
                    SELECT count(*) AS total
                    FROM customer_profile AS cp
                    WHERE cp.tenant_id = :tenant_id
                      {filter_sql}
                """),
                parameters,
            )
            total = int(count_result.scalar_one())
            rows = await unit.session.execute(
                text(f"""
                    SELECT cp.cdp_profile_id, cp.profile_kind, cp.profile_status,
                           cp.full_name, cp.email, cp.phone, cp.country, cp.age,
                           cp.gender, cp.preferred_language, cp.last_contact_at,
                           cp.data_classification, cp.metadata, cp.created_at,
                           cp.updated_at, rp.name AS project_name,
                           (
                               SELECT count(*)
                               FROM customer_survey_responses AS csr
                               WHERE csr.tenant_id = cp.tenant_id
                                 AND csr.customer_profile_id = cp.cdp_profile_id
                                 AND csr.status = 'submitted'
                           ) AS survey_count,
                           (
                               SELECT count(*)
                               FROM chat_messages AS cm
                               WHERE cm.tenant_id = cp.tenant_id
                                 AND cm.cdp_profile_id = cp.cdp_profile_id
                                 AND cm.role = 'user'
                                 AND cm.created_at >= NOW()
                                     - (:chat_retention_days * INTERVAL '1 day')
                           ) AS question_count,
                           GREATEST(
                               cp.updated_at,
                               coalesce(cp.last_contact_at, '-infinity'::timestamptz),
                               coalesce((
                                   SELECT max(csr.submitted_at)
                                   FROM customer_survey_responses AS csr
                                   WHERE csr.tenant_id = cp.tenant_id
                                     AND csr.customer_profile_id = cp.cdp_profile_id
                               ), '-infinity'::timestamptz),
                               coalesce((
                                   SELECT max(cm.created_at)
                                   FROM chat_messages AS cm
                                   WHERE cm.tenant_id = cp.tenant_id
                                     AND cm.cdp_profile_id = cp.cdp_profile_id
                                     AND cm.created_at >= NOW()
                                         - (:chat_retention_days * INTERVAL '1 day')
                               ), '-infinity'::timestamptz)
                           ) AS last_activity_at
                    FROM customer_profile AS cp
                    LEFT JOIN real_estate_projects AS rp
                      ON rp.tenant_id = cp.tenant_id
                     AND rp.id::text = cp.metadata ->> 'project_id'
                    WHERE cp.tenant_id = :tenant_id
                      {filter_sql}
                    ORDER BY last_activity_at DESC NULLS LAST,
                             cp.full_name ASC NULLS LAST,
                             cp.cdp_profile_id ASC
                    LIMIT :page_size OFFSET :offset
                """),
                parameters,
            )
        return {
            "items": [dict(row) for row in rows.mappings()],
            "total": total,
            "page": page,
            "page_size": page_size,
            "has_next": page * page_size < total,
            "kind_counts": {
                str(row["profile_kind"]): int(row["total"])
                for row in kind_counts_result.mappings()
            },
            "status_counts": {
                str(row["profile_status"]): int(row["total"])
                for row in status_counts_result.mappings()
            },
        }

    async def customer_profile_detail(
        self,
        tenant_id: str,
        cdp_profile_id: str,
    ) -> dict[str, Any] | None:
        async with self.transaction(tenant_id) as unit:
            profile_result = await unit.session.execute(
                CUSTOMER_PROFILE_DETAIL_SQL,
                {
                    "tenant_id": tenant_id,
                    "cdp_profile_id": cdp_profile_id,
                },
            )
            profile = profile_result.mappings().one_or_none()
            if profile is None:
                return None
            activity_result = await unit.session.execute(
                CUSTOMER_PROFILE_ACTIVITY_SQL,
                {
                    "tenant_id": tenant_id,
                    "cdp_profile_id": cdp_profile_id,
                    "chat_retention_days": CHAT_HISTORY_RETENTION_DAYS,
                },
            )
        return {
            "profile": dict(profile),
            "recent_activity": [
                dict(row) for row in activity_result.mappings()
            ],
        }

    async def update_customer_profile(
        self,
        tenant_id: str,
        cdp_profile_id: str,
        updates: Mapping[str, Any],
        subject: str = "system",
    ) -> Mapping[str, Any] | None:
        allowed_fields = (
            "full_name",
            "email",
            "phone",
            "country",
            "age",
            "gender",
            "preferred_language",
            "profile_kind",
            "profile_status",
            "last_contact_at",
            "data_classification",
            "metadata",
        )
        values = {
            field: updates[field]
            for field in allowed_fields
            if field in updates
        }
        if not values:
            raise TenantKnowledgeValidationError(
                "At least one profile field is required."
            )
        assignments = ", ".join(
            (
                f"{field} = CAST(:{field} AS JSONB)"
                if field == "metadata"
                else f"{field} = :{field}"
            )
            for field in values
        )
        parameters = {
            "tenant_id": tenant_id,
            "cdp_profile_id": cdp_profile_id,
            **values,
        }
        if "metadata" in values:
            parameters["metadata"] = (
                "null" if values["metadata"] is None else json.dumps(values["metadata"])
            )
        async with self.transaction(tenant_id) as unit:
            current_result = await unit.session.execute(
                text("""
                    SELECT cdp_profile_id, profile_kind, profile_status,
                           full_name, email, phone, country, age, gender,
                           preferred_language, data_classification,
                           last_contact_at, metadata, created_at, updated_at
                    FROM customer_profile
                    WHERE tenant_id = :tenant_id
                      AND cdp_profile_id = :cdp_profile_id
                    FOR UPDATE
                """),
                parameters,
            )
            current = current_result.mappings().one_or_none()
            if current is None:
                return None
            await self._validate_customer_profile_project(
                unit, tenant_id, values.get("metadata")
            )
            result = await unit.session.execute(
                text(f"""
                    UPDATE customer_profile
                    SET {assignments}, updated_at = NOW()
                    WHERE tenant_id = :tenant_id
                      AND cdp_profile_id = :cdp_profile_id
                    RETURNING cdp_profile_id, profile_kind, profile_status,
                              full_name, email, phone, country, age, gender,
                              preferred_language, data_classification,
                              last_contact_at, metadata, created_at, updated_at
                """),
                parameters,
            )
            result_row = result.mappings().one_or_none()
            row = dict(result_row) if result_row is not None else None
            if row is not None:
                await unit.append_audit_event(
                    subject=subject,
                    action="updated",
                    entity_type="customer_profiles",
                    entity_id=uuid5(
                        NAMESPACE_URL, f"{tenant_id}:{cdp_profile_id}"
                    ),
                    detail={
                        "source": "data_management",
                        "cdp_profile_id": cdp_profile_id,
                        "fields": sorted(values),
                    },
                    before_hash=_record_hash(dict(current)),
                    after_hash=_record_hash(dict(row)),
                )
        return row

    @staticmethod
    async def _validate_customer_profile_project(
        unit: TenantKnowledgeUnitOfWork,
        tenant_id: str,
        metadata: Any,
    ) -> None:
        if metadata is None:
            return
        project_id = metadata.get("project_id") if isinstance(metadata, dict) else None
        if project_id is None:
            return
        try:
            parsed_project_id = UUID(str(project_id))
        except (TypeError, ValueError) as exc:
            raise TenantKnowledgeValidationError(
                "Customer profile project_id must be a UUID."
            ) from exc
        result = await unit.session.execute(
            select(real_estate_projects.c.id).where(
                real_estate_projects.c.tenant_id == tenant_id,
                real_estate_projects.c.id == parsed_project_id,
            )
        )
        if result.scalar_one_or_none() is None:
            raise TenantKnowledgeValidationError(
                "Customer profile project does not belong to this tenant."
            )

    async def delete_customer_profile(
        self,
        tenant_id: str,
        cdp_profile_id: str,
        subject: str = "system",
    ) -> bool:
        parameters = {
            "tenant_id": tenant_id,
            "cdp_profile_id": cdp_profile_id,
        }
        async with self.transaction(tenant_id) as unit:
            profile = await unit.session.execute(
                text("""
                    SELECT cdp_profile_id, profile_kind, profile_status,
                           full_name, email, phone, country, age, gender,
                           preferred_language, data_classification,
                           last_contact_at, metadata, created_at, updated_at
                    FROM customer_profile
                    WHERE tenant_id = :tenant_id
                      AND cdp_profile_id = :cdp_profile_id
                    FOR UPDATE
                """),
                parameters,
            )
            current_profile = profile.mappings().one_or_none()
            if current_profile is None:
                return False
            await unit.session.execute(
                text("""
                    UPDATE customer_survey_responses
                    SET customer_profile_id = NULL, updated_at = NOW()
                    WHERE tenant_id = :tenant_id
                      AND customer_profile_id = :cdp_profile_id
                """),
                parameters,
            )
            await unit.session.execute(
                text("""
                    UPDATE sales_leads
                    SET cdp_profile_id = NULL, updated_at = NOW()
                    WHERE tenant_id = :tenant_id
                      AND cdp_profile_id = :cdp_profile_id
                """),
                parameters,
            )
            for table_name in (
                "persona_consents",
                "persona_goals",
                "persona_states",
            ):
                await unit.session.execute(
                    text(f"""
                        UPDATE {table_name}
                        SET cdp_profile_id = NULL
                        WHERE tenant_id = :tenant_id
                          AND cdp_profile_id = :cdp_profile_id
                    """),
                    parameters,
                )
            result = await unit.session.execute(
                text("""
                    DELETE FROM customer_profile
                    WHERE tenant_id = :tenant_id
                      AND cdp_profile_id = :cdp_profile_id
                    RETURNING cdp_profile_id
                """),
                parameters,
            )
            deleted = result.scalar_one_or_none() is not None
            if deleted:
                await unit.append_audit_event(
                    subject=subject,
                    action="deleted",
                    entity_type="customer_profiles",
                    entity_id=uuid5(
                        NAMESPACE_URL, f"{tenant_id}:{cdp_profile_id}"
                    ),
                    detail={
                        "source": "data_management",
                        "cdp_profile_id": cdp_profile_id,
                    },
                    before_hash=_record_hash(
                        dict(current_profile)
                    ),
                )
            return deleted

    async def create_customer_profile(
        self,
        tenant_id: str,
        values: Mapping[str, Any],
        subject: str = "system",
    ) -> Mapping[str, Any]:
        async with self.transaction(tenant_id) as unit:
            return await self._insert_customer_profile(
                unit, tenant_id, values, subject
            )

    async def import_customer_profiles(
        self,
        tenant_id: str,
        rows: Sequence[Mapping[str, Any]],
        subject: str = "system",
    ) -> list[Mapping[str, Any]]:
        imported = []
        async with self.transaction(tenant_id) as unit:
            for values in rows:
                imported.append(
                    await self._insert_customer_profile(
                        unit, tenant_id, values, subject
                    )
                )
        return imported

    async def _insert_customer_profile(
        self,
        unit: TenantKnowledgeUnitOfWork,
        tenant_id: str,
        values: Mapping[str, Any],
        subject: str,
    ) -> Mapping[str, Any]:
        await self._validate_customer_profile_project(
            unit, tenant_id, values.get("metadata")
        )
        parameters = {"tenant_id": tenant_id, **values}
        result = await unit.session.execute(
            text("""
                INSERT INTO customer_profile (
                    tenant_id, cdp_profile_id, profile_kind, profile_status,
                    full_name, email, phone, country, age, gender,
                    preferred_language, last_contact_at, data_classification,
                    metadata
                ) VALUES (
                    :tenant_id, :cdp_profile_id, :profile_kind, :profile_status,
                    :full_name, :email, :phone, :country, :age, :gender,
                    :preferred_language, :last_contact_at, :data_classification,
                    CAST(:metadata AS JSONB)
                )
                RETURNING cdp_profile_id, profile_kind, profile_status,
                          full_name, email, phone, country, age, gender,
                          preferred_language, last_contact_at,
                          data_classification, metadata, created_at, updated_at
            """),
            {
                **parameters,
                "metadata": json.dumps(parameters.get("metadata") or {}),
            },
        )
        row = dict(result.mappings().one())
        await unit.append_audit_event(
            subject=subject,
            action="created",
            entity_type="customer_profiles",
            entity_id=uuid5(
                NAMESPACE_URL,
                f"{tenant_id}:{row['cdp_profile_id']}",
            ),
            detail={
                "source": "data_management",
                "cdp_profile_id": row["cdp_profile_id"],
            },
            after_hash=_record_hash(row),
        )
        return row

    async def close(self) -> None:
        if self.engine is not None:
            await self.engine.dispose()
