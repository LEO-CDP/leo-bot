import os
import re
from pathlib import Path
from urllib.parse import quote, urlsplit, urlunsplit
from uuid import UUID

import pytest


ROOT = Path(__file__).resolve().parents[2]
SCHEMA = (ROOT / "sql_scripts" / "leo360_schema.sql").read_text()


def _tenant_tables() -> set[str]:
    names = set()
    for match in re.finditer(
        r"CREATE TABLE IF NOT EXISTS (?P<name>[a-z_]+) \((?P<body>.*?)\n\);",
        SCHEMA,
        flags=re.DOTALL,
    ):
        if re.search(r"\btenant_id\s+VARCHAR\(50\)", match.group("body")):
            names.add(match.group("name"))
    return names


def _rls_tables() -> set[str]:
    names = set()
    array_match = re.search(
        r"SELECT enable_tenant_rls\(t::regclass\).*?ARRAY\[(.*?)\]::text",
        SCHEMA,
        flags=re.DOTALL,
    )
    if array_match:
        names.update(re.findall(r"'([a-z_]+)'", array_match.group(1)))
    names.update(
        re.findall(
            r"SELECT enable_tenant_rls\('([a-z_]+)', TRUE\);", SCHEMA
        )
    )
    return names


def test_every_tenant_table_has_the_canonical_rls_policy():
    assert _tenant_tables() - _rls_tables() == set()
    assert "FORCE ROW LEVEL SECURITY" in SCHEMA
    assert "set_config(''app.tenant_id'', true)" not in SCHEMA
    assert "ks.approval_status = 'approved'" in SCHEMA
    assert "ks.visibility_scope = 'public'" in SCHEMA


def test_authorization_tables_are_tenant_bound_and_grant_table_is_auditable():
    assert {"enterprise_user_roles", "enterprise_user_permissions"} <= (
        _tenant_tables() & _rls_tables()
    )
    assert "granted_by" in SCHEMA
    assert "revoked_by" in SCHEMA
    assert "valid_until" in SCHEMA
    assert "principal_type" in SCHEMA
    assert "resource_key" in SCHEMA


def test_schema_contains_twelve_canonical_roles_and_permission_registry():
    role_codes = re.search(
        r"INSERT INTO enterprise_roles.*?VALUES(.*?)ON CONFLICT",
        SCHEMA,
        flags=re.DOTALL,
    )
    assert role_codes is not None
    assert len(re.findall(r"\(\d{3,4}, '", role_codes.group(1))) == 12
    for table in (
        "enterprise_permissions",
        "enterprise_role_permissions",
        "enterprise_user_roles",
        "enterprise_user_permissions",
    ):
        assert f"CREATE TABLE IF NOT EXISTS {table}" in SCHEMA


def test_production_role_bootstrap_is_non_superuser_and_not_bypassrls():
    role_sql = (ROOT / "sql_scripts/leo360_app_role.sql").read_text()
    assert "NOSUPERUSER" in role_sql
    assert "NOBYPASSRLS" in role_sql
    assert "NOCREATEROLE" in role_sql
    assert "NOREPLICATION" in role_sql
    assert "LEOBOT_DB_APP_PASSWORD" in role_sql


