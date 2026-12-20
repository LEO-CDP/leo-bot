from fastapi import FastAPI
from fastapi.testclient import TestClient
from fastapi import HTTPException
import json
import pytest
from types import SimpleNamespace

pytest.importorskip("fastapi_keycloak")

from leobot_router import leobot_admin_router as admin
from leoai.enterprise.auth import (
    EXECUTIVE_ROLE_CODES,
    EXECUTIVE_ROLE_ORDER,
    executive_role_code,
    executive_role_from_code,
    hash_password,
    verify_password,
)
from leoai.enterprise.models import (
    normalize_executive_role,
    normalize_executive_permissions,
)


def test_admin_session_uses_sliding_thirty_minute_ttl(monkeypatch):
    stored = {}

    class Redis:
        def setex(self, key, ttl, value):
            stored["setex"] = (key, ttl, value)

        def get(self, key):
            stored["get"] = key
            return stored["setex"][2]

        def expire(self, key, ttl):
            stored["expire"] = (key, ttl)

    monkeypatch.setattr(admin, "REDIS_CLIENT", Redis())

    session_id = admin.create_redis_session(
        {"preferred_username": "ceo"},
        {"auth_provider": "local"},
    )
    session = admin.get_session_from_redis(session_id)

    assert stored["setex"][1] == 30 * 60
    assert stored["expire"] == (session_id, 30 * 60)
    assert session["user"]["preferred_username"] == "ceo"
    assert session["expires_at"] - session["issued_at"] == 30 * 60


def test_oidc_claims_verify_issuer_audience_and_nonce(monkeypatch):
    monkeypatch.setenv("KEYCLOAK_URL", "https://id.example.com")
    monkeypatch.setenv("KEYCLOAK_REALM", "enterprise")
    monkeypatch.setattr(admin, "keycloak_client_id", "leo")
    monkeypatch.setattr(
        admin,
        "keycloak_openid",
        SimpleNamespace(
            algorithms=["RS256"],
            _decode_token=lambda **_kwargs: {
                "iss": "https://id.example.com/realms/enterprise",
                "aud": "leo",
                "nonce": "expected",
                "sub": "user-1",
            },
        ),
    )

    claims = admin._validate_oidc_claims("token", expected_nonce="expected")
    assert claims["sub"] == "user-1"
    monkeypatch.setattr(
        admin.keycloak_openid,
        "_decode_token",
        lambda **_kwargs: {
            "iss": "https://attacker.example.com/realms/enterprise",
            "aud": "leo",
            "nonce": "expected",
        },
    )
    with pytest.raises(ValueError, match="issuer"):
        admin._validate_oidc_claims("token", expected_nonce="expected")


def test_login_uri_uses_state_nonce_and_pkce(monkeypatch):
    monkeypatch.setattr(
        admin,
        "keycloak_openid",
        SimpleNamespace(
            login_uri=(
                "https://id.example.com/auth?client_id=leo&response_type=code"
            )
        ),
    )
    uri = admin._keycloak_login_uri("state", "nonce", "challenge")
    assert "state=state" in uri
    assert "nonce=nonce" in uri
    assert "code_challenge=challenge" in uri
    assert "code_challenge_method=S256" in uri


def test_oauth_state_is_single_use(monkeypatch):
    values = {
        "admin-oauth-state:state": json.dumps({
            "nonce": "nonce",
            "code_verifier": "verifier",
        })
    }
    redis = SimpleNamespace(
        getdel=lambda key: values.pop(key, None)
    )
    monkeypatch.setattr(admin, "REDIS_CLIENT", redis)

    assert admin._consume_oauth_state("state") == ("nonce", "verifier")
    with pytest.raises(ValueError, match="replayed"):
        admin._consume_oauth_state("state")


def test_production_api_mutations_require_matching_csrf(monkeypatch):
    from leobot_apps import main_app

    monkeypatch.setattr(main_app, "LEOBOT_DEV_MODE", False)
    client = TestClient(main_app.create_app())

    public_shape = client.post("/api/v1/public-mutation", json={})
    client.cookies.set("leobot_admin_session", "session")
    client.cookies.set("leobot_admin_csrf", "csrf-value")
    rejected = client.post(
        "/api/v1/tenant-knowledge/missing",
        json={},
    )
    accepted_shape = client.post(
        "/api/v1/tenant-knowledge/missing",
        json={},
        headers={"X-CSRF-Token": "csrf-value"},
    )

    assert public_shape.status_code != 403
    assert rejected.status_code == 403
    assert accepted_shape.status_code != 403


