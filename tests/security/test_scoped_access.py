from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from leoai.enterprise.authorization import (
    ScopedAccessPolicy,
    normalize_resource_type,
)
from leoai.enterprise.models import TenantIdentity, normalize_executive_permissions
from leobot_router import leobot_tenant_knowledge_router as tenant_router


class GrantRepository:
    def __init__(self):
        self.rows = []
        self.calls = 0
        self.role_names = ()

    async def effective_access_grants(
        self, tenant_id, subject, role_names=()
    ):
        self.calls += 1
        self.role_names = role_names
        assert tenant_id == "enterprise"
        assert subject == "sales@example.test"
        return [row for row in self.rows]


def identity(role: str = "Sales") -> TenantIdentity:
    return TenantIdentity(
        tenant_id="enterprise",
        subject="sales@example.test",
        roles=[role],
        permissions=normalize_executive_permissions(role, None),
    )


def grant(**updates):
    now = datetime.now(timezone.utc)
    value = {
        "id": uuid4(),
        "principal_subject": "sales@example.test",
        "resource_type": "project",
        "resource_id": None,
        "legal_entity_code": None,
        "project_id": uuid4(),
        "role": "Sales",
        "permissions": ["view"],
        "valid_from": now - timedelta(minutes=1),
        "valid_until": now + timedelta(hours=1),
    }
    value.update(updates)
    return value


@pytest.mark.asyncio
async def test_non_tenant_role_fails_closed_without_matching_grant():
    repository = GrantRepository()
    policy = ScopedAccessPolicy(repository)

    assert not await policy.allows(
        identity(),
        "projects",
        "view",
        {"id": uuid4(), "legal_entity_code": "ENTITY_A"},
    )
    assert repository.calls == 1


@pytest.mark.asyncio
async def test_project_grant_only_authorizes_records_in_that_project():
    repository = GrantRepository()
    project_id = uuid4()
    repository.rows.append(grant(project_id=project_id))
    policy = ScopedAccessPolicy(repository)

    assert await policy.allows(
        identity(),
        "units",
        "view",
        {"id": uuid4(), "project_id": project_id},
    )
    assert not await policy.allows(
        identity(),
        "units",
        "view",
        {"id": uuid4(), "project_id": uuid4()},
    )


@pytest.mark.asyncio
async def test_metric_definition_grant_applies_to_metric_values():
    repository = GrantRepository()
    definition_id = uuid4()
    repository.rows.append(grant(
        resource_type="business_metric",
        resource_id=definition_id,
        project_id=None,
    ))
    policy = ScopedAccessPolicy(repository)

    assert await policy.allows(
        identity(),
        "metrics",
        "view",
        {
            "id": uuid4(),
            "metric_definition_id": definition_id,
        },
    )


@pytest.mark.asyncio
async def test_grant_permissions_are_action_specific():
    repository = GrantRepository()
    project_id = uuid4()
    repository.rows.append(grant(
        project_id=project_id,
        permissions=["read"],
    ))
    policy = ScopedAccessPolicy(repository)
    record = {"id": project_id}

    assert await policy.allows(identity(), "projects", "view", record)
    assert not await policy.allows(identity(), "projects", "manage", record)


