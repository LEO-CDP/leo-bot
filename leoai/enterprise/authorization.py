from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from time import monotonic
from typing import Any, Mapping, Sequence
from uuid import UUID

from leoai.enterprise.models import (
    TenantIdentity,
    ExecutiveRole,
    identity_can_access,
    normalize_executive_role,
    RESPONSIBLE_TEAM_ALIASES,
)


SUPPORTED_RESOURCE_TYPES = frozenset({
    "tenant",
    "legal_entity",
    "project",
    "unit",
    "opportunity",
    "business_metric",
    "knowledge_source",
    "customer_profile",
    "survey",
    "work_run",
    "audit_event",
    "overview",
    "executive_brief",
    "project_performance",
    "investment_pipeline",
    "department",
})
SUPPORTED_GRANT_PERMISSIONS = frozenset({
    "read",
    "view",
    "write",
    "manage",
    "approve",
    "review",
    "export",
})
TENANT_WIDE_SCOPE_ROLES: frozenset[ExecutiveRole] = frozenset({
    "Super Admin",
    "CEO / Executive",
    "Business Director",
})
RESOURCE_TYPE_ALIASES: dict[str, str] = {
    "legal-entities": "legal_entity",
    "legal_entity": "legal_entity",
    "legal_entities": "legal_entity",
    "projects": "project",
    "project": "project",
    "real_estate_project": "project",
    "units": "unit",
    "unit": "unit",
    "opportunities": "opportunity",
    "opportunity": "opportunity",
    "investment_opportunity": "opportunity",
    "metrics": "business_metric",
    "business_metric": "business_metric",
    "knowledge-sources": "knowledge_source",
    "knowledge_source": "knowledge_source",
    "customer-profiles": "customer_profile",
    "customer_profile": "customer_profile",
    "surveys": "survey",
    "survey": "survey",
    "executive-brief": "project",
    "project-performance": "project",
    "investment-pipeline": "opportunity",
    "tenant": "tenant",
    "department": "department",
    "overview": "overview",
    "work-runs": "work_run",
    "work_run": "work_run",
    "ai_work_run": "work_run",
    "audit-events": "audit_event",
    "audit_event": "audit_event",
    "domain_audit_event": "audit_event",
}
ACTION_ALIASES: dict[str, str] = {
    "view": "view",
    "read": "view",
    "manage": "manage",
    "write": "manage",
    "approve": "approve",
    "review": "approve",
    "export": "export",
}


@dataclass(frozen=True)
class ScopeGrant:
    id: UUID
    principal_subject: str
    resource_type: str
    resource_id: UUID | None
    resource_key: str | None
    legal_entity_code: str | None
    project_id: UUID | None
    role: str
    permissions: frozenset[str]
    valid_from: datetime
    valid_until: datetime | None

    @classmethod
    def from_row(cls, row: Mapping[str, Any]) -> "ScopeGrant":
        return cls(
            id=row["id"],
            principal_subject=str(row["principal_subject"]),
            resource_type=normalize_resource_type(row["resource_type"]),
            resource_id=row.get("resource_id"),
            resource_key=row.get("resource_key"),
            legal_entity_code=row.get("legal_entity_code"),
            project_id=row.get("project_id"),
            role=str(row["role"]),
            permissions=frozenset(str(value) for value in row["permissions"]),
            valid_from=row["valid_from"],
            valid_until=row.get("valid_until"),
        )


def normalize_resource_type(value: str) -> str:
    normalized = RESOURCE_TYPE_ALIASES.get(value.strip().casefold())
    if normalized is None:
        raise ValueError(f"Unsupported scoped resource type: {value}.")
    return normalized


def normalize_grant_permissions(values: Sequence[str]) -> list[str]:
    permissions = sorted({
        ACTION_ALIASES[value.strip().casefold()]
        for value in values
        if value.strip().casefold() in ACTION_ALIASES
    })
    if len(permissions) != len(set(permissions)) or not permissions:
        raise ValueError("At least one supported grant permission is required.")
    return permissions


