from collections.abc import Callable
import json
from typing import Any

from leoai.enterprise.auth import (
    EXECUTIVE_ROLE_CODES,
    executive_role_code,
    executive_role_from_code,
    hash_password,
    verify_password,
)
from leoai.infrastructure.database import get_pg_conn
from leoai.enterprise.models import normalize_executive_permissions


class DashboardUserService:
    def __init__(
        self,
        connection_factory: Callable[[str], Any] = get_pg_conn,
    ):
        self.connection_factory = connection_factory

    def authenticate(
        self,
        tenant_id: str,
        username: str,
        password: str,
    ) -> dict[str, Any] | None:
        clean_tenant = tenant_id.strip()
        clean_username = username.strip()
        if not clean_tenant or not clean_username or not password:
            return None
        with self.connection_factory(clean_tenant) as connection:
            row = connection.execute(
                """
                SELECT id, tenant_id, display_name, user_email, user_login,
                       user_pass, role, is_active, status, custom_data
                FROM system_users
                WHERE tenant_id = %s
                  AND lower(user_login) = lower(%s)
                  AND auth_provider = 'local'
                LIMIT 1
                """,
                (clean_tenant, clean_username),
            ).fetchone()
        if (
            row is None
            or not bool(row[7])
            or int(row[8]) != 200
            or not verify_password(password, row[5])
        ):
            return None
        role = executive_role_from_code(int(row[6]))
        if role == "Unknown":
            return None
        return {
            "id": int(row[0]),
            "tenant_id": str(row[1]),
            "display_name": str(row[2]),
            "email": str(row[3]),
            "username": str(row[4]),
            "role": role,
            "permissions": normalize_executive_permissions(
                role,
                (row[9] or {}).get("dashboard_permissions")
                if isinstance(row[9], dict)
                else None,
            ),
        }

    def list_users(self, tenant_id: str) -> list[dict[str, Any]]:
        with self.connection_factory(tenant_id) as connection:
            rows = connection.execute(
                """
                SELECT id, display_name, user_email, user_login, role,
                       is_active, auth_provider, created_at, custom_data
                FROM system_users
                WHERE tenant_id = %s
                  AND auth_provider = 'local'
                ORDER BY role DESC, display_name
                """,
                (tenant_id,),
            ).fetchall()
        return [
            {
                "id": int(row[0]),
                "display_name": str(row[1]),
                "email": str(row[2]),
                "username": str(row[3]),
                "role": executive_role_from_code(int(row[4])),
                "is_active": bool(row[5]),
                "auth_provider": str(row[6]),
                "created_at": row[7].isoformat() if row[7] else None,
                "permissions": normalize_executive_permissions(
                    executive_role_from_code(int(row[4])),
                    (row[8] or {}).get("dashboard_permissions")
                    if isinstance(row[8], dict)
                    else None,
                ),
            }
            for row in rows
            if int(row[4]) in EXECUTIVE_ROLE_CODES.values()
        ]

    def create_user(
        self,
        tenant_id: str,
        display_name: str,
        email: str,
        username: str,
        role: str,
        password: str,
        permissions: dict[str, dict[str, bool]] | None = None,
    ) -> dict[str, Any]:
        role_code = executive_role_code(role)
        password_hash = hash_password(password)
        permission_map = normalize_executive_permissions(role, permissions)
        with self.connection_factory(tenant_id) as connection:
            row = connection.execute(
                """
                INSERT INTO system_users (
                    tenant_id, auth_provider, external_subject, display_name,
                    creation_time, role, status, user_email, user_login,
                    user_pass, access_profile_fields, in_groups,
                    business_unit, is_active, custom_data
                ) VALUES (
                    %s, 'local', %s, %s, EXTRACT(EPOCH FROM NOW())::BIGINT,
                    %s, 200, %s, %s, %s,
                    ARRAY['read']::text[], ARRAY[%s]::text[],
                    'Dashboard', TRUE, %s::jsonb
                )
                RETURNING id, display_name, user_email, user_login, role,
                          is_active, auth_provider, created_at, custom_data
                """,
                (
                    tenant_id,
                    f"local:{username}",
                    display_name,
                    role_code,
                    email,
                    username,
                    password_hash,
                    role,
                    json.dumps({"dashboard_permissions": permission_map}),
                ),
            ).fetchone()
            connection.commit()
        return self._row_to_user(row)

    def update_user(
        self,
        tenant_id: str,
        user_id: int,
        display_name: str,
        email: str,
        role: str,
        is_active: bool,
        password: str | None,
        permissions: dict[str, dict[str, bool]] | None,
        current_username: str,
    ) -> dict[str, Any]:
        role_code = executive_role_code(role)
        password_hash = hash_password(password) if password else None
        permission_map = normalize_executive_permissions(role, permissions)
        with self.connection_factory(tenant_id) as connection:
            current = connection.execute(
                """
                SELECT user_login, role
                FROM system_users
                WHERE tenant_id = %s
                  AND id = %s
                  AND auth_provider = 'local'
                """,
                (tenant_id, user_id),
            ).fetchone()
            if current is None:
                raise LookupError("Dashboard user was not found.")
            if (
                current[0] == current_username
                and (not is_active or role_code != int(current[1]))
            ):
                raise PermissionError(
                    "An administrator cannot deactivate or change their own role."
                )
            row = connection.execute(
                """
                UPDATE system_users
                SET display_name = %s,
                    user_email = %s,
                    role = %s,
                    is_active = %s,
                    user_pass = COALESCE(%s, user_pass),
                    in_groups = ARRAY[%s]::text[],
                    custom_data = COALESCE(custom_data, '{}'::jsonb)
                        || %s::jsonb,
                    modification_time = EXTRACT(EPOCH FROM NOW())::BIGINT,
                    updated_at = NOW()
                WHERE tenant_id = %s
                  AND id = %s
                  AND auth_provider = 'local'
                RETURNING id, display_name, user_email, user_login, role,
                          is_active, auth_provider, created_at, custom_data
                """,
                (
                    display_name,
                    email,
                    role_code,
                    is_active,
                    password_hash,
                    role,
                    json.dumps({"dashboard_permissions": permission_map}),
                    tenant_id,
                    user_id,
                ),
            ).fetchone()
            connection.commit()
        if row is None:
            raise LookupError("Dashboard user was not found.")
        return self._row_to_user(row)

    @staticmethod
    def _row_to_user(row: Any) -> dict[str, Any]:
        return {
            "id": int(row[0]),
            "display_name": str(row[1]),
            "email": str(row[2]),
            "username": str(row[3]),
            "role": executive_role_from_code(int(row[4])),
            "is_active": bool(row[5]),
            "auth_provider": str(row[6]),
            "created_at": row[7].isoformat() if row[7] else None,
            "permissions": normalize_executive_permissions(
                executive_role_from_code(int(row[4])),
                (row[8] or {}).get("dashboard_permissions")
                if isinstance(row[8], dict)
                else None,
            ),
        }
