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
            role_code, permissions = self._effective_authorization(
                connection,
                clean_tenant,
                int(row[0]),
                int(row[6]),
                row[9],
            )
            role = executive_role_from_code(role_code)
            if role == "Unknown":
                return None
            return {
                "id": int(row[0]),
                "tenant_id": str(row[1]),
                "display_name": str(row[2]),
                "email": str(row[3]),
                "username": str(row[4]),
                "role": role,
                "permissions": permissions,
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
            users = []
            for row in rows:
                if int(row[4]) not in EXECUTIVE_ROLE_CODES.values():
                    continue
                role_code, permissions = self._effective_authorization(
                    connection,
                    tenant_id,
                    int(row[0]),
                    int(row[4]),
                    row[8],
                )
                users.append({
                "id": int(row[0]),
                "display_name": str(row[1]),
                "email": str(row[2]),
                "username": str(row[3]),
                "role": executive_role_from_code(role_code),
                "is_active": bool(row[5]),
                "auth_provider": str(row[6]),
                "created_at": row[7].isoformat() if row[7] else None,
                "permissions": permissions,
                "subject": f"local:{int(row[0])}",
                })
            return users

    def refresh_local_authorization(
        self, tenant_id: str, user_id: int
    ) -> dict[str, Any] | None:
        with self.connection_factory(tenant_id.strip()) as connection:
            row = connection.execute(
                """
                SELECT id, tenant_id, display_name, user_email, user_login,
                       role, is_active, status, custom_data
                FROM system_users
                WHERE tenant_id = %s
                  AND id = %s
                  AND auth_provider = 'local'
                LIMIT 1
                """,
                (tenant_id, user_id),
            ).fetchone()
            if (
                row is None
                or not bool(row[6])
                or int(row[7]) != 200
            ):
                return None
            role_code, permissions = self._effective_authorization(
                connection,
                tenant_id,
                int(row[0]),
                int(row[5]),
                row[8],
            )
            role = executive_role_from_code(role_code)
            if role == "Unknown":
                return None
            return {
                "id": int(row[0]),
                "tenant_id": str(row[1]),
                "display_name": str(row[2]),
                "email": str(row[3]),
                "username": str(row[4]),
                "role": role,
                "permissions": permissions,
            }

    def refresh_external_authorization(
        self,
        tenant_id: str,
        auth_provider: str,
        external_subject: str,
    ) -> dict[str, Any] | None:
        with self.connection_factory(tenant_id.strip()) as connection:
            row = connection.execute(
                """
                SELECT id, tenant_id, display_name, user_email, user_login,
                       role, is_active, status, custom_data
                FROM system_users
                WHERE tenant_id = %s
                  AND auth_provider = %s
                  AND external_subject = %s
                LIMIT 1
                """,
                (tenant_id, auth_provider, external_subject),
            ).fetchone()
            if row is None:
                return None
            if not bool(row[6]) or int(row[7]) != 200:
                return {
                    "id": int(row[0]),
                    "disabled": True,
                }
            role_code, permissions = self._effective_authorization(
                connection,
                tenant_id,
                int(row[0]),
                int(row[5]),
                row[8],
            )
            role = executive_role_from_code(role_code)
            if role == "Unknown":
                return {
                    "id": int(row[0]),
                    "disabled": True,
                }
            return {
                "id": int(row[0]),
                "tenant_id": str(row[1]),
                "display_name": str(row[2]),
                "email": str(row[3]),
                "username": str(row[4]),
                "role": role,
                "permissions": permissions,
                "disabled": False,
            }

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
            self._replace_user_authorization(
                connection,
                tenant_id,
                int(row[0]),
                role_code,
                permission_map,
                role,
            )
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
            if row is None:
                raise LookupError("Dashboard user was not found.")
            self._replace_user_authorization(
                connection,
                tenant_id,
                user_id,
                role_code,
                permission_map,
                current_username,
            )
            connection.commit()
        return self._row_to_user(row)

    @staticmethod
    def _effective_authorization(
        connection: Any,
        tenant_id: str,
        user_id: int,
        legacy_role_code: int,
        custom_data: Any,
    ) -> tuple[int, dict[str, dict[str, bool]]]:
        assigned_role = connection.execute(
            """
            SELECT role_code
            FROM enterprise_user_roles
            WHERE tenant_id = %s
              AND user_id = %s
              AND is_primary
              AND revoked_at IS NULL
              AND valid_from <= NOW()
              AND (valid_until IS NULL OR valid_until > NOW())
            ORDER BY valid_from DESC
            LIMIT 1
            """,
            (tenant_id, user_id),
        ).fetchone()
        role_code = int(assigned_role[0]) if assigned_role else legacy_role_code
        role = executive_role_from_code(role_code)
        if role == "Unknown":
            return role_code, {}

        legacy_permissions = (
            custom_data.get("dashboard_permissions")
            if isinstance(custom_data, dict)
            else None
        )
        permissions = normalize_executive_permissions(role, legacy_permissions)
        database_permissions = connection.execute(
            """
            SELECT p.data_entity, p.action, TRUE AS allowed, 0 AS priority
            FROM enterprise_role_permissions rp
            JOIN enterprise_permissions p ON p.code = rp.permission_code
            WHERE rp.role_code = %s
              AND p.action IN ('view', 'manage')
            UNION ALL
            SELECT p.data_entity, p.action, up.allowed, 1 AS priority
            FROM enterprise_user_permissions up
            JOIN enterprise_permissions p ON p.code = up.permission_code
            WHERE up.tenant_id = %s
              AND up.user_id = %s
              AND up.revoked_at IS NULL
              AND up.valid_from <= NOW()
              AND (up.valid_until IS NULL OR up.valid_until > NOW())
              AND p.action IN ('view', 'manage')
            ORDER BY priority
            """,
            (role_code, tenant_id, user_id),
        ).fetchall()
        if database_permissions:
            role_values: dict[str, dict[str, bool]] = {
                entity: {"view": False, "manage": False}
                for entity in permissions
            }
            for entity, action, allowed, _priority in database_permissions:
                role_values[str(entity)][str(action)] = bool(allowed)
            for entity in role_values:
                if not role_values[entity]["view"]:
                    role_values[entity]["manage"] = False
            permissions = role_values
        return role_code, permissions

    @staticmethod
    def _replace_user_authorization(
        connection: Any,
        tenant_id: str,
        user_id: int,
        role_code: int,
        permissions: dict[str, dict[str, bool]],
        assigned_by: str,
    ) -> None:
        connection.execute(
            """
            UPDATE enterprise_user_roles
            SET revoked_at = NOW(), updated_at = NOW()
            WHERE tenant_id = %s AND user_id = %s AND revoked_at IS NULL
            """,
            (tenant_id, user_id),
        )
        connection.execute(
            """
            INSERT INTO enterprise_user_roles (
                tenant_id, user_id, role_code, is_primary, assigned_by
            ) VALUES (%s, %s, %s, TRUE, %s)
            ON CONFLICT (tenant_id, user_id, role_code) DO UPDATE SET
                is_primary = TRUE,
                assigned_by = EXCLUDED.assigned_by,
                valid_from = NOW(),
                valid_until = NULL,
                revoked_at = NULL,
                updated_at = NOW()
            """,
            (tenant_id, user_id, role_code, assigned_by),
        )
        connection.execute(
            """
            UPDATE enterprise_user_permissions
            SET revoked_at = NOW(), updated_at = NOW()
            WHERE tenant_id = %s AND user_id = %s AND revoked_at IS NULL
            """,
            (tenant_id, user_id),
        )
        role = executive_role_from_code(role_code)
        defaults = normalize_executive_permissions(role, None)
        for entity, actions in permissions.items():
            for action in ("view", "manage"):
                allowed = bool(actions[action])
                if allowed == defaults[entity][action]:
                    continue
                connection.execute(
                    """
                    INSERT INTO enterprise_user_permissions (
                        tenant_id, user_id, permission_code, allowed, granted_by
                    )
                    SELECT %s, %s, p.code, %s, %s
                    FROM enterprise_permissions p
                    WHERE p.data_entity = %s AND p.action = %s
                    ON CONFLICT (tenant_id, user_id, permission_code) DO UPDATE SET
                        allowed = EXCLUDED.allowed,
                        granted_by = EXCLUDED.granted_by,
                        valid_from = NOW(),
                        valid_until = NULL,
                        revoked_at = NULL,
                        updated_at = NOW()
                    """,
                    (
                        tenant_id,
                        user_id,
                        allowed,
                        assigned_by,
                        entity,
                        action,
                    ),
                )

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
            "subject": f"local:{int(row[0])}",
        }
