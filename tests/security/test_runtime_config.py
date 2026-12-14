import os
import subprocess
import sys

import pytest

from leobot_apps.main_config import parse_allowed_origins


@pytest.mark.parametrize(
    "raw",
    [
        "*",
        "https://example.com/path",
        "javascript:alert(1)",
        "https://example.com?source=test",
        "https://example.com#fragment",
    ],
)
def test_cors_rejects_wildcards_and_non_origins(raw):
    with pytest.raises(ValueError, match="CORS_ALLOWED_ORIGINS"):
        parse_allowed_origins(raw)


def test_cors_accepts_unique_normalized_http_origins():
    assert parse_allowed_origins(
        "https://admin.example.com/, http://localhost:3000, "
        "https://admin.example.com"
    ) == [
        "https://admin.example.com",
        "http://localhost:3000",
    ]


def test_production_config_fails_fast_without_safe_database_and_cors():
    environment = {
        **os.environ,
        "LEOBOT_DEV_MODE": "false",
        "PGSQL_DB_URL": "postgresql://postgres:password@localhost/leo360",
        "CORS_ALLOWED_ORIGINS": "",
        "ALLOWED_ORIGINS": "",
        "KEYCLOAK_ENABLED": "false",
        "LEO_DATA_ENRICHMENT_KEY": "",
    }
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            "from leobot_apps.main_config import validate_runtime_config; "
            "validate_runtime_config()",
        ],
        env=environment,
        capture_output=True,
        text=True,
        timeout=10,
    )

    assert result.returncode != 0
    assert "default or placeholder password" in result.stderr


def test_non_development_mode_requires_sso_after_database_is_safe():
    environment = {
        **os.environ,
        "LEOBOT_DEV_MODE": "false",
        "PGSQL_DB_URL": (
            "postgresql://leo_app:generated-role-secret@db.example.com/leo360"
        ),
        "LEOBOT_DB_APP_ROLE": "leo_app",
        "LEOBOT_DB_APP_PASSWORD": "generated-role-secret",
        "CORS_ALLOWED_ORIGINS": "https://admin.example.com",
        "KEYCLOAK_ENABLED": "false",
        "KEYCLOAK_URL": "https://id.example.com",
        "KEYCLOAK_REALM": "enterprise",
        "KEYCLOAK_CLIENT_ID": "leo",
        "KEYCLOAK_CLIENT_SECRET": "generated-secret",
        "KEYCLOAK_CALLBACK_URL": "https://admin.example.com/sso/callback",
        "LEO_DATA_ENRICHMENT_KEY": "generated-secret",
        "LEOBOT_BASIC_AUTH_USERNAME": "email-admin",
        "LEOBOT_BASIC_AUTH_PASSWORD": "generated-basic-secret",
    }
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            "from leobot_apps.main_config import validate_runtime_config; "
            "validate_runtime_config()",
        ],
        env=environment,
        capture_output=True,
        text=True,
        timeout=10,
    )

    assert result.returncode != 0
    assert "requires KEYCLOAK_ENABLED=true" in result.stderr


@pytest.mark.parametrize(
    ("updates", "message"),
    [
        ({"KEYCLOAK_URL": "http://id.example.com"}, "must be an HTTPS URL"),
        ({"KEYCLOAK_CALLBACK_URL": "https://admin.example.com/callback?x=1"},
         "must be an HTTPS URL"),
        ({"KEYCLOAK_VERIFY_SSL": "false"},
         "must remain enabled"),
    ],
)
def test_production_keycloak_security_requirements(updates, message):
    environment = {
        **os.environ,
        "LEOBOT_DEV_MODE": "false",
        "PGSQL_DB_URL": (
            "postgresql://leo_app:generated-role-secret@db.example.com/leo360"
        ),
        "LEOBOT_DB_APP_ROLE": "leo_app",
        "LEOBOT_DB_APP_PASSWORD": "generated-role-secret",
        "CORS_ALLOWED_ORIGINS": "https://admin.example.com",
        "KEYCLOAK_ENABLED": "true",
        "KEYCLOAK_URL": "https://id.example.com",
        "KEYCLOAK_REALM": "enterprise",
        "KEYCLOAK_CLIENT_ID": "leo",
        "KEYCLOAK_CLIENT_SECRET": "generated-secret",
        "KEYCLOAK_CALLBACK_URL": "https://admin.example.com/sso/callback",
        "KEYCLOAK_REQUIRED_ACR": "mfa",
        "KEYCLOAK_VERIFY_SSL": "true",
        "LEO_DATA_ENRICHMENT_KEY": "generated-secret",
        "LEOBOT_BASIC_AUTH_USERNAME": "email-admin",
        "LEOBOT_BASIC_AUTH_PASSWORD": "generated-basic-secret",
        **updates,
    }
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            "from leobot_apps.main_config import validate_runtime_config; "
            "validate_runtime_config()",
        ],
        env=environment,
        capture_output=True,
        text=True,
        timeout=10,
    )

    assert result.returncode != 0
    assert message in result.stderr