@pytest.mark.asyncio
async def test_record_owner_is_explicitly_scoped_to_the_authenticated_subject():
    repository = GrantRepository()
    policy = ScopedAccessPolicy(repository)
    record = {
        "id": uuid4(),
        "owner_subject": "sales@example.test",
    }

    assert not await policy.allows(
        identity(), "knowledge-sources", "view", record
    )
    record["owner_subject"] = "other@example.test"
    assert not await policy.allows(
        identity(), "knowledge-sources", "view", record
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("role", ["Super Admin", "CEO / Executive", "Business Director"])
async def test_explicit_tenant_wide_roles_do_not_require_row_grants(role):
    repository = GrantRepository()
    policy = ScopedAccessPolicy(repository)

    assert await policy.allows(
        identity(role),
        "projects",
        "view",
        {"id": uuid4()},
    )
    assert repository.calls == 0


@pytest.mark.asyncio
async def test_grant_cache_is_invalidated_after_revoke():
    repository = GrantRepository()
    project_id = uuid4()
    repository.rows.append(grant(project_id=project_id))
    policy = ScopedAccessPolicy(repository)
    principal = identity()

    assert await policy.allows(
        principal, "projects", "view", {"id": project_id}
    )
    repository.rows.clear()
    assert await policy.allows(
        principal, "projects", "view", {"id": project_id}
    )
    policy.invalidate("enterprise", principal.subject)
    assert not await policy.allows(
        principal, "projects", "view", {"id": project_id}
    )
    assert repository.calls == 2


@pytest.mark.asyncio
async def test_role_group_grant_is_resolved_for_every_group_member():
    repository = GrantRepository()
    project_id = uuid4()
    repository.rows.append(grant(
        principal_subject="role:Sales",
        project_id=project_id,
        permissions=["read"],
    ))
    policy = ScopedAccessPolicy(repository)

    assert await policy.allows(
        identity("Sales"),
        "projects",
        "view",
        {"id": project_id},
    )
    assert repository.role_names == ("Sales",)


@pytest.mark.asyncio
async def test_grant_role_must_match_active_department_role():
    repository = GrantRepository()
    project_id = uuid4()
    repository.rows.append(grant(
        principal_subject="role:Sales",
        project_id=project_id,
        role="Finance",
    ))

    assert not await ScopedAccessPolicy(repository).allows(
        identity("Sales"),
        "projects",
        "view",
        {"id": project_id},
    )


@pytest.mark.asyncio
async def test_department_grant_matches_record_owner_unit():
    repository = GrantRepository()
    repository.rows.append(grant(
        resource_type="department",
        resource_id=None,
        resource_key="Sales",
        project_id=None,
    ))
    policy = ScopedAccessPolicy(repository)

    assert await policy.allows(
        identity("Sales"),
        "projects",
        "view",
        {"id": uuid4(), "owner_unit": "Khối Kinh doanh"},
    )
    assert not await policy.allows(
        identity("Sales"),
        "projects",
        "view",
        {"id": uuid4(), "owner_unit": "Finance"},
    )


@pytest.mark.asyncio
async def test_role_group_tenant_grant_authorizes_permitted_modules_only():
    repository = GrantRepository()
    repository.rows.append(grant(
        principal_subject="role:Sales",
        resource_type="tenant",
        resource_id=None,
        project_id=None,
        permissions=["view"],
    ))
    policy = ScopedAccessPolicy(repository)

    assert await policy.allows(
        identity("Sales"),
        "projects",
        "view",
        {"id": uuid4()},
    )
    assert not await policy.allows(
        identity("Sales"),
        "legal-entities",
        "view",
        {"id": uuid4()},
    )


def test_grant_registry_rejects_unknown_actions_and_resource_types():
    with pytest.raises(ValueError, match="Unsupported scoped resource type"):
        ScopedAccessPolicy.validate_grant("unsupported", ["read"])
    with pytest.raises(ValueError, match="Unsupported grant permission"):
        ScopedAccessPolicy.validate_grant("project", ["delete"])


@pytest.mark.parametrize(
    ("resource", "expected"),
    [
        ("legal-entities", "legal_entity"),
        ("projects", "project"),
        ("units", "unit"),
        ("opportunities", "opportunity"),
        ("metrics", "business_metric"),
        ("knowledge-sources", "knowledge_source"),
        ("customer-profiles", "customer_profile"),
        ("surveys", "survey"),
        ("work-runs", "work_run"),
        ("audit-events", "audit_event"),
        ("overview", "overview"),
    ],
)
def test_enterprise_resource_registry_normalizes_catalog_resources(
    resource,
    expected,
):
    assert normalize_resource_type(resource) == expected


@pytest.mark.asyncio
async def test_work_runs_and_audit_events_fail_closed_without_exception():
    policy = ScopedAccessPolicy(GrantRepository())

    assert not await policy.allows(
        identity("Sales"),
        "work-runs",
        "view",
        {"id": uuid4()},
    )
    assert not await policy.allows(
        identity("Sales"),
        "audit-events",
        "view",
        {"id": uuid4()},
    )


@pytest.mark.asyncio
async def test_unknown_resource_never_returns_a_server_error():
    policy = ScopedAccessPolicy(GrantRepository())

    assert not await policy.allows(
        identity(),
        "unsupported-resource",
        "view",
        {"id": uuid4()},
    )


@pytest.mark.asyncio
async def test_unknown_persisted_grant_resource_is_ignored():
    repository = GrantRepository()
    repository.rows.append(grant(
        resource_type="unsupported-resource",
        project_id=None,
    ))
    policy = ScopedAccessPolicy(repository)

    assert not await policy.allows(
        identity(),
        "projects",
        "view",
        {"id": uuid4()},
    )


def test_grant_api_is_restricted_to_authorized_administrators(monkeypatch):
    app = FastAPI()
    app.include_router(tenant_router.router)
    principal = {
        "tenant_id": "enterprise",
        "subject": "admin@example.test",
        "roles": ["leo-admin", "CEO / Executive"],
        "active_dashboard_role": "CEO / Executive",
    }
    app.dependency_overrides[
        tenant_router.require_user_admin
    ] = lambda: principal
    captured = {}

    async def create_grant(tenant_id, **values):
        captured.update(tenant_id=tenant_id, **values)
        return {
            "id": str(uuid4()),
            **values,
        }

    monkeypatch.setattr(tenant_router.service, "create_access_grant", create_grant)
    monkeypatch.setattr(
        tenant_router.service.access_policy, "invalidate", lambda *args: None
    )
    response = TestClient(app).post(
        "/api/v1/tenant-knowledge/access-grants",
        json={
            "principal_subject": "partner@example.test",
            "resource_type": "project",
            "project_id": str(uuid4()),
            "role": "Business Partner",
            "permissions": ["read"],
        },
    )

    assert response.status_code == 201
    assert captured["tenant_id"] == "enterprise"
    assert captured["permissions"] == ["view"]
    assert captured["principal_type"] == "user"

    role_grant = TestClient(app).post(
        "/api/v1/tenant-knowledge/access-grants",
        json={
            "principal_type": "role",
            "resource_type": "project",
            "project_id": str(uuid4()),
            "role": "Sales",
            "permissions": ["view", "export"],
        },
    )
    assert role_grant.status_code == 201
    assert captured["principal_type"] == "role"
    assert captured["principal_subject"] == "role:Sales"

    principal["active_dashboard_role"] = "HR"
    denied = TestClient(app).post(
        "/api/v1/tenant-knowledge/access-grants",
        json={
            "principal_subject": "partner@example.test",
            "resource_type": "project",
            "role": "Business Partner",
            "permissions": ["read"],
        },
    )
    assert denied.status_code == 403