def configure_session(monkeypatch, user):
    monkeypatch.setattr(admin, "LEOBOT_DEV_MODE", False)
    monkeypatch.setattr(admin, "keycloak_openid", object())
    monkeypatch.setattr(
        admin,
        "get_session_from_redis",
        lambda session_id: {
            "user": user,
            "token": {},
        } if session_id == "valid-session" else None,
    )
    monkeypatch.setattr(
        admin.dashboard_user_service,
        "refresh_external_authorization",
        lambda _tenant_id, _provider, subject: {
            "id": 1,
            "tenant_id": "enterprise",
            "display_name": "SSO Executive",
            "email": "admin@example.test",
            "username": "admin",
            "role": "CEO / Executive",
            "permissions": normalize_executive_permissions(
                "CEO / Executive", None
            ),
            "disabled": False,
        },
    )


def test_admin_principal_requires_role_tenant_and_subject(monkeypatch):
    configure_session(monkeypatch, {
        "sub": "user-123",
        "realm_access": {"roles": ["leo-admin"]},
        "tenant_id": "enterprise",
    })

    principal = admin.require_authenticated_admin(
        sid=None, authorization=None, admin_session="valid-session"
    )

    assert principal["subject"] == "user-123"
    assert principal["tenant_id"] == "enterprise"
    assert principal["roles"] == ["CEO / Executive", "leo-admin"]


@pytest.mark.parametrize("user", [
    {
        "sub": "user-123",
        "realm_access": {"roles": ["viewer"]},
        "tenant_id": "enterprise",
    },
    {
        "sub": "user-123",
        "realm_access": {"roles": ["leo-admin"]},
    },
    {
        "realm_access": {"roles": ["leo-admin"]},
        "tenant_id": "enterprise",
    },
])
def test_admin_principal_rejects_incomplete_authorization(monkeypatch, user):
    configure_session(monkeypatch, user)

    with pytest.raises(HTTPException) as exc_info:
        admin.require_authenticated_admin(
            sid=None, authorization=None, admin_session="valid-session"
        )

    assert exc_info.value.status_code == 403


def test_admin_principal_rejects_missing_or_expired_session(monkeypatch):
    configure_session(monkeypatch, {
        "sub": "user-123",
        "realm_access": {"roles": ["leo-admin"]},
        "tenant_id": "enterprise",
    })

    with pytest.raises(HTTPException) as missing:
        admin.require_authenticated_admin(sid=None, authorization=None)
    with pytest.raises(HTTPException) as expired:
        admin.require_authenticated_admin(
            sid=None, authorization=None, admin_session="expired-session"
        )

    assert missing.value.status_code == 401
    assert expired.value.status_code == 401


def test_local_principal_refreshes_database_role_permissions(monkeypatch):
    configure_session(monkeypatch, {
        "sub": "local:7",
        "auth_provider": "local",
        "realm_access": {"roles": ["leo-admin", "Sales"]},
        "tenant_id": "enterprise",
        "dashboard_permissions": {
            "enterprise-chat": {"view": True, "manage": False},
        },
    })
    monkeypatch.setattr(admin, "LEOBOT_DEV_MODE", True)
    monkeypatch.setattr(
        admin.dashboard_user_service,
        "refresh_local_authorization",
        lambda tenant_id, user_id: {
            "id": user_id,
            "tenant_id": tenant_id,
            "display_name": "Updated Sales User",
            "email": "sales@example.test",
            "username": "sales",
            "role": "Finance",
            "permissions": normalize_executive_permissions("Finance", None),
        },
    )

    principal = admin.require_authenticated_admin(
        sid="valid-session", authorization=None
    )

    assert principal["roles"] == ["Finance", "leo-admin"]
    assert principal["permissions"]["metrics"]["manage"] is True
    assert principal["user"]["name"] == "Updated Sales User"


