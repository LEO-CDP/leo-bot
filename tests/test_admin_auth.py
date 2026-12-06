from fastapi import HTTPException
import pytest

pytest.importorskip("fastapi_keycloak")

from leobot_router import leobot_admin_router as admin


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


def test_admin_principal_requires_role_tenant_and_subject(monkeypatch):
    configure_session(monkeypatch, {
        "sub": "user-123",
        "realm_access": {"roles": ["leo-admin"]},
        "tenant_id": "enterprise",
    })

    principal = admin.require_authenticated_admin(
        sid="valid-session", authorization=None
    )

    assert principal["subject"] == "user-123"
    assert principal["tenant_id"] == "enterprise"
    assert principal["roles"] == ["leo-admin"]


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
            sid="valid-session", authorization=None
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
            sid="expired-session", authorization=None
        )

    assert missing.value.status_code == 401
    assert expired.value.status_code == 401