@pytest.mark.skipif(
    not os.getenv("LEOBOT_RLS_TEST_DATABASE_URL"),
    reason="Set LEOBOT_RLS_TEST_DATABASE_URL to run PostgreSQL RLS tests.",
)
def test_dedicated_app_role_cannot_cross_tenant_or_bypass_rls():
    psycopg = pytest.importorskip("psycopg")
    dsn = os.environ["LEOBOT_RLS_TEST_DATABASE_URL"]
    parsed = urlsplit(dsn)
    assert parsed.username is not None

    role_name = os.environ.get("LEOBOT_RLS_TEST_APP_ROLE", "leo_test_app")
    role_password = os.environ.get(
        "LEOBOT_RLS_TEST_APP_PASSWORD", "local-random-test-role-secret"
    )
    source_ids = {
        "tenant-a": UUID("10000000-0000-7000-8000-000000000001"),
        "tenant-b": UUID("20000000-0000-7000-8000-000000000001"),
    }
    with psycopg.connect(dsn, autocommit=True) as admin:
        admin.execute(SCHEMA)
        admin.execute(
            "DELETE FROM knowledge_sources WHERE tenant_id = 'global' "
            "AND name IN ('Approved shared catalogue', "
            "'Draft shared catalogue')"
        )
        admin.execute(
            """
            SELECT set_config('app.test_role_password', %s, false)
            """,
            (role_password,),
        )
        admin.execute(
            f"""
            DO $$
            BEGIN
                IF EXISTS (
                    SELECT 1 FROM pg_roles WHERE rolname = '{role_name}'
                ) THEN
                    EXECUTE format(
                        'ALTER ROLE %I LOGIN NOSUPERUSER NOBYPASSRLS '
                        'NOCREATEDB NOCREATEROLE PASSWORD %L',
                        '{role_name}',
                        current_setting('app.test_role_password')
                    );
                ELSE
                    EXECUTE format(
                        'CREATE ROLE %I LOGIN NOSUPERUSER NOBYPASSRLS '
                        'NOCREATEDB NOCREATEROLE PASSWORD %L',
                        '{role_name}',
                        current_setting('app.test_role_password')
                    );
                END IF;
            END
            $$
            """
        )
        for tenant, source_id in source_ids.items():
            admin.execute(
                """
                INSERT INTO knowledge_sources (
                    id, tenant_id, user_id, name, status, visibility_scope,
                    approval_status, approved_by, approved_at
                ) VALUES (
                    %s, %s, %s, %s, 'active', 'internal',
                    'approved', 'security-test', NOW()
                )
                ON CONFLICT (tenant_id, id) DO UPDATE SET status = 'active'
                """,
                (str(source_id), tenant, f"owner-{tenant}", f"Source {tenant}"),
            )
            admin.execute(
                """
                INSERT INTO knowledge_chunks (
                    id, tenant_id, source_id, content, embedding,
                    chunk_sequence
                )
                VALUES (
                    %s, %s, %s, %s,
                    ARRAY(
                        SELECT 0.0::double precision
                        FROM generate_series(1, 768)
                    )::vector,
                    0
                )
                ON CONFLICT (tenant_id, source_id, chunk_sequence) DO UPDATE
                SET content = EXCLUDED.content
                """,
                (
                    str(UUID(
                        source_id.hex[:8]
                        + "-0000-7000-8000-000000000002"
                    )),
                    tenant,
                    str(source_id),
                    f"Only {tenant}",
                ),
            )
        admin.execute(f'GRANT USAGE ON SCHEMA public TO "{role_name}"')
        admin.execute(
            f'GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES '
            f'IN SCHEMA public TO "{role_name}"'
        )
        admin.execute(
            f'GRANT USAGE, SELECT ON ALL SEQUENCES '
            f'IN SCHEMA public TO "{role_name}"'
        )
        role = admin.execute(
            "SELECT rolsuper, rolbypassrls FROM pg_roles WHERE rolname = %s",
            (role_name,),
        ).fetchone()
        assert role == (False, False)
        for tenant, code in (
            ("tenant-a", "ENTITY_A"),
            ("tenant-b", "ENTITY_B"),
        ):
            admin.execute(
                """
                INSERT INTO legal_entities (
                    tenant_id, legal_entity_code, legal_name, country,
                    timezone, default_currency, status, metadata
                ) VALUES (%s, %s, %s, 'VN', 'Asia/Ho_Chi_Minh', 'VND',
                          'active', '{}'::jsonb)
                ON CONFLICT (tenant_id, legal_entity_code) DO NOTHING
                """,
                (tenant, code, code),
            )
        admin.execute(
            """
            INSERT INTO knowledge_sources (
                tenant_id, user_id, name, status, visibility_scope,
                approval_status, approved_by, approved_at
            ) VALUES
                ('global', 'seed', 'Approved shared catalogue', 'active',
                 'public', 'approved', 'security-test', NOW()),
                ('global', 'seed', 'Draft shared catalogue', 'active',
                 'public', 'draft', NULL, NULL)
            """
        )

    host = parsed.hostname or ""
    if ":" in host and not host.startswith("["):
        host = f"[{host}]"
    app_dsn = urlunsplit(
        (
            parsed.scheme,
            f"{quote(role_name)}:{quote(role_password)}@{host}"
            f":{parsed.port}" if parsed.port else (
                f"{quote(role_name)}:{quote(role_password)}@{host}"
            ),
            parsed.path,
            parsed.query,
            parsed.fragment,
        )
    )
    connection = psycopg.connect(app_dsn)
    try:
        with connection.transaction():
            connection.execute(
                "SELECT set_config('app.tenant_id', 'tenant-a', true)"
            )
            assert connection.execute(
                "SELECT tenant_id FROM legal_entities ORDER BY tenant_id"
            ).fetchall() == [("tenant-a",)]
            assert connection.execute(
                """
                SELECT name
                FROM knowledge_sources
                WHERE tenant_id = 'global'
                  AND status = 'active'
                  AND visibility_scope = 'public'
                  AND approval_status = 'approved'
                ORDER BY name
                """
            ).fetchall() == [("Approved shared catalogue",)]
            assert connection.execute(
                """
                SELECT content
                FROM knowledge_chunks
                ORDER BY embedding <=> ARRAY(
                    SELECT 0.0::double precision
                    FROM generate_series(1, 768)
                )::vector
                """
            ).fetchall() == [("Only tenant-a",)]
            assert connection.execute(
                """
                SELECT name
                FROM knowledge_sources
                WHERE tenant_id = 'global'
                ORDER BY name
                """
            ).fetchall() == [("Approved shared catalogue",)]
            assert connection.execute(
                """
                UPDATE legal_entities
                SET legal_name = 'cross-tenant'
                WHERE tenant_id = 'tenant-b'
                """
            ).rowcount == 0
        with connection.transaction():
            assert connection.execute(
                "SELECT count(*) FROM legal_entities"
            ).fetchone() == (0,)
        with connection.transaction():
            connection.execute(
                "SELECT set_config('app.tenant_id', 'tenant-b', true)"
            )
            assert connection.execute(
                "SELECT tenant_id FROM legal_entities ORDER BY tenant_id"
            ).fetchall() == [("tenant-b",)]
            assert connection.execute(
                "SELECT content FROM knowledge_chunks ORDER BY content"
            ).fetchall() == [("Only tenant-b",)]
            assert connection.execute(
                """
                DELETE FROM legal_entities
                WHERE tenant_id = 'tenant-a'
                """
            ).rowcount == 0
    finally:
        connection.close()