def test_local_principal_rejects_deactivated_account(monkeypatch):
    configure_session(monkeypatch, {
        "sub": "local:7",
        "auth_provider": "local",
        "realm_access": {"roles": ["leo-admin", "Sales"]},
        "tenant_id": "enterprise",
    })
    monkeypatch.setattr(admin, "LEOBOT_DEV_MODE", True)
    monkeypatch.setattr(
        admin.dashboard_user_service,
        "refresh_local_authorization",
        lambda _tenant_id, _user_id: None,
    )

    with pytest.raises(HTTPException) as exc_info:
        admin.require_authenticated_admin(
            sid="valid-session", authorization=None
        )

    assert exc_info.value.status_code == 403


def test_sso_principal_uses_database_authorization_when_user_is_provisioned(
    monkeypatch,
):
    configure_session(monkeypatch, {
        "sub": "keycloak-sales-123",
        "realm_access": {"roles": ["leo-admin", "Sales"]},
        "tenant_id": "enterprise",
    })
    monkeypatch.setattr(
        admin.dashboard_user_service,
        "refresh_external_authorization",
        lambda tenant_id, provider, subject: {
            "id": 42,
            "tenant_id": tenant_id,
            "display_name": "Database Finance User",
            "email": "finance@example.test",
            "username": "finance-user",
            "role": "Finance",
            "permissions": normalize_executive_permissions("Finance", None),
            "disabled": False,
        },
    )

    principal = admin.require_authenticated_admin(
        sid=None, authorization=None, admin_session="valid-session"
    )

    assert principal["roles"] == ["Finance", "leo-admin"]
    assert principal["permissions"]["metrics"]["manage"] is True
    assert principal["user"]["name"] == "Database Finance User"


def test_sso_principal_rejects_disabled_provisioned_user(monkeypatch):
    configure_session(monkeypatch, {
        "sub": "keycloak-sales-123",
        "realm_access": {"roles": ["leo-admin", "Sales"]},
        "tenant_id": "enterprise",
    })
    monkeypatch.setattr(
        admin.dashboard_user_service,
        "refresh_external_authorization",
        lambda _tenant_id, _provider, _subject: {
            "id": 42,
            "disabled": True,
        },
    )

    with pytest.raises(HTTPException) as exc_info:
        admin.require_authenticated_admin(
            sid=None, authorization=None, admin_session="valid-session"
        )

    assert exc_info.value.status_code == 403


def test_sso_principal_rejects_unprovisioned_user(monkeypatch):
    configure_session(monkeypatch, {
        "sub": "keycloak-unknown",
        "realm_access": {"roles": ["leo-admin"]},
        "tenant_id": "enterprise",
    })
    monkeypatch.setattr(
        admin.dashboard_user_service,
        "refresh_external_authorization",
        lambda *_args: None,
    )

    with pytest.raises(HTTPException) as exc_info:
        admin.require_authenticated_admin(
            sid=None, authorization=None, admin_session="valid-session"
        )

    assert exc_info.value.status_code == 403


def test_dashboard_executive_roles_are_normalized():
    principal = {
        "roles": ["leo-admin", "sales", "DIRECTOR", "ceo"],
    }

    assert admin._dashboard_executive_roles(principal) == [
        "CEO / Executive",
        "Business Director",
        "Sales",
    ]


def test_twelve_role_codes_round_trip_and_legacy_aliases_normalize():
    assert len(EXECUTIVE_ROLE_ORDER) == 12
    for role in EXECUTIVE_ROLE_ORDER:
        role_code = executive_role_code(role)
        assert EXECUTIVE_ROLE_CODES[role] == role_code
        assert executive_role_from_code(role_code) == role

    assert normalize_executive_role("CEO") == "CEO / Executive"
    assert normalize_executive_role("Director") == "Business Director"
    assert normalize_executive_role("office_admin") == "Office Administration"
    assert normalize_executive_role("office admin") == "Office Administration"


def test_dashboard_password_hash_is_salted_and_verifiable():
    encoded = hash_password("Leo@2026", "test-salt")

    assert encoded != "Leo@2026"
    assert verify_password("Leo@2026", encoded)
    assert not verify_password("wrong-password", encoded)


def test_permission_matrix_applies_custom_entity_access():
    permissions = normalize_executive_permissions(
        "Sales",
        {
            "legal-entities": {"view": True, "manage": False},
            "opportunities": {"view": False, "manage": True},
        },
    )

    assert permissions["legal-entities"]["view"] is True
    assert permissions["opportunities"] == {"view": False, "manage": False}
    assert permissions["user-management"]["view"] is False