class ScopedAccessPolicy:
    def __init__(self, repository: Any, cache_ttl_seconds: int = 1):
        self.repository = repository
        self.cache_ttl = timedelta(seconds=max(1, cache_ttl_seconds))
        self._grant_cache: dict[
            tuple[str, str, tuple[str, ...]],
            tuple[float, tuple[ScopeGrant, ...]],
        ] = {}

    async def grants(self, identity: TenantIdentity) -> tuple[ScopeGrant, ...]:
        role_names = tuple(sorted(
            normalized
            for value in identity.roles
            if (normalized := normalize_executive_role(value)) is not None
        ))
        key = (identity.tenant_id, identity.subject, role_names)
        cached = self._grant_cache.get(key)
        if cached and monotonic() - cached[0] < self.cache_ttl.total_seconds():
            return cached[1]
        rows = await self.repository.effective_access_grants(
            identity.tenant_id, identity.subject, role_names
        )
        grants = []
        for row in rows:
            try:
                grants.append(ScopeGrant.from_row(row))
            except (KeyError, TypeError, ValueError):
                continue
        grants = tuple(grants)
        self._grant_cache[key] = (monotonic(), grants)
        return grants

    def invalidate(self, tenant_id: str, subject: str | None = None) -> None:
        for key in list(self._grant_cache):
            if key[0] == tenant_id and (
                subject is None
                or key[1] == subject
                or subject.startswith("role:")
            ):
                self._grant_cache.pop(key, None)

    async def allows(
        self,
        identity: TenantIdentity,
        resource: str,
        action: str = "view",
        record: Mapping[str, Any] | None = None,
    ) -> bool:
        normalized_action = ACTION_ALIASES.get(action.casefold())
        if normalized_action is None:
            return False
        if not identity_can_access(
            identity,
            resource,
            "view" if normalized_action in {"approve", "export"} else action,
        ):
            return False
        role = next(
            (
                normalized
                for value in identity.roles
                if (normalized := normalize_executive_role(value)) is not None
            ),
            "",
        )
        if role in TENANT_WIDE_SCOPE_ROLES:
            return True
        try:
            expected_type = normalize_resource_type(resource)
        except ValueError:
            return False
        now = datetime.now(timezone.utc)
        for grant in await self.grants(identity):
            if (
                grant.resource_type not in {
                    "tenant", expected_type, "legal_entity", "project",
                    "department",
                }
                or grant.valid_from > now
                or (grant.valid_until is not None and grant.valid_until <= now)
            ):
                continue
            grant_role = normalize_executive_role(grant.role)
            if grant_role is None or grant_role != role:
                continue
            grant_actions = {
                ACTION_ALIASES[item]
                for item in grant.permissions
                if item in ACTION_ALIASES
            }
            if normalized_action not in grant_actions:
                continue
            if record is None:
                return True
            if self._record_matches(grant, expected_type, record):
                return True
        return False

    @staticmethod
    def _record_matches(
        grant: ScopeGrant,
        expected_type: str,
        record: Mapping[str, Any],
    ) -> bool:
        if grant.resource_type == "tenant":
            return not any((
                grant.resource_id,
                grant.legal_entity_code,
                grant.project_id,
            ))
        metadata = record.get("metadata")
        metadata = metadata if isinstance(metadata, dict) else {}
        if grant.resource_type == "department":
            grant_department = normalize_executive_role(grant.resource_key or "")
            record_owner = str(
                record.get("owner_unit") or metadata.get("owner_unit") or ""
            )
            record_department = normalize_executive_role(
                RESPONSIBLE_TEAM_ALIASES.get(record_owner, record_owner)
            )
            return bool(
                grant_department
                and record_department
                and grant_department == record_department
            )
        record_id = str(record.get("id") or record.get("cdp_profile_id") or "")
        record_identities = {
            value
            for value in (
                record.get("id"),
                record.get("cdp_profile_id"),
                record.get("metric_definition_id"),
                record.get("code"),
                record.get("metric_code"),
            )
            if value not in (None, "")
        }
        record_identities = {str(value) for value in record_identities}
        if grant.resource_id and str(grant.resource_id) not in record_identities:
            if grant.resource_type == expected_type:
                return False
        if (
            grant.resource_key
            and grant.resource_key != record_id
            and grant.resource_key != str(record.get("code") or "")
        ):
            return False
        record_code = (
            record.get("legal_entity_code") or metadata.get("legal_entity_code")
        )
        raw_project = record.get("project_id") or metadata.get("project_id")
        if raw_project is None:
            project_ids = metadata.get("project_ids")
            raw_project = (
                project_ids[0]
                if isinstance(project_ids, list) and project_ids
                else None
            )
        record_project = str(raw_project or "")
        if grant.legal_entity_code and grant.legal_entity_code != record_code:
            return False
        if (
            grant.project_id
            and str(grant.project_id) != record_project
            and str(grant.project_id) != record_id
        ):
            return False
        if grant.resource_type == "legal_entity":
            return bool(grant.legal_entity_code) and grant.legal_entity_code == record_code
        if grant.resource_type == "project":
            return bool(grant.project_id) and str(grant.project_id) in {
                record_id,
                record_project,
            }
        return not any((
            grant.resource_id,
            grant.resource_key,
            grant.legal_entity_code,
            grant.project_id,
        )) or bool(
            (
                grant.resource_id
                and str(grant.resource_id) in record_identities
            )
            or (grant.resource_key and grant.resource_key in record_identities)
        )

    @staticmethod
    def validate_grant(
        resource_type: str,
        permissions: Sequence[str],
    ) -> tuple[str, list[str]]:
        normalized_type = normalize_resource_type(resource_type)
        if normalized_type not in SUPPORTED_RESOURCE_TYPES:
            raise ValueError("Unsupported resource type.")
        unsupported = sorted(
            set(value.casefold() for value in permissions)
            - SUPPORTED_GRANT_PERMISSIONS
        )
        if unsupported:
            raise ValueError(
                f"Unsupported grant permission: {unsupported[0]}."
            )
        return normalized_type, normalize_grant_permissions(permissions)


def identity_has_tenant_wide_scope(identity: TenantIdentity) -> bool:
    return any(
        normalized in TENANT_WIDE_SCOPE_ROLES
        for value in identity.roles
        if (normalized := normalize_executive_role(value)) is not None
    )