def test_development_login_creates_role_bound_session(monkeypatch):
    monkeypatch.setattr(admin, "LEOBOT_DEV_MODE", True)
    monkeypatch.setattr(
        admin.dashboard_user_service,
        "authenticate",
        lambda tenant, username, password: {
            "id": 1,
            "tenant_id": tenant,
            "display_name": "Demo CEO",
            "email": "ceo@example.test",
            "username": username,
            "role": "CEO",
            "permissions": {
                "legal-entities": {"view": False, "manage": False},
            },
        },
    )
    captured = {}
    monkeypatch.setattr(
        admin,
        "create_redis_session",
        lambda user, token: captured.update(user=user, token=token) or "sid:test",
    )
    app = FastAPI()
    app.include_router(admin.router)

    response = TestClient(app).post(
        "/admin/login",
        json={
            "tenant_id": "enterprise_demo",
            "username": "ceo",
            "password": "Leo@2026",
        },
    )

    assert response.status_code == 200
    assert (
        response.json()["redirect"]
        == "/admin?sid=sid:test&view=enterprise-chat"
    )
    assert captured["user"]["realm_access"]["roles"] == [
        "leo-admin",
        "CEO / Executive",
    ]
    assert (
        captured["user"]["dashboard_permissions"]["legal-entities"]["view"]
        is True
    )
    assert all(
        actions == {"view": True, "manage": True}
        for actions in captured["user"]["dashboard_permissions"].values()
    )


def test_dashboard_user_options_are_available_to_authenticated_sales(monkeypatch):
    app = FastAPI()
    app.include_router(admin.router)
    app.dependency_overrides[admin.require_authenticated_admin] = lambda: {
        "tenant_id": "enterprise_demo",
        "subject": "local:2",
        "roles": ["leo-admin", "Sales"],
        "user": {"preferred_username": "sales"},
    }
    monkeypatch.setattr(
        admin.dashboard_user_service,
        "list_users",
        lambda tenant_id: [
            {
                "id": 2,
                "subject": "local:2",
                "display_name": "Sales Owner",
                "email": "sales-owner@example.test",
                "username": "sales-owner",
                "role": "Sales",
                "is_active": True,
            }
        ],
    )

    response = TestClient(app).get("/api/v1/dashboard-user-options")

    assert response.status_code == 200
    assert response.json() == [{
        "id": 2,
        "subject": "local:2",
        "display_name": "Sales Owner",
        "email": "sales-owner@example.test",
        "username": "sales-owner",
        "role": "Sales",
        "is_active": True,
    }]


def test_dashboard_user_management_requires_ceo(monkeypatch):
    app = FastAPI()
    app.include_router(admin.router)
    app.dependency_overrides[admin.require_authenticated_admin] = lambda: {
        "tenant_id": "enterprise_demo",
        "subject": "local:2",
        "roles": ["leo-admin", "Sales"],
        "user": {"preferred_username": "sales"},
    }

    response = TestClient(app).get("/api/v1/dashboard-users")

    assert response.status_code == 403
    assert response.json()["detail"] == "Sales cannot manage dashboard users."


def test_hr_cannot_assign_it_security_or_custom_business_permissions():
    app = FastAPI()
    app.include_router(admin.router)
    app.dependency_overrides[admin.require_authenticated_admin] = lambda: {
        "tenant_id": "enterprise_demo",
        "subject": "local:hr",
        "roles": ["leo-admin", "HR"],
        "user": {"preferred_username": "hr"},
    }
    client = TestClient(app)

    role_response = client.post(
        "/api/v1/dashboard-users",
        json={
            "display_name": "IT User",
            "email": "it@example.test",
            "username": "it-user",
            "role": "IT & Security",
            "password": "Leo@2026",
            "permissions": {},
        },
    )
    assert role_response.status_code == 403
    assert "cannot assign" in role_response.json()["detail"]

    custom_permissions = normalize_executive_permissions(
        "Sales",
        {"user-management": {"view": True, "manage": True}},
    )
    permission_response = client.post(
        "/api/v1/dashboard-users",
        json={
            "display_name": "Sales User",
            "email": "sales@example.test",
            "username": "sales-user",
            "role": "Sales",
            "password": "Leo@2026",
            "permissions": custom_permissions,
        },
    )
    assert permission_response.status_code == 422
    assert "must use the default permission preset" in permission_response.json()["detail"]
