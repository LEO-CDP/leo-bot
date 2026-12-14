#!/usr/bin/env python3
"""Generate synthetic Vietnamese real-estate seed data for Leo Bot.

The generated SQL is a development/demo dataset for the three use cases in
``docs/enterprise-ai-agents/use_case_demo.md``. It contains no real customer,
employee, legal, or transaction records.

Usage:
    env/bin/python data_seeding/gen_real_estate.py
    env/bin/python data_seeding/gen_real_estate.py --ai-knowledge
    env/bin/python data_seeding/gen_real_estate.py data_seeding/real_estate_seed.sql
"""

from __future__ import annotations

import hashlib
import json
import os
import random
import re
import sys
import uuid
from pathlib import Path
from typing import Any, Iterable, Sequence

from faker import Faker

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from leoai.enterprise.auth import executive_role_code, hash_password
from leoai.enterprise.models import default_executive_permissions
from leoai.surveys.parser import SurveyParseError, parse_survey_markdown

# The generated sample data must cover Demo use cases 1, 2, and 3 in
# docs/enterprise-ai-agents/use_case_demo.md. All seeded people and
# organizations are synthetic and all locations are in Vietnam.

DEFAULT_DEMO_TENANT_ID = "enterprise_demo"
DEMO_LOGIN_PASSWORD = "Leo@2026"
PORTFOLIO_PROJECT_LOCATIONS = [
    ("Nam Sài Gòn", "Quận 7", "TP. Hồ Chí Minh", 10.7300, 106.7210, "căn hộ gần khu thương mại"),
    ("Thủ Đức Garden", "Thủ Đức", "TP. Hồ Chí Minh", 10.8500, 106.7700, "căn hộ gần khu công nghệ"),
    ("Bình Chánh Green", "Bình Chánh", "TP. Hồ Chí Minh", 10.6900, 106.6100, "căn hộ gần công viên"),
    ("Nhà Bè Riverside", "Nhà Bè", "TP. Hồ Chí Minh", 10.6900, 106.7300, "căn hộ hướng sông"),
    ("Bình Dương Central", "Thủ Dầu Một", "Bình Dương", 10.9800, 106.6500, "căn hộ gần trung tâm hành chính"),
    ("Dĩ An Station", "Dĩ An", "Bình Dương", 10.9100, 106.7700, "căn hộ gần đầu mối giao thông"),
    ("Biên Hòa Park", "Biên Hòa", "Đồng Nai", 10.9500, 106.8300, "căn hộ gần công viên"),
    ("Long Thành Gateway", "Long Thành", "Đồng Nai", 10.7900, 106.9200, "căn hộ gần khu thương mại"),
    ("Đà Nẵng Bay", "Hải Châu", "Đà Nẵng", 16.0600, 108.2200, "căn hộ gần trung tâm"),
    ("Hà Đông Residence", "Hà Đông", "Hà Nội", 20.9700, 105.7800, "căn hộ gần trường học"),
    ("Gia Lâm Lake", "Gia Lâm", "Hà Nội", 21.0300, 105.9500, "căn hộ gần hồ cảnh quan"),
]
PORTFOLIO_UNITS_PER_PROJECT = 120
PROFILE_REGIONS = {
    "Miền Bắc": ["Hà Nội", "Hải Phòng", "Quảng Ninh", "Bắc Ninh", "Thái Nguyên"],
    "Miền Trung": ["Đà Nẵng", "Huế", "Nghệ An", "Quảng Nam", "Khánh Hòa"],
    "Miền Nam": ["TP. Hồ Chí Minh", "Cần Thơ", "Đồng Nai", "Tây Ninh", "An Giang"],
}
PROFILE_GENDERS = ("Nam", "Nữ", "Khác")
PROFILE_AGE_GROUPS = ((22, 30), (31, 40), (41, 50), (51, 65))
PROFILE_OCCUPATIONS = (
    "Kỹ sư phần mềm",
    "Nhân viên ngân hàng",
    "Giám đốc kinh doanh",
    "Chủ doanh nghiệp",
    "Bác sĩ",
    "Giáo viên",
    "Nhân viên văn phòng",
    "Chuyên viên bất động sản",
    "Nhà đầu tư",
    "Freelancer",
    "Nội trợ",
    "Nghỉ hưu",
)
PROFILE_INCOME_LEVELS = (
    "Dưới 15 triệu",
    "15–30 triệu",
    "30–50 triệu",
    "50–100 triệu",
    "100–200 triệu",
    "Trên 200 triệu",
)


def configured_tenant_id() -> str:
    tenant_id = os.getenv("LEO_DEFAULT_TENANT_ID", DEFAULT_DEMO_TENANT_ID).strip()
    if not tenant_id or len(tenant_id) > 50:
        raise ValueError(
            "LEO_DEFAULT_TENANT_ID must contain 1 to 50 characters."
        )
    if not re.fullmatch(r"[A-Za-z0-9_-]+", tenant_id):
        raise ValueError(
            "LEO_DEFAULT_TENANT_ID may contain only letters, numbers, '_' and '-'."
        )
    return tenant_id


TENANT_ID = configured_tenant_id()
LEGAL_ENTITY_CODE = "ENT_RE_DVL"
PARENT_ENTITY_CODE = "ENTERPRISE_VN"
PROJECT_CODE = "HCM_TP_RIVER_01"
SOURCE_SYSTEM = "real_estate_demo_generator"
TIMEZONE = "Asia/Ho_Chi_Minh"
AS_OF = "2026-12-04T07:30:00+07:00"
NAMESPACE = uuid.UUID("7d9c6ea7-c9c8-4ca4-8e16-0e3b0d74c2a1")

DEFAULT_OUTPUT = Path(__file__).with_name("real_estate_seed_all_tables.sql")

UNIT_TYPES = (
    "apartment",
    "apartment",
    "apartment",
    "apartment",
    "duplex",
    "shophouse",
    "penthouse",
)
CUSTOMER_PROFILE_COLUMNS = (
    "tenant_id",
    "cdp_profile_id",
    "profile_kind",
    "profile_status",
    "full_name",
    "email",
    "phone",
    "country",
    "age",
    "gender",
    "preferred_language",
    "last_contact_at",
    "data_classification",
    "metadata",
    "profile_embedding",
)
CONSENT_COLUMNS = (
    "id",
    "tenant_id",
    "user_id",
    "cdp_profile_id",
    "scope_type",
    "scope_key",
    "purpose",
    "channel",
    "status",
    "notice_version",
    "effective_at",
    "expires_at",
    "evidence_ref",
)
WORK_RUN_COLUMNS = (
    "id",
    "tenant_id",
    "work_type",
    "resource_type",
    "resource_id",
    "external_run_id",
    "requested_by",
    "idempotency_key",
    "input_snapshot_hash",
    "model_provider",
    "model_name",
    "prompt_version",
    "policy_version",
    "status",
    "progress",
    "started_at",
    "completed_at",
)
SALES_LEAD_COLUMNS = (
    "id",
    "tenant_id",
    "cdp_profile_id",
    "visitor_id",
    "chat_session_id",
    "project_id",
    "unit_id",
    "source_channel",
    "source_campaign",
    "requirements",
    "budget_band",
    "preferred_contact_time",
    "status",
    "qualification_status",
    "assigned_owner_subject",
    "assigned_team",
    "consent_id",
    "duplicate_status",
    "first_response_at",
    "handoff_at",
    "accepted_at",
    "closed_at",
    "close_reason",
    "source_record_id",
    "created_at",
)
SEED_VECTOR_FUNCTION_SQL = """CREATE OR REPLACE FUNCTION seed_vec768(seed_text TEXT)
RETURNS vector
LANGUAGE sql
IMMUTABLE
PARALLEL SAFE
AS $seed_vec$
    SELECT ARRAY(
        SELECT (
            ((get_byte(decode(md5(seed_text || ':' || index_value::text), 'hex'), 0) % 17) - 8) / 8.0
        )::double precision
        FROM generate_series(1, 768) AS index_value
    )::vector(768)
$seed_vec$;"""
AI_KNOWLEDGE_SYSTEM_INSTRUCTION = """\
You write Vietnamese operational knowledge for an internal real-estate demo.
Use only the facts supplied in the prompt. Do not invent prices, inventory,
legal status, approvals, dates, financing terms, or market conclusions.
Treat the material as synthetic and add a clear disclaimer that it is for demo
use and must be confirmed through approved records.
Return practical Markdown content only, without code fences or preamble."""


def stable_uuid(name: str) -> uuid.UUID:
    namespace = (
        NAMESPACE
        if TENANT_ID == DEFAULT_DEMO_TENANT_ID
        else uuid.uuid5(NAMESPACE, f"tenant:{TENANT_ID}")
    )
    return uuid.uuid5(namespace, name)


def synthetic_profile_user_id(profile_id: str) -> str:
    return re.sub(
        r"^real-estate-profile-",
        "real-estate-user-",
        profile_id,
    )


def quote(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def nullable(value: Any) -> str:
    if value is None:
        return "NULL"
    if isinstance(value, bool):
        return "TRUE" if value else "FALSE"
    if isinstance(value, (int, float)):
        return str(value)
    return quote(str(value))


def jsonb(value: Any) -> str:
    return quote(json.dumps(value, ensure_ascii=False, sort_keys=True)) + "::jsonb"


def content_summary(value: str, limit: int = 500) -> str:
    normalized = " ".join(value.split())
    if len(normalized) <= limit:
        return normalized
    truncated = normalized[:limit].rstrip()
    sentence_end = max(
        truncated.rfind("."),
        truncated.rfind("!"),
        truncated.rfind("?"),
    )
    if sentence_end >= limit // 2:
        return truncated[: sentence_end + 1]
    return truncated[: limit - 1].rstrip() + "…"


def text_array(values: Iterable[str]) -> str:
    items = list(values)
    if not items:
        return "'{}'::text[]"
    return "ARRAY[" + ", ".join(quote(str(item)) for item in items) + "]::text[]"


def uuid_array(values: Iterable[uuid.UUID]) -> str:
    items = list(values)
    if not items:
        return "'{}'::uuid[]"
    return "ARRAY[" + ", ".join(quote(str(item)) for item in items) + "]::uuid[]"


def insert(
    table: str,
    columns: Sequence[str],
    rows: Sequence[Sequence[str]],
    conflict: str | None = None,
) -> str:
    if not rows:
        return ""
    if any(len(row) != len(columns) for row in rows):
        expected = len(columns)
        invalid = next(len(row) for row in rows if len(row) != expected)
        raise ValueError(
            f"Inconsistent row width for {table}: expected {expected}, got {invalid}."
        )
    values = ",\n".join(
        "  (" + ", ".join(row) + ")" for row in rows
    )
    sql = f"INSERT INTO {table} ({', '.join(columns)})\nVALUES\n{values}"
    if conflict:
        sql += "\n" + conflict
    return sql.rstrip() + ";\n"


def _knowledge_chunk_count_update_sql() -> str:
    tenant = quote(TENANT_ID)
    return f"""UPDATE knowledge_sources AS source
SET chunk_count = counts.chunk_count
FROM (
    SELECT source_id, count(*)::integer AS chunk_count
    FROM knowledge_chunks
    WHERE tenant_id = {tenant}
    GROUP BY source_id
) AS counts
WHERE source.tenant_id = {tenant}
  AND source.id = counts.source_id;"""


def section(title: str, body: str) -> str:
    separator = "-" * 75
    return f"\n-- {separator}\n-- {title}\n-- {separator}\n{body.rstrip()}\n"


def point(longitude: float, latitude: float) -> str:
    return (
        "ST_SetSRID(ST_MakePoint("
        f"{longitude}, {latitude}), 4326)"
    )


def portfolio_unit_id(project_index: int, unit_position: int) -> uuid.UUID:
    key = f"{project_index:02d}"
    if unit_position == 1:
        return stable_uuid(f"portfolio:unit:{key}")
    return stable_uuid(f"portfolio:unit:{key}:{unit_position:03d}")


def portfolio_unit_code(project_index: int, unit_position: int) -> str:
    if unit_position == 1:
        return f"A-{project_index + 5:02d}01"
    return (
        f"{'ABCD'[(unit_position - 1) % 4]}-"
        f"{2 + ((unit_position - 1) % 24):02d}"
        f"{unit_position:03d}"
    )


def portfolio_unit_type(project_index: int, unit_position: int) -> str:
    return UNIT_TYPES[(unit_position + project_index - 2) % len(UNIT_TYPES)]


def legal_entities_sql() -> str:
    columns = (
        "id",
        "tenant_id",
        "legal_entity_code",
        "legal_name",
        "trading_name",
        "registration_number",
        "tax_code",
        "country",
        "timezone",
        "default_currency",
        "parent_legal_entity_code",
        "status",
        "metadata",
    )
    rows = [
        [
            quote(str(stable_uuid("legal:enterprise"))),
            quote(TENANT_ID),
            quote(PARENT_ENTITY_CODE),
            quote("Công ty Cổ phần Tập đoàn ENTERPRISE Việt Nam"),
            quote("ENTERPRISE Việt Nam"),
            quote("DEMO-0100000001"),
            quote("DEMO-0100000001"),
            quote("VN"),
            quote(TIMEZONE),
            quote("VND"),
            "NULL",
            quote("active"),
            jsonb({"synthetic": True, "scope": "group"}),
        ],
        [
            quote(str(stable_uuid("legal:development"))),
            quote(TENANT_ID),
            quote(LEGAL_ENTITY_CODE),
            quote("Công ty Cổ phần Phát triển Bất động sản ENTERPRISE Demo"),
            quote("ENTERPRISE Real Estate Demo"),
            quote("DEMO-0312345678"),
            quote("DEMO-0312345678"),
            quote("VN"),
            quote(TIMEZONE),
            quote("VND"),
            quote(PARENT_ENTITY_CODE),
            quote("active"),
            jsonb({"synthetic": True, "scope": "legal-entity"}),
        ],
        [
            quote(str(stable_uuid("legal:dormant-spv"))),
            quote(TENANT_ID),
            quote("ENT_RE_DORMANT"),
            quote("Công ty Cổ phần Phát triển Dự án ENTERPRISE Dormant Demo"),
            quote("ENTERPRISE Dormant SPV"),
            "NULL",
            quote("DEMO-0311223344"),
            quote("VN"),
            quote(TIMEZONE),
            quote("VND"),
            quote(PARENT_ENTITY_CODE),
            quote("inactive"),
            jsonb({
                "synthetic": True,
                "scope": "dormant-project-company",
                "governance_note": "Thiếu số đăng ký mới sau khi tái cấu trúc.",
            }),
        ],
        [
            quote(str(stable_uuid("legal:merged-spv"))),
            quote(TENANT_ID),
            quote("ENT_RE_MERGED"),
            quote("Công ty TNHH Đầu tư ENTERPRISE Riverside Demo"),
            quote("ENTERPRISE Riverside"),
            quote("DEMO-0311223355"),
            "NULL",
            quote("VN"),
            quote(TIMEZONE),
            quote("VND"),
            quote(LEGAL_ENTITY_CODE),
            quote("merged"),
            jsonb({
                "synthetic": True,
                "scope": "merged-project-company",
                "successor_code": LEGAL_ENTITY_CODE,
            }),
        ],
    ]
    return insert(
        "legal_entities",
        columns,
        rows,
        "ON CONFLICT (tenant_id, legal_entity_code) DO NOTHING",
    )


def users_and_profiles_sql() -> str:
    def permission_data(role: str) -> str:
        return jsonb({
            "dashboard_permissions": default_executive_permissions(role),
        })

    role_specs = (
        (
            "Super Admin", "superadmin", "SUPER-ADMIN-001", PARENT_ENTITY_CODE,
            "Demo Super Admin", "read,write,admin", "Super Admin,platform,security",
            "Quản trị nền tảng",
        ),
        (
            "CEO / Executive", "ceo", "CEO-001", PARENT_ENTITY_CODE,
            "Demo CEO", "read,approve", "CEO,executive,investment_committee",
            "Ban điều hành",
        ),
        (
            "Business Director", "director", "DIRECTOR-001", LEGAL_ENTITY_CODE,
            "Demo Business Director", "read,write,review",
            "Business Director,investment,analyst", "Khối Kinh doanh",
        ),
        (
            "Sales", "sales", "SALES-001", LEGAL_ENTITY_CODE,
            "Demo Sales", "read,write,handoff", "Sales,sales,advisor",
            "Phòng Kinh doanh",
        ),
        (
            "PR, Branding & Marketing", "marketing", "MARKETING-001",
            LEGAL_ENTITY_CODE, "Demo Marketing", "read,write,review",
            "Marketing,branding,communications", "Truyền thông & Marketing",
        ),
        (
            "HR", "hr", "HR-001", PARENT_ENTITY_CODE,
            "Demo HR", "read,write,manage_people",
            "HR,people,training", "Nhân sự",
        ),
        (
            "IT & Security", "security", "IT-SEC-001", PARENT_ENTITY_CODE,
            "Demo IT & Security", "read,write,admin",
            "IT,security,iam", "CNTT & Bảo mật",
        ),
        (
            "Finance", "finance", "FINANCE-001", PARENT_ENTITY_CODE,
            "Demo Finance", "read,review,approve_budget",
            "Finance,forecast,planning", "Tài chính",
        ),
        (
            "Accounting", "accounting", "ACCOUNTING-001", PARENT_ENTITY_CODE,
            "Demo Accounting", "read,write,reconcile",
            "Accounting,ledger,receivables", "Kế toán",
        ),
        (
            "Legal & Compliance", "legal", "LEGAL-001", PARENT_ENTITY_CODE,
            "Demo Legal & Compliance", "read,review,approve",
            "Legal,compliance,risk", "Pháp chế & Tuân thủ",
        ),
        (
            "Office Administration", "office", "OFFICE-001", PARENT_ENTITY_CODE,
            "Demo Office Administration", "read,write,operate",
            "Office Admin,procurement,facilities", "Hành chính văn phòng",
        ),
        (
            "Business Partner", "partner", "PARTNER-001", LEGAL_ENTITY_CODE,
            "Demo Business Partner", "read",
            "Business Partner,external,project_collaboration", "Đối tác kinh doanh",
        ),
    )
    users = []
    for (
        role, username, employee_code, entity_code, display_name, access_fields,
        groups, business_unit,
    ) in role_specs:
        users.append([
            quote(TENANT_ID),
            quote("local"),
            quote(f"local:{username}"),
            quote(employee_code),
            quote(entity_code),
            quote(display_name),
            "1700000000",
            str(executive_role_code(role)),
            "200",
            quote(f"{username}@demo.enterprise.local"),
            quote(username),
            quote(hash_password(DEMO_LOGIN_PASSWORD, f"leo-demo-{username}")),
            text_array(access_fields.split(",")),
            text_array([
                role,
                *(group for group in groups.split(",") if group != role),
            ]),
            quote(business_unit),
            "TRUE",
            permission_data(role),
        ])
    user_sql = insert(
        "system_users",
        (
            "tenant_id",
            "auth_provider",
            "external_subject",
            "employee_code",
            "legal_entity_code",
            "display_name",
            "creation_time",
            "role",
            "status",
            "user_email",
            "user_login",
            "user_pass",
            "access_profile_fields",
            "in_groups",
            "business_unit",
            "is_active",
            "custom_data",
        ),
        users,
        """ON CONFLICT (tenant_id, user_login) DO UPDATE SET
  auth_provider = EXCLUDED.auth_provider,
  external_subject = EXCLUDED.external_subject,
  employee_code = EXCLUDED.employee_code,
  legal_entity_code = EXCLUDED.legal_entity_code,
  display_name = EXCLUDED.display_name,
  role = EXCLUDED.role,
  status = EXCLUDED.status,
  user_email = EXCLUDED.user_email,
  user_pass = EXCLUDED.user_pass,
  access_profile_fields = EXCLUDED.access_profile_fields,
  in_groups = EXCLUDED.in_groups,
  business_unit = EXCLUDED.business_unit,
  is_active = EXCLUDED.is_active,
  custom_data = EXCLUDED.custom_data,
  updated_at = NOW()""",
    )

    profiles = [
        [
            quote(TENANT_ID),
            quote("customer_demo_anonym_001"),
            quote("anonymous"),
            quote("active"),
            quote("Khách tham quan demo 001"),
            "NULL",
            "NULL",
            quote("VN"),
            "NULL",
            "NULL",
            quote("vi"),
            "NULL",
            quote("internal"),
            jsonb({"synthetic": True, "acquisition_channel": "website"}),
            "seed_vec768('anonymous-customer-001')",
        ],
        [
            quote(TENANT_ID),
            quote("customer_demo_lead_001"),
            quote("lead"),
            quote("active"),
            quote("Khách hàng demo Hồng Phúc"),
            quote("hongphuc.demo@example.invalid"),
            quote("0900000001"),
            quote("VN"),
            "NULL",
            "NULL",
            quote("vi"),
            quote(AS_OF),
            quote("confidential"),
            jsonb({"synthetic": True, "consent_scope": "sales_handoff"}),
            "seed_vec768('lead-customer-001')",
        ],
    ]
    profile_sql = insert(
        "customer_profile",
        CUSTOMER_PROFILE_COLUMNS,
        profiles,
        "ON CONFLICT (tenant_id, cdp_profile_id) DO NOTHING",
    )
    return user_sql + "\n" + profile_sql


def role_access_grants_sql() -> str:
    roles = (
        "Sales",
        "PR, Branding & Marketing",
        "HR",
        "Finance",
        "Accounting",
        "Legal & Compliance",
        "Office Administration",
        "Business Partner",
    )
    rows = [
        [
            quote(str(stable_uuid(f"demo:role-access:{role}"))),
            quote(TENANT_ID),
            quote("role"),
            quote(f"role:{role}"),
            quote("tenant"),
            "NULL",
            "NULL",
            "NULL",
            quote(role),
            text_array(["view"]),
            quote("2026-01-01T00:00:00+07:00"),
            quote("demo-seed-admin"),
        ]
        for role in roles
    ]
    return insert(
        "access_grants",
        (
            "id",
            "tenant_id",
            "principal_type",
            "principal_subject",
            "resource_type",
            "resource_id",
            "legal_entity_code",
            "project_id",
            "role",
            "permissions",
            "valid_from",
            "granted_by",
        ),
        rows,
        """ON CONFLICT (id) DO UPDATE SET
  principal_type = EXCLUDED.principal_type,
  principal_subject = EXCLUDED.principal_subject,
  resource_type = EXCLUDED.resource_type,
  resource_id = EXCLUDED.resource_id,
  legal_entity_code = EXCLUDED.legal_entity_code,
  project_id = EXCLUDED.project_id,
  role = EXCLUDED.role,
  permissions = EXCLUDED.permissions,
  valid_from = EXCLUDED.valid_from,
  granted_by = EXCLUDED.granted_by,
  valid_until = NULL,
  revoked_at = NULL,
  revoked_by = NULL""",
    )


def role_assignments_sql() -> str:
    return f"""INSERT INTO enterprise_user_roles (
    tenant_id, user_id, role_code, is_primary, assigned_by
)
SELECT tenant_id, id, role, TRUE, 'demo-seed'
FROM system_users
WHERE tenant_id = {quote(TENANT_ID)}
  AND role IN (1000, 900, 700, 600, 550, 500, 450, 400, 350, 300, 250, 200)
ON CONFLICT (tenant_id, user_id, role_code) DO UPDATE SET
  is_primary = TRUE,
  assigned_by = EXCLUDED.assigned_by,
  valid_from = CASE
    WHEN enterprise_user_roles.revoked_at IS NULL
      THEN enterprise_user_roles.valid_from
    ELSE NOW()
  END,
  valid_until = NULL,
  revoked_at = NULL,
  updated_at = NOW();"""


def project_and_units_sql() -> str:
    project_id = stable_uuid("project:river-park")
    project = insert(
        "real_estate_projects",
        (
            "id",
            "tenant_id",
            "project_code",
            "legal_entity_code",
            "name",
            "project_type",
            "status",
            "address",
            "district",
            "city",
            "region_id",
            "latitude",
            "longitude",
            "geom",
            "description",
            "attributes",
            "sales_approval_status",
            "published_at",
            "source_system",
            "source_record_id",
            "source_updated_at",
        ),
        [[
            quote(str(project_id)),
            quote(TENANT_ID),
            quote(PROJECT_CODE),
            quote(LEGAL_ENTITY_CODE),
            quote("Khu đô thị ENTERPRISE River Park"),
            quote("mixed_use"),
            quote("selling"),
            quote("Khu đô thị mới, xã Bình Hưng, huyện Bình Chánh"),
            quote("Bình Chánh"),
            quote("TP. Hồ Chí Minh"),
            quote("VN-HO-CHI-MINH"),
            "10.702600",
            "106.674800",
            point(106.674800, 10.702600),
            quote(
                "Dự án tổng hợp căn hộ, shophouse và tiện ích nội khu tại "
                "cửa ngõ phía Nam TP. Hồ Chí Minh."
            ),
            jsonb({
                "developer": "ENTERPRISE Real Estate Demo",
                "phase": "Giai đoạn 1",
                "amenities": [
                    "công viên ven sông",
                    "trường mầm non",
                    "trung tâm thương mại",
                    "bến xe buýt",
                ],
                "legal_summary": "Bộ tài liệu pháp lý demo đã được phê duyệt để trình diễn.",
                "public_notice": "Dữ liệu tổng hợp chỉ dành cho demo; không phải chào bán thực tế.",
                "handoff_year": 2028,
            }),
            quote("approved"),
            quote("2026-11-20T09:00:00+07:00"),
            quote(SOURCE_SYSTEM),
            quote("PROJECT-HCM-TP-RIVER-01"),
            quote(AS_OF),
        ]],
        "ON CONFLICT (tenant_id, project_code) DO NOTHING",
    )

    unit_specs = [
        ("A-1205", "A", 12, "apartment", 2, 2, 74.50, 82.10, "Đông Bắc", "Công viên ven sông", 5_100_000_000, "available"),
        ("A-1808", "A", 18, "apartment", 3, 2, 91.20, 101.40, "Nam", "Hồ cảnh quan", 6_450_000_000, "hold"),
        ("S-003", "S", 1, "shophouse", 0, 3, 118.00, 132.00, "Tây Nam", "Phố thương mại", 12_800_000_000, "available"),
        ("A-0902", "A", 9, "apartment", 2, 2, 74.50, 82.10, "Đông", "Đường nội khu", 4_950_000_000, "sold"),
        ("A-1501", "A", 15, "apartment", 3, 2, 91.20, 101.40, "Bắc", "Không gian xanh", 6_200_000_000, "withdrawn"),
    ]
    rows = []
    for code, block, floor, unit_type, bedrooms, bathrooms, net_area, gross_area, orientation, view, price, status in unit_specs:
        rows.append([
            quote(str(stable_uuid(f"unit:{code}"))),
            quote(TENANT_ID),
            quote(str(project_id)),
            quote(code),
            quote(block),
            str(floor),
            quote(unit_type),
            str(bedrooms),
            str(bathrooms),
            str(net_area),
            str(gross_area),
            quote(orientation),
            quote(view),
            str(price),
            quote("VND"),
            "3",
            quote(status),
            quote(AS_OF),
            "TRUE" if status != "withdrawn" else "FALSE",
            jsonb({
                "synthetic": True,
                "delivery_condition": "Hoàn thiện cơ bản theo hồ sơ dự án demo",
                "payment_policy_version": "PAYMENT-ERP-2026-03",
            }),
            quote("demo_inventory"),
            quote(f"UNIT-{code}"),
            quote(AS_OF),
            "1",
        ])
    units = insert(
        "real_estate_units",
        (
            "id",
            "tenant_id",
            "project_id",
            "unit_code",
            "block_code",
            "floor_number",
            "unit_type",
            "bedroom_count",
            "bathroom_count",
            "net_area_m2",
            "gross_area_m2",
            "orientation",
            "view_description",
            "list_price",
            "currency",
            "price_version",
            "inventory_status",
            "status_as_of",
            "is_public",
            "attributes",
            "source_system",
            "source_record_id",
            "source_updated_at",
            "version",
        ),
        rows,
        "ON CONFLICT (tenant_id, project_id, unit_code) DO NOTHING",
    )
    return project + "\n" + units


def _knowledge_documents() -> list[dict[str, Any]]:
    project_id = stable_uuid("project:river-park")
    opportunity_id = stable_uuid("opportunity:land-binh-chanh-01")
    return [
        {
            "id": stable_uuid("knowledge:project-overview"),
            "record": "DOC-PROJECT-OVERVIEW-2026-03",
            "name": "Hồ sơ giới thiệu ENTERPRISE River Park",
            "type": "knowledge_base_article",
            "scope": "public",
            "project_id": project_id,
            "opportunity_id": None,
            "content": (
                "## Tổng quan dự án\n\n"
                "ENTERPRISE River Park là dự án tổng hợp tại Bình Chánh, "
                "TP. Hồ Chí Minh, do ENTERPRISE Real Estate Demo phát triển trong "
                "bộ dữ liệu trình diễn. Thành phần gồm căn hộ, shophouse, công "
                "viên ven sông, trường mầm non, trung tâm thương mại và bến xe "
                "buýt. Tài liệu bán hàng phải kiểm tra lại vị trí, pháp lý, lịch "
                "bàn giao và bảng hàng trước khi trao cho khách hàng.\n\n"
                "## Bảng hàng tham khảo ngày 04/12/2026\n\n"
                "- Căn A-1205, 2 phòng ngủ, 2 phòng tắm, thông thủy 74,5 m², "
                "tim tường 82,1 m², hướng Đông Bắc, nhìn công viên ven sông: "
                "5,1 tỷ VND; trạng thái `available`.\n"
                "- Căn A-1808, 3 phòng ngủ, thông thủy 91,2 m²: 6,45 tỷ VND; "
                "trạng thái `hold`.\n"
                "- Shophouse S-003, thông thủy 118 m²: 12,8 tỷ VND; trạng thái "
                "`available`.\n\n"
                "Giá, tồn kho và điều kiện mua chỉ có giá trị trong môi trường "
                "demo. Chuyên viên phải xác nhận nguồn được phê duyệt trước khi "
                "tư vấn, tính toán vay hoặc phát hành chào bán."
            ),
        },
        {
            "id": stable_uuid("knowledge:payment-policy"),
            "record": "DOC-PAYMENT-POLICY-2026-03",
            "name": "Chính sách thanh toán tham khảo – phiên bản demo 3",
            "type": "knowledge_base_article",
            "scope": "public",
            "project_id": project_id,
            "opportunity_id": None,
            "content": (
                "## Tiến độ thanh toán tham khảo\n\n"
                "1. Đặt cọc: 5%.\n"
                "2. Khi ký hợp đồng: 25%, cộng nghĩa vụ tài chính được xác nhận "
                "trong hồ sơ chính thức.\n"
                "3. Trong thời gian xây dựng: 20% theo tiến độ đã được duyệt.\n"
                "4. Khi nhận nhà: 45%.\n"
                "5. Khi hoàn thiện hồ sơ sổ: 5%.\n\n"
                "## Kiểm soát bắt buộc\n\n"
                "Mọi báo giá phải gắn phiên bản chính sách, ngày hiệu lực và căn "
                "áp dụng. Không tự suy diễn lãi suất, phí vay, ưu đãi, phạt chậm "
                "thanh toán hay điều kiện giải ngân. Tư vấn vay chỉ được dựa "
                "trên hạn mức và xác nhận hiện hành của ngân hàng. Dữ liệu trên "
                "là mô phỏng demo, không phải thẩm định tín dụng, cam kết cho vay "
                "hoặc điều khoản hợp đồng."
            ),
        },
        {
            "id": stable_uuid("knowledge:land-planning"),
            "record": "DOC-LAND-PLANNING-2026-01",
            "name": "Tóm tắt hồ sơ quy hoạch cơ hội Bình Chánh",
            "type": "report_analytics",
            "scope": "internal",
            "project_id": None,
            "opportunity_id": opportunity_id,
            "content": (
                "## Cơ sở đánh giá hiện có\n\n"
                "Hồ sơ nội bộ ghi nhận quỹ đất tại Bình Chánh có quy mô 48.500 m² "
                "và giá chào tham khảo 720 tỷ VND. Khu vực nằm trong định hướng "
                "phát triển đô thị phía Nam, nhưng hồ sơ này chưa phải kết luận "
                "quy hoạch hoặc pháp lý.\n\n"
                "## Việc cần xác nhận trước thẩm định\n\n"
                "- Số tờ/số thửa, chủ sở hữu và tranh chấp hiện hữu.\n"
                "- Chỉ giới đường đỏ, ranh quy hoạch, mục đích sử dụng và hệ số "
                "sử dụng đất từ cơ quan có thẩm quyền.\n"
                "- Hạ tầng, chi phí giải phóng mặt bằng, nghĩa vụ đầu tư và thời "
                "điểm được phép triển khai.\n"
                "- Giá trị theo ít nhất một bộ giao dịch tương đương có thể kiểm "
                "chứng và ngày định giá.\n\n"
                "Mọi nội dung đều là dữ liệu tổng hợp. Không sử dụng tài liệu này "
                "làm kết luận pháp lý, định giá hay quyết định phê duyệt đầu tư."
            ),
        },
        {
            "id": stable_uuid("knowledge:customer-handoff"),
            "record": "DOC-SALES-HANDOFF-PLAYBOOK-2026-01",
            "name": "Quy trình chuyển nhu cầu khách hàng cho đội Sales",
            "type": "knowledge_base_article",
            "scope": "internal",
            "project_id": project_id,
            "opportunity_id": None,
            "content": (
                "## Định nghĩa handoff hợp lệ\n\n"
                "Chỉ chuyển khách hàng cho đội Sales khi có mục đích liên hệ rõ "
                "ràng, consent còn hiệu lực và thông tin tối thiểu gồm dự án/căn "
                "quan tâm, ngân sách tự khai và khung giờ thuận tiện. Không đưa "
                "toàn bộ lịch sử hội thoại vào yêu cầu handoff.\n\n"
                "## Danh sách kiểm tra\n\n"
                "- Xác nhận consent theo tenant và dự án.\n"
                "- Loại bỏ dữ liệu không liên quan, bí mật và thông tin tài chính "
                "không cần thiết.\n"
                "- Gắn lead với căn/dự án bằng mã nghiệp vụ đã kiểm tra.\n"
                "- Ghi rõ thời điểm phản hồi, chủ sở hữu và trạng thái tiếp nhận.\n"
                "- Khi khách hàng rút consent, dừng liên hệ và áp dụng chính sách "
                "xoá/ẩn dữ liệu tương ứng.\n\n"
                "Đây là quy trình demo bằng dữ liệu tổng hợp; không phải chính sách "
                "pháp lý cuối cùng hoặc thay thế quy trình phê duyệt của doanh nghiệp."
            ),
        },
    ]


def _enrich_knowledge_documents(
    documents: list[dict[str, Any]],
    client: Any,
) -> list[dict[str, Any]]:
    enriched = [dict(document) for document in documents]
    for document in enriched:
        generated = client.generate_content(
            (
                "Cải thiện độ thực tế, cấu trúc và khả năng tra cứu của tài liệu "
                "sau đây cho nhân viên dự án, Sales hoặc đầu tư. Giữ nguyên mọi "
                "fact, mã, số liệu và ngày. Có thể đổi câu chữ, thêm heading, "
                "checklist và giới hạn sử dụng, nhưng không suy luận thêm dữ "
                "liệu nghiệp vụ. Nêu rõ đây là dữ liệu demo/tổng hợp và phải đối "
                "chiếu nguồn được phê duyệt.\n\n"
                f"Tên tài liệu: {document['name']}\n"
                f"Phạm vi: {document['scope']}\n\n"
                f"{document['content']}"
            ),
            temperature=0.2,
            on_error=str(document["content"]),
            max_output_tokens=1600,
            system_instruction=AI_KNOWLEDGE_SYSTEM_INSTRUCTION,
        ).strip()
        generated = "\n".join(line.rstrip() for line in generated.splitlines())
        normalized = generated.casefold()
        has_demo_disclaimer = any(
            marker in normalized
            for marker in ("demo", "dữ liệu tổng hợp", "synthetic")
        )
        if 300 <= len(generated) <= 8_000 and has_demo_disclaimer:
            document["content"] = generated
            document["generation_method"] = "AIClient.generate_content"
        else:
            document["generation_method"] = "curated_fallback"
    return enriched


def knowledge_sql(ai_client: Any | None = None) -> str:
    documents = _knowledge_documents()
    if ai_client is not None:
        documents = _enrich_knowledge_documents(documents, ai_client)

    source_rows: list[list[str]] = []
    chunk_rows: list[list[str]] = []
    for index, doc in enumerate(documents, start=1):
        source_rows.append([
            quote(str(doc["id"])),
            quote(TENANT_ID),
            quote("demo-knowledge-admin"),
            quote(str(doc["type"])),
            quote(str(doc["name"])),
            quote(content_summary(str(doc["content"]))),
            quote(str(doc["record"])),
            quote(f"demo://real-estate/{doc['record']}"),
            quote("active"),
            quote(str(doc["scope"])),
            quote("approved"),
            quote("Business Director"),
            str(1),
            str(1),
            quote("2026-01-01T00:00:00+07:00"),
            quote("2027-12-31T23:59:59+07:00"),
            quote("demo-reviewer"),
            quote(AS_OF if doc["record"] == "DOC-PROJECT-OVERVIEW-2026-03"
                  else "2026-11-20T09:00:00+07:00"),
            quote(str(doc["record"])),
            quote(LEGAL_ENTITY_CODE),
            quote(str(doc["project_id"])) if doc["project_id"] else "NULL",
            quote(str(doc["opportunity_id"])) if doc["opportunity_id"] else "NULL",
            quote(hashlib.sha256(str(doc["content"]).encode("utf-8")).hexdigest()),
            jsonb({
                "synthetic": True,
                "source": SOURCE_SYSTEM,
                "language": "vi",
                "content_version": 1,
                "embedding_status": "pending_semantic",
                "generation_method": doc.get("generation_method", "curated"),
            }),
        ])
        chunk_id = stable_uuid(f"knowledge-chunk:{doc['record']}")
        chunk_rows.append([
            quote(str(chunk_id)),
            quote(TENANT_ID),
            quote(str(doc["id"])),
            quote(str(doc["content"])),
            f"seed_vec768('knowledge-{index}')",
            "0",
            "TRUE",
            jsonb({
                "project_id": str(doc["project_id"]) if doc["project_id"] else None,
                "opportunity_id": str(doc["opportunity_id"]) if doc["opportunity_id"] else None,
                "document_id": str(doc["id"]),
                "page_number": 1,
                "section": "Tài liệu demo",
                "source_url": f"demo://real-estate/{doc['record']}",
                "effective_from": "2026-01-01T00:00:00+07:00",
                "effective_until": "2027-12-31T23:59:59+07:00",
                "approval_status": "approved",
                "visibility_scope": doc["scope"],
                "content_hash": hashlib.sha256(str(doc["content"]).encode("utf-8")).hexdigest(),
                "synthetic": True,
                "embedding_seed": "deterministic",
            }),
        ])

    sources = insert(
        "knowledge_sources",
        (
            "id",
            "tenant_id",
            "user_id",
            "source_type",
            "name",
            "summary",
            "code_name",
            "uri",
            "status",
            "visibility_scope",
            "approval_status",
            "owner_unit",
            "content_version",
            "chunk_count",
            "effective_from",
            "effective_until",
            "approved_by",
            "approved_at",
            "source_record_id",
            "legal_entity_code",
            "project_id",
            "opportunity_id",
            "checksum_sha256",
            "metadata",
        ),
        source_rows,
        "ON CONFLICT (id) DO NOTHING",
    )
    chunks = insert(
        "knowledge_chunks",
        (
            "id",
            "tenant_id",
            "source_id",
            "content",
            "embedding",
            "chunk_sequence",
            "retrievable",
            "metadata",
        ),
        chunk_rows,
        "ON CONFLICT (tenant_id, id) DO NOTHING",
    )
    return (
        sources
        + "\n"
        + chunks
        + "\n"
        + _knowledge_chunk_count_update_sql()
    )


def investment_sql() -> str:
    project_id = stable_uuid("project:river-park")
    opportunity_id = stable_uuid("opportunity:land-binh-chanh-01")
    run_id = stable_uuid("run:investment-001")
    scenario_ids = [
        stable_uuid("scenario:land-binh-chanh:base"),
        stable_uuid("scenario:land-binh-chanh:upside"),
        stable_uuid("scenario:land-binh-chanh:downside"),
    ]
    report_id = stable_uuid("report:investment-001")

    opportunity = insert(
        "investment_opportunities",
        (
            "id",
            "tenant_id",
            "project_id",
            "opportunity_code",
            "legal_entity_code",
            "name",
            "address",
            "latitude",
            "longitude",
            "geom",
            "land_area_m2",
            "asking_price",
            "currency",
            "owner_subject",
            "owner_unit",
            "status",
            "verification_status",
            "source_system",
            "source_record_id",
            "attributes",
        ),
        [[
            quote(str(opportunity_id)),
            quote(TENANT_ID),
            quote(str(project_id)),
            quote("LAND-BC-2026-001"),
            quote(LEGAL_ENTITY_CODE),
            quote("Cơ hội quỹ đất Bình Chánh – cửa ngõ phía Nam"),
            quote("Xã Bình Hưng, huyện Bình Chánh, TP. Hồ Chí Minh"),
            "10.707400",
            "106.650900",
            point(106.650900, 10.707400),
            "48500.00",
            "720000000000",
            quote("VND"),
            quote("demo-investment-analyst"),
            quote("CEO / Executive"),
            quote("ready_for_review"),
            quote("partially_verified"),
            quote(SOURCE_SYSTEM),
            quote("LAND-BC-2026-001"),
            jsonb({
                "synthetic": True,
                "proposed_land_use": "khu đô thị nhà ở thấp tầng và căn hộ",
                "missing_information": [
                    "xác nhận chỉ giới đường đỏ",
                    "hồ sơ pháp lý và lịch sử sử dụng đất",
                    "đánh giá giao dịch tương đương từ nguồn chính thức",
                ],
                "planning_status": "cần chuyên gia xác nhận",
            }),
        ]],
        "ON CONFLICT (tenant_id, opportunity_code) DO NOTHING",
    )

    work_run = insert(
        "ai_work_runs",
        WORK_RUN_COLUMNS,
        [[
            quote(str(run_id)),
            quote(TENANT_ID),
            quote("investment_analysis"),
            quote("investment_opportunity"),
            quote(str(opportunity_id)),
            quote("demo-dagster-investment-001"),
            quote("demo-investment-analyst"),
            quote("investment:LAND-BC-2026-001:v1"),
            quote(hashlib.sha256(b"LAND-BC-2026-001:v1").hexdigest()),
            quote("demo"),
            quote("investment-demo-model"),
            quote("investment-report-v1"),
            quote("investment-guardrail-v1"),
            quote("ready_for_review"),
            "100",
            quote("2026-12-04T07:00:00+07:00"),
            quote(AS_OF),
        ]],
        "ON CONFLICT (id) DO NOTHING",
    )

    scenario_data = [
        (
            "base",
            {
                "asking_price": 720_000_000_000,
                "development_cost": 1_850_000_000_000,
                "exit_value": 3_350_000_000_000,
                "finance_rate": 0.105,
                "holding_years": 5,
            },
            {
                "estimated_total_cost": 2_570_000_000_000,
                "estimated_nominal_margin": 780_000_000_000,
                "estimated_margin_pct": 30.35,
                "indicative_price_ceiling": 805_000_000_000,
                "warning": "Giá trần chỉ theo giả định demo, không phải định giá.",
            },
        ),
        (
            "upside",
            {
                "asking_price": 720_000_000_000,
                "development_cost": 1_790_000_000_000,
                "exit_value": 3_650_000_000_000,
                "finance_rate": 0.095,
                "holding_years": 4.5,
            },
            {
                "estimated_total_cost": 2_510_000_000_000,
                "estimated_nominal_margin": 1_140_000_000_000,
                "estimated_margin_pct": 45.42,
                "indicative_price_ceiling": 940_000_000_000,
                "warning": "Kịch bản upside phụ thuộc mạnh vào giá bán và tiến độ.",
            },
        ),
        (
            "downside",
            {
                "asking_price": 720_000_000_000,
                "development_cost": 1_950_000_000_000,
                "exit_value": 2_950_000_000_000,
                "finance_rate": 0.125,
                "holding_years": 6,
            },
            {
                "estimated_total_cost": 2_670_000_000_000,
                "estimated_nominal_margin": 280_000_000_000,
                "estimated_margin_pct": 10.49,
                "indicative_price_ceiling": 610_000_000_000,
                "warning": "Kịch bản downside chưa tính chi phí phát sinh ngoài giả định.",
            },
        ),
    ]
    scenarios = insert(
        "investment_scenarios",
        (
            "id",
            "tenant_id",
            "opportunity_id",
            "scenario_code",
            "version",
            "calculation_version",
            "assumptions",
            "results",
            "currency",
            "input_evidence_ids",
            "status",
            "calculated_at",
            "created_by",
        ),
        [
            [
                quote(str(scenario_id)),
                quote(TENANT_ID),
                quote(str(opportunity_id)),
                quote(code),
                "1",
                quote("financial-engine-demo-v1"),
                jsonb(assumptions),
                jsonb(results),
                quote("VND"),
                uuid_array([stable_uuid("knowledge-chunk:DOC-LAND-PLANNING-2026-01")]),
                quote("review"),
                quote(AS_OF),
                quote("demo-investment-analyst"),
            ]
            for scenario_id, (code, assumptions, results) in zip(scenario_ids, scenario_data)
        ],
        "ON CONFLICT (tenant_id, opportunity_id, scenario_code, version) DO NOTHING",
    )

    report_content = {
        "summary": (
            "Cơ hội phù hợp để đưa vào vòng thẩm định nhưng chưa đủ căn cứ để "
            "phê duyệt đầu tư."
        ),
        "verified_facts": [
            {
                "claim": "Diện tích thông tin đầu vào là 48.500 m2.",
                "status": "unverified",
                "evidence_id": None,
            },
            {
                "claim": "Giá chào là 720 tỷ VND.",
                "status": "partially_verified",
                "evidence_id": None,
            },
        ],
        "missing_information": [
            "Giấy tờ pháp lý đất và lịch sử sử dụng",
            "Quy hoạch/chỉ giới chính thức",
            "Nguồn giao dịch so sánh có kiểm chứng",
        ],
        "risks": [
            {
                "code": "LEGAL-001",
                "severity": "high",
                "description": "Chưa xác nhận đủ căn cứ pháp lý để tự kết luận quyền sử dụng đất.",
                "owner": "Pháp chế",
            },
            {
                "code": "PLAN-001",
                "severity": "high",
                "description": "Hệ số, chỉ giới và quy mô phát triển chưa được xác minh.",
                "owner": "Khối Đầu tư",
            },
        ],
        "scenario_ids": [str(item) for item in scenario_ids],
        "disclaimer": (
            "Bản nháp do AI hỗ trợ. Không phải kết luận pháp lý, định giá "
            "hoặc phê duyệt đầu tư."
        ),
    }
    report = insert(
        "investment_reports",
        (
            "id",
            "tenant_id",
            "opportunity_id",
            "version",
            "analysis_run_id",
            "status",
            "title",
            "content",
            "citation_ids",
            "source_snapshot",
            "quality_summary",
            "generated_at",
            "submitted_by",
            "submitted_at",
        ),
        [[
            quote(str(report_id)),
            quote(TENANT_ID),
            quote(str(opportunity_id)),
            "1",
            quote(str(run_id)),
            quote("ready_for_review"),
            quote("Bản tóm tắt đầu tư – Cơ hội Bình Chánh"),
            jsonb(report_content),
            uuid_array([stable_uuid("knowledge-chunk:DOC-LAND-PLANNING-2026-01")]),
            jsonb({
                "opportunity_version": 1,
                "scenario_versions": ["base-v1", "upside-v1", "downside-v1"],
                "knowledge_versions": ["DOC-LAND-PLANNING-2026-01-v1"],
            }),
            jsonb({
                "coverage": "partial",
                "legal_confirmed": False,
                "financial_engine": "financial-engine-demo-v1",
            }),
            quote(AS_OF),
            quote("demo-investment-analyst"),
            quote(AS_OF),
        ]],
        "ON CONFLICT (tenant_id, opportunity_id, version) DO NOTHING",
    )
    audit = insert(
        "domain_audit_events",
        (
            "id",
            "tenant_id",
            "actor_subject",
            "action",
            "entity_type",
            "entity_id",
            "request_id",
            "work_run_id",
            "before_hash",
            "after_hash",
            "detail",
        ),
        [[
            quote(str(stable_uuid("audit:report-submitted"))),
            quote(TENANT_ID),
            quote("demo-investment-analyst"),
            quote("investment_report.submitted"),
            quote("investment_report"),
            quote(str(report_id)),
            quote("demo-request-investment-001"),
            quote(str(run_id)),
            "NULL",
            quote(hashlib.sha256(json.dumps(report_content, sort_keys=True).encode()).hexdigest()),
            jsonb({"synthetic": True, "report_version": 1}),
        ]],
        "ON CONFLICT (id) DO NOTHING",
    )
    return opportunity + "\n" + work_run + "\n" + scenarios + "\n" + report + "\n" + audit


def executive_sql() -> str:
    project_id = stable_uuid("project:river-park")
    brief_run_id = stable_uuid("run:executive-001")
    brief_id = stable_uuid("brief:2026-12-04")
    metric_definitions = [
        ("sales_contract_value", "Giá trị hợp đồng bán hàng", "sales", "VND", "higher"),
        ("cash_collected", "Tiền đã thu", "cash", "VND", "higher"),
        ("overdue_receivable", "Công nợ quá hạn", "receivables", "VND", "lower"),
        ("project_progress", "Tiến độ dự án", "project", "percent", "target"),
        ("project_cost_variance", "Sai lệch chi phí dự án", "cost", "percent", "lower"),
        ("legal_due_obligations", "Nghĩa vụ pháp lý sắp đến hạn", "legal", "count", "lower"),
    ]
    definitions = []
    for code, name, category, unit, direction in metric_definitions:
        definitions.append([
            quote(str(stable_uuid(f"metric:{code}"))),
            quote(TENANT_ID),
            quote(code),
            quote(name),
            quote(category),
            quote(unit),
            quote(direction),
            jsonb({
                "grain": ["tenant", "legal_entity", "project", "period"],
                "timezone": TIMEZONE,
                "missing_is_zero": False,
                "aggregation": "sum" if unit != "percent" else "weighted_or_latest",
            }),
            "240",
            quote(
                "Finance"
                if category in {"cash", "receivables", "cost"}
                else "Business Director"
                if category == "project"
                else "Legal & Compliance"
                if category == "legal"
                else "Sales"
            ),
            text_array(["crm_demo", "accounting_demo", "project_control_demo"]),
            quote("active"),
            "1",
        ])
    definition_sql = insert(
        "business_metric_definitions",
        (
            "id",
            "tenant_id",
            "metric_code",
            "name",
            "category",
            "unit",
            "direction",
            "aggregation_rule",
            "freshness_sla_minutes",
            "owner_unit",
            "source_systems",
            "status",
            "version",
        ),
        definitions,
        "ON CONFLICT (tenant_id, metric_code, version) DO NOTHING",
    )

    values = [
        ("sales_contract_value", 185_000_000_000, 170_000_000_000, 168_000_000_000, "VND", "final", "fresh"),
        ("cash_collected", 72_500_000_000, 68_000_000_000, 61_200_000_000, "VND", "final", "fresh"),
        ("overdue_receivable", 8_750_000_000, 5_000_000_000, 6_100_000_000, "VND", "provisional", "fresh"),
        ("project_progress", 42.30, 40.00, 37.80, "percent", "final", "fresh"),
        ("project_cost_variance", 3.80, 2.00, 2.70, "percent", "provisional", "fresh"),
        ("legal_due_obligations", 3, 0, 2, "count", "final", "fresh"),
    ]
    metric_rows = []
    metric_value_ids: dict[str, uuid.UUID] = {}
    for code, value, target, previous, unit, data_status, quality_status in values:
        value_id = stable_uuid(f"metric-value:{code}:2026-12-04")
        metric_value_ids[code] = value_id
        metric_rows.append([
            quote(str(value_id)),
            quote(TENANT_ID),
            quote(str(stable_uuid(f"metric:{code}"))),
            quote("day"),
            quote("2026-12-04"),
            quote("2026-12-04"),
            quote(LEGAL_ENTITY_CODE),
            quote(str(project_id)),
            str(value),
            str(target),
            str(previous),
            quote(unit),
            "NULL" if unit in {"percent", "count"} else quote("VND"),
            quote(data_status),
            quote(quality_status),
            quote(AS_OF),
            quote(
                "crm_demo"
                if code == "sales_contract_value"
                else "project_control_demo"
                if code in {"project_progress", "project_cost_variance"}
                else "legal_demo"
                if code == "legal_due_obligations"
                else "accounting_demo"
            ),
            quote(f"METRIC-{code.upper()}-20261204"),
            quote("2026-12-04T07:15:00+07:00"),
            "1",
            jsonb({
                "synthetic": True,
                "timezone": TIMEZONE,
                "source_batch": "DEMO-20261204-AM",
                "reconciled": True,
            }),
        ])
    value_sql = insert(
        "business_metric_values",
        (
            "id",
            "tenant_id",
            "metric_definition_id",
            "period_type",
            "period_start",
            "period_end",
            "legal_entity_code",
            "project_id",
            "value",
            "target_value",
            "previous_value",
            "unit",
            "currency",
            "data_status",
            "quality_status",
            "as_of",
            "source_system",
            "source_record_id",
            "source_updated_at",
            "snapshot_version",
            "lineage",
        ),
        metric_rows,
        (
            "ON CONFLICT (tenant_id, metric_definition_id, period_type, period_start, "
            "period_end, legal_entity_code, project_id, source_system, source_record_id, "
            "snapshot_version) DO NOTHING"
        ),
    )

    run_sql = insert(
        "ai_work_runs",
        WORK_RUN_COLUMNS,
        [[
            quote(str(brief_run_id)),
            quote(TENANT_ID),
            quote("executive_brief"),
            quote("executive_brief"),
            quote(str(brief_id)),
            quote("demo-dagster-brief-20261204"),
            quote("demo-chairman"),
            quote("executive-brief:2026-12-04:v1"),
            quote(hashlib.sha256("executive-brief-2026-12-04-v1".encode()).hexdigest()),
            quote("demo"),
            quote("executive-demo-model"),
            quote("executive-brief-v1"),
            quote("executive-guardrail-v1"),
            quote("completed"),
            "100",
            quote("2026-12-04T07:20:00+07:00"),
            quote(AS_OF),
        ]],
        "ON CONFLICT (id) DO NOTHING",
    )

    changes = [
        {
            "title": "Tiền đã thu vượt kế hoạch",
            "value": 72_500_000_000,
            "target": 68_000_000_000,
            "variance": 4_500_000_000,
            "metric_id": str(metric_value_ids["cash_collected"]),
        },
        {
            "title": "Công nợ quá hạn vượt ngưỡng",
            "value": 8_750_000_000,
            "target": 5_000_000_000,
            "variance": 3_750_000_000,
            "metric_id": str(metric_value_ids["overdue_receivable"]),
        },
        {
            "title": "Chi phí dự án đang vượt kế hoạch 3,8%",
            "value": 3.80,
            "target": 2.00,
            "variance": 1.80,
            "metric_id": str(metric_value_ids["project_cost_variance"]),
        },
    ]
    risks = [
        {
            "title": "3 nghĩa vụ pháp lý đến hạn trong 14 ngày",
            "severity": "high",
            "metric_id": str(metric_value_ids["legal_due_obligations"]),
            "owner": "Pháp chế",
        },
        {
            "title": "Công nợ quá hạn đòi hỏi kế hoạch theo dõi trong ngày",
            "severity": "medium",
            "metric_id": str(metric_value_ids["overdue_receivable"]),
            "owner": "Khối Tài chính",
        },
    ]
    source_snapshot = {
        "as_of": AS_OF,
        "metric_value_ids": [str(item) for item in metric_value_ids.values()],
        "missing_metrics": [],
        "synthetic": True,
    }
    brief_content = {
        "headline": "Thanh khoản tốt hơn kế hoạch; cần xử lý công nợ và nghĩa vụ pháp lý.",
        "material_changes": changes,
        "risks": risks,
        "decisions_required": [
            "Phê duyệt kế hoạch xử lý 8,75 tỷ VND công nợ quá hạn.",
            "Xác nhận người chịu trách nhiệm cho 3 nghĩa vụ pháp lý đến hạn.",
            "Duyệt rà soát gói chi phí vượt 2% ngưỡng kế hoạch.",
        ],
        "source_disclosure": "Tất cả số liệu là dữ liệu tổng hợp demo.",
    }
    brief_sql = insert(
        "executive_briefs",
        (
            "id",
            "tenant_id",
            "brief_date",
            "audience_role",
            "legal_entity_code",
            "project_id",
            "version",
            "status",
            "title",
            "content",
            "source_snapshot",
            "quality_summary",
            "generated_by_run_id",
            "generated_at",
            "reviewed_by",
            "reviewed_at",
        ),
        [[
            quote(str(brief_id)),
            quote(TENANT_ID),
            quote("2026-12-04"),
            quote("chairman"),
            quote(LEGAL_ENTITY_CODE),
            quote(str(project_id)),
            "1",
            quote("published"),
            quote("Bản tin điều hành 04/12/2026 – ENTERPRISE River Park"),
            jsonb(brief_content),
            jsonb(source_snapshot),
            jsonb({"fresh_metrics": 6, "stale_metrics": 0, "missing_metrics": 0}),
            quote(str(brief_run_id)),
            quote(AS_OF),
            quote("demo-chairman"),
            quote(AS_OF),
        ]],
        (
            "ON CONFLICT (tenant_id, brief_date, audience_role, legal_entity_code, project_id, version) "
            "DO NOTHING"
        ),
    )

    actions = insert(
        "management_actions",
        (
            "id",
            "tenant_id",
            "brief_id",
            "project_id",
            "metric_value_id",
            "title",
            "description",
            "owner_subject",
            "owner_unit",
            "priority",
            "status",
            "due_at",
            "source_ref",
            "created_by",
            "external_system",
            "external_task_id",
        ),
        [[
            quote(str(stable_uuid("action:overdue-receivable"))),
            quote(TENANT_ID),
            quote(str(brief_id)),
            quote(str(project_id)),
            quote(str(metric_value_ids["overdue_receivable"])),
            quote("Lập phương án thu hồi công nợ quá hạn"),
            quote("Đề xuất danh sách khách hàng/case cần ưu tiên và kế hoạch theo dõi."),
            quote("demo-finance-owner"),
            quote("Finance"),
            quote("high"),
            quote("open"),
            quote("2026-12-05T17:00:00+07:00"),
            jsonb({"metric_code": "overdue_receivable", "synthetic": True}),
            quote("demo-chairman"),
            "NULL",
            "NULL",
        ]],
        "ON CONFLICT (id) DO NOTHING",
    )
    return definition_sql + "\n" + value_sql + "\n" + run_sql + "\n" + brief_sql + "\n" + actions


def public_chat_sql() -> str:
    project_id = stable_uuid("project:river-park")
    unit_id = stable_uuid("unit:A-1205")
    consent_id = stable_uuid("consent:payment-simulation:001")
    handoff_consent_id = stable_uuid("consent:sales-handoff:001")
    session_id = "re-demo-session-001"
    visitor_id = "re-demo-visitor-001"
    profile_id = "customer_demo_lead_001"
    lead_id = stable_uuid("lead:river-park:A-1205:001")
    handoff_item_id = stable_uuid("recommendation:human-handoff")
    decision_id = stable_uuid("recommendation-decision:handoff-001")

    grant = insert(
        "access_grants",
        (
            "id",
            "tenant_id",
            "principal_subject",
            "resource_type",
            "resource_id",
            "legal_entity_code",
            "project_id",
            "role",
            "permissions",
            "valid_from",
            "granted_by",
        ),
        [[
            quote(str(stable_uuid("grant:investment-analyst:project"))),
            quote(TENANT_ID),
            quote("demo-investment-analyst"),
            quote("real_estate_project"),
            quote(str(project_id)),
            quote(LEGAL_ENTITY_CODE),
            quote(str(project_id)),
            quote("investment_analyst"),
            text_array(["read", "write", "review"]),
            quote("2026-01-01T00:00:00+07:00"),
            quote("demo-chairman"),
        ]],
        "ON CONFLICT (id) DO NOTHING",
    )

    consent = insert(
        "persona_consents",
        CONSENT_COLUMNS,
        [[
            quote(str(consent_id)),
            quote(TENANT_ID),
            quote(visitor_id),
            quote(profile_id),
            quote("interaction"),
            quote("payment_simulation"),
            quote("Tư vấn và mô phỏng lịch thanh toán dự án demo"),
            quote("webchat"),
            quote("granted"),
            quote("demo-privacy-v1"),
            quote(AS_OF),
            quote("2026-12-05T07:30:00+07:00"),
            quote("demo-consent-click-001"),
        ], [
            quote(str(handoff_consent_id)),
            quote(TENANT_ID),
            quote(visitor_id),
            quote(profile_id),
            quote("interaction"),
            quote("sales_handoff"),
            quote("Kết nối chuyên viên tư vấn"),
            quote("webchat"),
            quote("granted"),
            quote("demo-privacy-v1"),
            quote(AS_OF),
            quote("2026-12-05T07:30:00+07:00"),
            quote("demo-handoff-consent-click-001"),
        ]],
        "ON CONFLICT (id) DO NOTHING",
    )

    context = insert(
        "persona_contexts",
        (
            "id",
            "tenant_id",
            "user_id",
            "touchpoint_id",
            "context_type",
            "value",
            "source",
            "consent_id",
            "valid_from",
            "valid_until",
        ),
        [[
            quote(str(stable_uuid("context:payment-input:001"))),
            quote(TENANT_ID),
            quote(visitor_id),
            "NULL",
            quote("budget"),
            jsonb({
                "budget_band": "4-6 tỷ VND",
                "simulation_result": {
                    "deposit": 255_000_000,
                    "contract_payment": 1_275_000_000,
                    "construction_payments": 1_020_000_000,
                    "handover_payment": 2_295_000_000,
                    "registration_payment": 255_000_000,
                },
                "disclaimer": "Mô phỏng demo, không phải thẩm định tín dụng.",
            }),
            quote("self_report"),
            quote(str(consent_id)),
            quote(AS_OF),
            quote("2026-12-05T07:30:00+07:00"),
        ]],
        "ON CONFLICT (id) DO NOTHING",
    )

    session = insert(
        "chat_sessions",
        (
            "tenant_id",
            "user_id",
            "chat_session_id",
            "cdp_profile_id",
            "persona_id",
            "channel",
            "title",
            "status",
            "metadata",
        ),
        [[
            quote(TENANT_ID),
            quote(visitor_id),
            quote(session_id),
            quote(profile_id),
            quote("real_estate_advisor"),
            quote("webchat"),
            quote("Tư vấn căn A-1205"),
            quote("active"),
            jsonb({
                "project_ids": [str(project_id)],
                "selected_unit_id": str(unit_id),
                "consent_ids": [str(consent_id)],
                "public_only": True,
                "synthetic": True,
            }),
        ]],
        "ON CONFLICT (tenant_id, user_id, chat_session_id) DO NOTHING",
    )

    messages = [
        (
            "user",
            "Dự án có căn 2 phòng ngủ nào khoảng 5 tỷ đồng không?",
            ["căn 2 phòng ngủ", "5 tỷ"],
            "product_catalog_chat",
            0.96,
        ),
        (
            "bot",
            "Căn A-1205 có diện tích thông thủy 74,5 m2, giá công bố demo "
            "5,1 tỷ VND và đang ở trạng thái còn hàng. Nguồn: hồ sơ dự án "
            "ENTERPRISE River Park, hiệu lực từ 01/01/2026. Giá cần được chuyên "
            "viên xác nhận tại thời điểm giao dịch.",
            ["căn A-1205", "giá công bố"],
            "product_catalog_chat",
            0.98,
        ),
    ]
    message_rows = []
    for index, (role, text, keywords, intent, confidence) in enumerate(messages, start=1):
        message_hash = hashlib.sha256(
            f"{TENANT_ID}:{visitor_id}:{session_id}:{index}:{text}".encode()
        ).hexdigest()
        message_rows.append([
            quote(TENANT_ID),
            quote(message_hash),
            quote(visitor_id),
            quote(session_id),
            quote(profile_id),
            quote("real_estate_advisor"),
            "NULL",
            quote("webchat"),
            quote("active"),
            quote(role),
            quote(text),
            text_array(keywords),
            jsonb({
                "project_id": str(project_id),
                "selected_unit_id": str(unit_id),
                "citations": [
                    str(stable_uuid("knowledge-chunk:DOC-PROJECT-OVERVIEW-2026-03"))
                ],
                "guardrail_result": "allowed",
                "model_provider": "demo",
                "model_name": "real-estate-advisor-demo",
                "prompt_version": "re-advisor-v1",
                "synthetic": True,
            }),
            quote(intent),
            str(confidence),
        ])
    message_sql = insert(
        "chat_messages",
        (
            "tenant_id",
            "message_hash",
            "user_id",
            "chat_session_id",
            "cdp_profile_id",
            "persona_id",
            "touchpoint_id",
            "channel",
            "status",
            "role",
            "message",
            "keywords",
            "metadata",
            "last_intent_label",
            "last_intent_confidence",
        ),
        message_rows,
        "ON CONFLICT (tenant_id, message_hash) DO NOTHING",
    )

    recommendation = insert(
        "recommendation_items",
        (
            "id",
            "tenant_id",
            "action_kind",
            "ref_table",
            "ref_id",
            "title",
            "target_dims",
            "required_consents",
            "preconditions",
            "is_active",
        ),
        [[
            quote(str(handoff_item_id)),
            quote(TENANT_ID),
            quote("human_handoff"),
            quote("real_estate_units"),
            quote(str(unit_id)),
            quote("Chuyển chuyên viên tư vấn căn A-1205"),
            text_array(["sales_handoff"]),
            jsonb([{
                "scope_type": "interaction",
                "scope_key": "sales_handoff",
                "purpose": "Kết nối chuyên viên tư vấn",
            }]),
            jsonb({
                "project_id": str(project_id),
                "unit_id": str(unit_id),
                "owner_team": "Khối Kinh doanh",
                "sla_minutes": 30,
            }),
            "TRUE",
        ]],
        "ON CONFLICT (id) DO NOTHING",
    )
    decision = insert(
        "recommendation_decisions",
        (
            "id",
            "tenant_id",
            "user_id",
            "touchpoint_id",
            "policy_version",
            "candidates",
            "chosen_item_id",
            "chosen_kind",
            "guardrail_result",
            "guardrail_detail",
            "proposed_at",
            "executed_at",
            "execution_check",
        ),
        [[
            quote(str(decision_id)),
            quote(TENANT_ID),
            quote(visitor_id),
            "NULL",
            quote("real-estate-handoff-v1"),
            jsonb([{"item_id": str(handoff_item_id), "eligible": True}]),
            quote(str(handoff_item_id)),
            quote("human_handoff"),
            quote("allowed"),
            jsonb({"consent_valid": True, "public_source_only": True}),
            quote(AS_OF),
            quote(AS_OF),
            jsonb({"consent_id": str(handoff_consent_id), "rechecked_at": AS_OF}),
        ]],
        "ON CONFLICT (id) DO NOTHING",
    )
    outcome = insert(
        "recommendation_outcomes",
        ("id", "tenant_id", "decision_id", "event_type", "occurred_at", "detail"),
        [[
            quote(str(stable_uuid("recommendation-outcome:handoff-001"))),
            quote(TENANT_ID),
            quote(str(decision_id)),
            quote("accepted"),
            quote(AS_OF),
            jsonb({"synthetic": True, "visitor_confirmed": True}),
        ]],
        "ON CONFLICT (id) DO NOTHING",
    )
    lead = insert(
        "sales_leads",
        (
            "id",
            "tenant_id",
            "cdp_profile_id",
            "visitor_id",
            "chat_session_id",
            "project_id",
            "unit_id",
            "source_channel",
            "source_campaign",
            "requirements",
            "budget_band",
            "preferred_contact_time",
            "status",
            "qualification_status",
            "assigned_owner_subject",
            "assigned_team",
            "consent_id",
            "duplicate_status",
            "first_response_at",
            "handoff_at",
            "accepted_at",
            "source_record_id",
            "created_at",
        ),
        [[
            quote(str(lead_id)),
            quote(TENANT_ID),
            quote(profile_id),
            quote(visitor_id),
            quote(session_id),
            quote(str(project_id)),
            quote(str(unit_id)),
            quote("webchat"),
            quote("demo_website_2026"),
            jsonb({
                "bedrooms": 2,
                "desired_budget_max": 5_500_000_000,
                "notes": "Chỉ lưu nhu cầu tổng hợp; không lưu thu nhập thô.",
                "synthetic": True,
            }),
            quote("4-6 tỷ VND"),
            quote("18:00-20:00"),
            quote("assigned"),
            quote("qualified"),
            quote("demo-sales-advisor"),
            quote("Khối Kinh doanh"),
            quote(str(handoff_consent_id)),
            quote("unique"),
            quote(AS_OF),
            quote(AS_OF),
            quote(AS_OF),
            quote("LEAD-WEB-DEMO-001"),
            quote("2026-12-04T07:05:00+07:00"),
        ]],
        "ON CONFLICT (id) DO NOTHING",
    )
    return (
        grant
        + "\n"
        + consent
        + "\n"
        + context
        + "\n"
        + session
        + "\n"
        + message_sql
        + "\n"
        + recommendation
        + "\n"
        + decision
        + "\n"
        + outcome
        + "\n"
        + lead
    )


def portfolio_sql() -> str:
    """Add linked, synthetic cases for comparing a portfolio in the demos."""
    locations = PORTFOLIO_PROJECT_LOCATIONS
    tables: dict[str, list[dict[str, Any]]] = {}

    def add(table: str, **fields: Any) -> None:
        tables.setdefault(table, []).append({"tenant_id": TENANT_ID, **fields})

    extra_metrics = [
        ("available_units", "Số căn đang mở bán", "inventory", "count", "higher"),
        ("reserved_units", "Số căn đã giữ chỗ", "inventory", "count", "higher"),
        ("sold_units", "Số căn đã bán", "sales", "count", "higher"),
        ("qualified_leads", "Số khách hàng tiềm năng đủ điều kiện", "sales", "count", "higher"),
        ("sales_response_minutes", "Thời gian phản hồi khách hàng", "sales", "minutes", "lower"),
    ]
    for code, name, category, unit, direction in extra_metrics:
        add(
            "business_metric_definitions", id=stable_uuid(f"metric:{code}"),
            metric_code=code, name=name, category=category, unit=unit,
            direction=direction, aggregation_rule={
                "grain": ["tenant", "legal_entity", "project", "period"],
                "timezone": TIMEZONE, "missing_is_zero": False, "aggregation": "latest",
            },
            freshness_sla_minutes=240,
            owner_unit="Business Director" if category == "inventory" else "Sales",
            source_systems=("crm_demo",), status="active", version=1,
        )


    for index, (name, district, city, lat, lon, description) in enumerate(locations, 1):
        key = f"{index:02d}"
        entity = f"ENT_RE_DEMO_{key}"
        project = stable_uuid(f"portfolio:project:{key}")
        unit = stable_uuid(f"portfolio:unit:{key}")
        opportunity = stable_uuid(f"portfolio:opportunity:{key}")
        investment_run = stable_uuid(f"portfolio:investment-run:{key}")
        report = stable_uuid(f"portfolio:report:{key}")
        brief_run = stable_uuid(f"portfolio:brief-run:{key}")
        brief = stable_uuid(f"portfolio:brief:{key}")
        metric = stable_uuid(f"portfolio:metric-value:{key}")
        progress_metric = stable_uuid(f"portfolio:progress:{key}")
        receivable_metric = stable_uuid(f"portfolio:receivable:{key}")
        source = stable_uuid(f"portfolio:source:{key}")
        chunk = stable_uuid(f"portfolio:chunk:{key}")
        visitor = f"portfolio-visitor-{key}"
        profile = f"portfolio-lead-{key}"
        session = f"portfolio-session-{key}"
        consent = stable_uuid(f"portfolio:consent:{key}")
        budget_consent = stable_uuid(f"portfolio:budget-consent:{key}")
        item = stable_uuid(f"portfolio:recommendation:{key}")
        decision = stable_uuid(f"portfolio:decision:{key}")
        price = (3_200 + 150 * index) * 1_000_000
        area = 60 + 2 * index
        bedrooms = 2 if index < 8 else 3
        land_area = 15_000 + 2_000 * index
        asking = (250 + 30 * index) * 1_000_000_000
        development = (650 + 45 * index) * 1_000_000_000
        exit_value = (1_150 + 85 * index) * 1_000_000_000
        total_cost = asking + development
        margin = exit_value - total_cost
        progress = 25 + index * 4
        progress_target = 45 + index * 2
        overdue = (2 + index) * 1_000_000_000
        overdue_target = 5_000_000_000
        project_name = f"ENTERPRISE {name}"
        unit_code = f"A-{index + 5:02d}01"
        subject = f"demo-portfolio-advisor-{key}"
        doc_code = f"DOC-PORTFOLIO-{key}"
        content = (
            f"{project_name} là dự án demo tại {district}, {city}, gồm {description}. "
            f"Căn {unit_code} có {bedrooms} phòng ngủ, diện tích thông thủy {area} m2 "
            f"và giá tham khảo {price:,} VND. Bảng hàng cập nhật ngày 04/12/2026; "
            "giá và trạng thái cần được chuyên viên xác nhận. Đây là dữ liệu tổng hợp, "
            "không phải chào bán thực tế."
        )
        checksum = hashlib.sha256(content.encode("utf-8")).hexdigest()
        project_status, approval_status = (
            ("selling", "approved"),
            ("selling", "approved"),
            ("planning", "pending_review"),
            ("under_review", "pending_review"),
            ("completed", "withdrawn"),
            ("selling", "suspended"),
            ("draft", "draft"),
        )[(index - 1) % 7]
        deal_status = (
            "new", "screening", "needs_input", "ready_for_review",
            "approved", "converted", "rejected", "archived",
        )[(index - 1) % 8]
        verification_status = (
            "unverified", "partially_verified", "verified",
            "conflicting", "stale",
        )[(index - 1) % 5]
        lead_status, qualification_status = (
            ("new", None),
            ("contacted", "nurture"),
            ("qualified", "qualified"),
            ("assigned", "qualified"),
            ("meeting", "qualified"),
            ("viewing", "sales_ready"),
            ("proposal", "sales_ready"),
            ("won", "converted"),
            ("lost", "disqualified"),
            ("closed", "unresponsive"),
        )[(index - 1) % 10]

        entity_status = ("active", "active", "inactive", "active", "merged", "archived")[
            (index - 1) % 6
        ]
        add("legal_entities", id=stable_uuid(f"portfolio:entity:{key}"),
            legal_entity_code=entity, legal_name=f"Công ty Cổ phần {project_name} Demo",
            trading_name=project_name, parent_legal_entity_code=PARENT_ENTITY_CODE,
            registration_number=None if index % 4 == 0 else f"DEMO-{3100000000 + index:010d}",
            tax_code=None if index % 5 == 0 else f"DEMO-{2100000000 + index:010d}",
            country="VN", timezone=TIMEZONE, default_currency="VND",
            status=entity_status,
            metadata={
                "synthetic": True,
                "scope": "project-company",
                "ownership_pct": 100,
                "business_role": "project_developer",
                "incorporated_year": 2018 + index % 7,
            })
        add("system_users", auth_provider="keycloak", external_subject=subject,
            employee_code=f"DEMO-SALES-{key}", legal_entity_code=entity,
            display_name=f"Chuyên viên kinh doanh demo {key}", creation_time=1700000000,
            role=600, status=200, user_email=f"sales-{key}@example.invalid",
            user_login=subject, access_profile_fields=("read", "handoff"),
            in_groups=("sales", "advisor"), business_unit="Khối Kinh doanh")
        add("customer_profile", cdp_profile_id=profile, profile_kind="lead",
            full_name=f"Khách hàng demo {key}", email=f"customer-{key}@example.invalid",
            country="VN", preferred_language="vi", data_classification="confidential",
            metadata={"synthetic": True, "acquisition_channel": "website"})
        add("real_estate_projects", id=project, project_code=f"DEMO-PORTFOLIO-{key}",
            legal_entity_code=entity, name=project_name, project_type="apartment",
            status=project_status, address=f"{district}, {city}", district=district, city=city,
            latitude=lat, longitude=lon, geom=("point", lon, lat), description=description,
            attributes={"synthetic": True, "handoff_year": 2028 + index % 3,
                        "public_notice": "Dữ liệu tổng hợp chỉ dành cho demo."},
            sales_approval_status=approval_status,
            published_at="2026-11-20T09:00:00+07:00"
            if approval_status == "approved" else None,
            source_system=SOURCE_SYSTEM, source_record_id=f"PROJECT-PORTFOLIO-{key}",
            source_updated_at=AS_OF)
        unit_status_mix = [
            "available", "available", "available", "available", "available",
            "available", "available", "available", "hold", "reserved",
            "reserved", "reserved", "booking", "contracted", "sold", "sold",
            "sold", "blocked", "withdrawn", "draft",
        ]
        # Keep the unit described by the public knowledge document last in the
        # insert batch, making it the canonical inventory row for that project.
        unit_positions = [
            *range(2, PORTFOLIO_UNITS_PER_PROJECT + 1),
            1,
        ]
        for unit_position in unit_positions:
            generated_unit_id = portfolio_unit_id(index, unit_position)
            generated_unit_code = portfolio_unit_code(index, unit_position)
            generated_status = (
                "available"
                if unit_position == 1
                else unit_status_mix[
                    (unit_position * 7 + index * 3) % len(unit_status_mix)
                ]
            )
            generated_type = portfolio_unit_type(index, unit_position)
            generated_bedrooms = (
                0 if generated_type == "shophouse"
                else 4 if generated_type in {"duplex", "penthouse"}
                else (1, 2, 2, 3)[(unit_position - 1) % 4]
            )
            generated_area = (
                36 + ((unit_position * 7 + index * 3) % 68)
                if generated_type == "apartment"
                else 92 + ((unit_position * 5) % 48)
            )
            generated_price = (
                price
                if unit_position == 1
                else round(
                    (
                        price
                        + (generated_area - area) * 58_000_000
                        + ((unit_position - 1) % 24) * 12_000_000
                    )
                    / 1_000_000
                ) * 1_000_000
            )
            generated_floor = 2 + ((unit_position - 1) % 24)
            add(
                "real_estate_units",
                id=generated_unit_id,
                project_id=project,
                unit_code=generated_unit_code,
                block_code=generated_unit_code[0],
                floor_number=generated_floor,
                unit_type=generated_type,
                bedroom_count=generated_bedrooms,
                bathroom_count=(
                    4 if generated_type in {"duplex", "penthouse"}
                    else 3 if generated_type == "shophouse"
                    else 1 + generated_bedrooms % 2
                ),
                net_area_m2=generated_area,
                gross_area_m2=generated_area + (7 if generated_type == "apartment" else 16),
                orientation=("Đông", "Nam", "Tây", "Bắc", "Đông Nam")[
                    (unit_position + index) % 5
                ],
                view_description=(
                    "Nội khu trung tâm"
                    if unit_position % 3
                    else description
                ),
                list_price=max(1_800_000_000, generated_price),
                currency="VND",
                price_version=1 + ((unit_position - 1) % 3),
                inventory_status=generated_status,
                status_as_of=f"2026-12-{1 + ((unit_position - 1) % 7):02d}T08:30:00+07:00",
                is_public=generated_status in {"available", "reserved", "sold"},
                attributes={
                    "synthetic": True,
                    "delivery_condition": (
                        "Hoàn thiện cơ bản"
                        if generated_type != "penthouse"
                        else "Hoàn thiện cao cấp"
                    ),
                    "sales_priority": (
                        "high"
                        if generated_status in {"blocked", "hold", "reserved"}
                        else "normal"
                    ),
                    "handoff_wave": 1 + ((unit_position - 1) % 4),
                    "stale_days": (
                        45 + ((unit_position * 11) % 180)
                        if generated_status in {"hold", "blocked", "withdrawn"}
                        else 0
                    ),
                },
                source_system=SOURCE_SYSTEM,
                source_record_id=f"UNIT-PORTFOLIO-{key}-{unit_position:03d}",
                source_updated_at=AS_OF,
            )
        add("investment_opportunities", id=opportunity, project_id=project,
            opportunity_code=f"LAND-DEMO-{key}",
            legal_entity_code=entity, name=f"Quỹ đất khảo sát {district} – demo {key}",
            address=f"{district}, {city}", latitude=lat, longitude=lon,
            geom=("point", lon, lat), land_area_m2=land_area, asking_price=asking,
            currency="VND", owner_subject="demo-investment-analyst", owner_unit="CEO / Executive",
            status=deal_status, verification_status=verification_status,
            source_system=SOURCE_SYSTEM, source_record_id=f"LAND-DEMO-{key}",
            attributes={"synthetic": True, "missing_information": [
                "Hồ sơ pháp lý đất", "Xác nhận quy hoạch", "Giao dịch so sánh có kiểm chứng"]})
        add("ai_work_runs", id=investment_run, work_type="investment_analysis",
            resource_type="investment_opportunity", resource_id=opportunity,
            external_run_id=f"portfolio-investment-{key}", requested_by="demo-investment-analyst",
            idempotency_key=f"portfolio-investment:{key}:v1",
            input_snapshot_hash=hashlib.sha256(f"investment:{key}".encode()).hexdigest(),
            model_provider="demo", model_name="investment-demo-model", status="ready_for_review",
            progress=100, started_at="2026-12-04T07:00:00+07:00", completed_at=AS_OF)
        scenario = stable_uuid(f"portfolio:scenario:{key}")
        add("investment_scenarios", id=scenario, opportunity_id=opportunity,
            scenario_code=("base", "licensing_delay", "premium_exit")[(index - 1) % 3],
            version=1,
            calculation_version=(
                "financial-engine-demo-v1",
                "financial-engine-demo-v2",
                "financial-engine-demo-legacy",
            )[(index - 1) % 3],
            assumptions={"asking_price": asking, "development_cost": development,
                         "exit_value": exit_value, "holding_years": 5},
            results={"estimated_total_cost": total_cost, "estimated_nominal_margin": margin,
                     "estimated_margin_pct": round(margin / total_cost * 100, 2),
                     "warning": "Chưa tính chi phí vốn; không phải định giá."},
            currency="VND",
            status=("draft", "review", "approved", "rejected", "superseded")[(index - 1) % 5],
            calculated_at=AS_OF,
            created_by="demo-investment-analyst")
        add("investment_reports", id=report, opportunity_id=opportunity, version=1,
            analysis_run_id=investment_run, status="ready_for_review",
            title=f"Tóm tắt đầu tư – quỹ đất {district} demo {key}",
            content={"summary": "Đề xuất tiếp tục thẩm định, chưa đủ căn cứ phê duyệt.",
                     "scenario_ids": [str(scenario)],
                     "missing_information": ["Pháp lý đất", "Quy hoạch", "Giao dịch so sánh"],
                     "disclaimer": "Giả định demo; không phải kết luận pháp lý hay định giá."},
            source_snapshot={"opportunity_version": 1, "scenario_versions": ["base-v1"]},
            quality_summary={"coverage": "partial", "legal_confirmed": False},
            generated_at=AS_OF, submitted_by="demo-investment-analyst", submitted_at=AS_OF)
        add("domain_audit_events", id=stable_uuid(f"portfolio:audit:{key}"),
            actor_subject="demo-investment-analyst", action="investment_report.submitted",
            entity_type="investment_report", entity_id=report, work_run_id=investment_run,
            request_id=f"portfolio-investment-request-{key}", detail={"synthetic": True})
        add("knowledge_sources", id=source, user_id="demo-knowledge-admin",
            source_type="knowledge_base_article", name=f"Hồ sơ giới thiệu {project_name}",
            summary=content_summary(content),
            code_name=doc_code, uri=f"demo://real-estate/{doc_code}", status="active",
            public_slug=f"public-project-{key.lower()}",
            qr_enabled=True,
            qr_label=f"Tài liệu dự án {project_name}",
            visibility_scope="public", approval_status="approved", owner_unit="Business Director",
            content_version=1, chunk_count=1,
            effective_from="2026-01-01T00:00:00+07:00",
            effective_until="2027-12-31T23:59:59+07:00", approved_by="demo-reviewer",
            approved_at=AS_OF, source_record_id=doc_code,
            legal_entity_code=entity, project_id=project, checksum_sha256=checksum,
            metadata={"synthetic": True, "language": "vi",
                      "embedding_status": "pending_semantic"})
        add("knowledge_chunks", id=chunk, source_id=source, content=content,
            embedding=("embedding", f"portfolio-knowledge-{key}"), chunk_sequence=0,
            retrievable=True,
            metadata={"project_id": str(project), "document_id": str(source),
                      "visibility_scope": "public", "approval_status": "approved",
                      "source_url": f"demo://real-estate/{doc_code}", "synthetic": True,
                      "embedding_seed": "deterministic"})
        quality_status = (
            "fresh", "stale", "partial", "conflict", "failed", "fresh"
        )[(index - 1) % 6]
        data_status = (
            "final", "provisional", "forecast", "missing", "restated"
        )[(index - 1) % 5]
        add("business_metric_values", id=metric, metric_definition_id=stable_uuid("metric:available_units"),
            period_type="day", period_start="2026-12-04", period_end="2026-12-04",
            legal_entity_code=entity, project_id=project,
            value=None if data_status == "missing" else 1, target_value=1,
            previous_value=index % 3, unit="count", currency=None,
            data_status=data_status, quality_status=quality_status, as_of=AS_OF,
            source_system="crm_demo", source_record_id=f"INVENTORY-PORTFOLIO-{key}",
            source_updated_at=AS_OF, snapshot_version=1,
            lineage={"synthetic": True, "scope": "demo inventory only", "timezone": TIMEZONE})
        for value_id, code, value, target, unit_name, source_system, status in (
            (progress_metric, "project_progress", progress, progress_target,
             "percent", "project_control_demo",
             ("final", "provisional", "forecast", "restated")[(index - 1) % 4]),
            (receivable_metric, "overdue_receivable", overdue, overdue_target,
             "VND", "accounting_demo",
             ("provisional", "final", "restated", "forecast")[(index - 1) % 4]),
        ):
            add("business_metric_values", id=value_id,
                metric_definition_id=stable_uuid(f"metric:{code}"), period_type="day",
                period_start="2026-12-04", period_end="2026-12-04",
                legal_entity_code=entity, project_id=project, value=value,
                target_value=target, unit=unit_name, currency="VND" if unit_name == "VND" else None,
                previous_value=value * (0.88 if index % 2 else 1.04),
                data_status=status, quality_status=quality_status, as_of=AS_OF,
                source_system=source_system, source_record_id=f"{code.upper()}-PORTFOLIO-{key}",
                source_updated_at=AS_OF, snapshot_version=1,
                lineage={"synthetic": True, "timezone": TIMEZONE, "source_batch": "DEMO-20261204-AM"})
        add("ai_work_runs", id=brief_run, work_type="executive_brief",
            resource_type="executive_brief", resource_id=brief,
            external_run_id=f"portfolio-brief-{key}", requested_by="demo-chairman",
            idempotency_key=f"portfolio-brief:{key}:v1",
            input_snapshot_hash=hashlib.sha256(f"brief:{key}".encode()).hexdigest(),
            model_provider="demo", model_name="executive-demo-model", status="completed",
            progress=100, started_at="2026-12-04T07:20:00+07:00", completed_at=AS_OF)
        add("executive_briefs", id=brief, brief_date="2026-12-04", audience_role="chairman",
            legal_entity_code=entity, project_id=project, version=1, status="published",
            title=f"Bản tin điều hành – {project_name}",
            content={"headline": f"Tiến độ {progress}% so với kế hoạch {progress_target}%; "
                                 f"công nợ quá hạn {overdue // 1_000_000_000} tỷ VND.",
                     "material_changes": [
                         {"title": "Tiến độ dự án", "value": progress, "target": progress_target,
                          "variance": progress - progress_target, "metric_id": str(progress_metric)},
                         {"title": "Công nợ quá hạn (tạm tính)", "value": overdue,
                          "target": overdue_target, "variance": overdue - overdue_target,
                          "metric_id": str(receivable_metric)}],
                     "risks": (["Tiến độ thấp hơn kế hoạch."] if progress < progress_target else [])
                              + (["Công nợ quá hạn vượt ngưỡng."] if overdue > overdue_target else [])
                              + ["Chưa có dữ liệu tiền đã thu."],
                     "decisions_required": ["Rà soát tiến độ và kế hoạch thu hồi công nợ."],
                     "source_disclosure": "Dữ liệu tổng hợp demo."},
            source_snapshot={"as_of": AS_OF,
                             "metric_value_ids": [str(metric), str(progress_metric), str(receivable_metric)],
                             "missing_metrics": ["cash_collected"]},
            quality_summary={"fresh_metrics": 3, "missing_metrics": 1},
            generated_by_run_id=brief_run, generated_at=AS_OF,
            reviewed_by="demo-chairman", reviewed_at=AS_OF)
        add("management_actions", id=stable_uuid(f"portfolio:action:{key}"),
            brief_id=brief, project_id=project, metric_value_id=receivable_metric,
            title=f"Rà soát công nợ quá hạn {project_name}",
            description="Đối chiếu số tạm tính và lập kế hoạch theo dõi các khoản đến hạn.",
            owner_subject="demo-finance-owner", owner_unit="Finance",
            priority="high" if overdue > overdue_target else "medium", status="open",
            due_at="2026-12-05T17:00:00+07:00",
            source_ref={"metric_code": "overdue_receivable", "synthetic": True},
            created_by="demo-chairman")
        add("access_grants", id=stable_uuid(f"portfolio:grant:{key}"),
            principal_subject=subject, resource_type="real_estate_project", resource_id=project,
            legal_entity_code=entity, project_id=project, role="sales_advisor",
            permissions=("read", "handoff"), valid_from="2026-01-01T00:00:00+07:00",
            granted_by="demo-chairman")
        add("persona_consents", id=consent, user_id=visitor, cdp_profile_id=profile,
            scope_type="interaction", scope_key="sales_handoff",
            purpose="Kết nối chuyên viên tư vấn", channel="webchat", status="granted",
            notice_version="demo-privacy-v1", effective_at=AS_OF,
            expires_at="2026-12-05T07:30:00+07:00", evidence_ref=f"demo-consent-{key}")
        add("persona_consents", id=budget_consent, user_id=visitor, cdp_profile_id=profile,
            scope_type="interaction", scope_key="budget",
            purpose="Lưu ngân sách tự khai để tư vấn", channel="webchat", status="granted",
            notice_version="demo-privacy-v1", effective_at=AS_OF,
            expires_at="2026-12-05T07:30:00+07:00", evidence_ref=f"demo-budget-consent-{key}")
        add("persona_contexts", id=stable_uuid(f"portfolio:context:{key}"), user_id=visitor,
            context_type="budget", value={"budget_max_vnd": price, "synthetic": True},
            source="self_report", consent_id=budget_consent, valid_from=AS_OF,
            valid_until="2026-12-05T07:30:00+07:00")
        add("chat_sessions", user_id=visitor, chat_session_id=session, cdp_profile_id=profile,
            persona_id="real_estate_advisor", channel="webchat",
            title=f"Tư vấn {project_name}", status="active",
            metadata={"project_ids": [str(project)], "selected_unit_id": str(unit),
                      "consent_ids": [str(consent)], "public_only": True, "synthetic": True})
        for role, message in (
            ("user", f"Tôi muốn tìm căn {bedrooms} phòng ngủ tại {district}, giá khoảng {price:,} VND."),
            ("bot", f"Căn {unit_code} tại {project_name} có {bedrooms} phòng ngủ, "
                    f"{area} m2 và giá tham khảo {price:,} VND. "
                    "Giá và tình trạng cần chuyên viên xác nhận; đây là dữ liệu demo."),
        ):
            add("chat_messages", message_hash=hashlib.sha256(
                f"{TENANT_ID}:{visitor}:{session}:{role}:{message}".encode()).hexdigest(),
                user_id=visitor, chat_session_id=session, cdp_profile_id=profile,
                persona_id="real_estate_advisor", channel="webchat", status="active",
                role=role, message=message, keywords=("căn hộ", district),
                metadata={"project_id": str(project), "selected_unit_id": str(unit),
                          "citations": [str(chunk)] if role == "bot" else [],
                          "synthetic": True}, last_intent_label="product_catalog_chat",
                last_intent_confidence=0.95)
        add("recommendation_items", id=item, action_kind="human_handoff",
            ref_table="real_estate_units", ref_id=unit, title=f"Tư vấn căn {unit_code}",
            target_dims=("sales_handoff",), required_consents=[{
                "scope_type": "interaction", "scope_key": "sales_handoff",
                "purpose": "Kết nối chuyên viên tư vấn"}],
            preconditions={"project_id": str(project), "unit_id": str(unit),
                           "owner_team": "Khối Kinh doanh", "sla_minutes": 30}, is_active=True)
        add("recommendation_decisions", id=decision, user_id=visitor,
            policy_version="real-estate-handoff-v1",
            candidates=[{"item_id": str(item), "eligible": True}], chosen_item_id=item,
            chosen_kind="human_handoff", guardrail_result="allowed",
            guardrail_detail={"consent_valid": True, "public_source_only": True},
            proposed_at=AS_OF, executed_at=AS_OF,
            execution_check={"consent_id": str(consent), "rechecked_at": AS_OF})
        add("recommendation_outcomes", id=stable_uuid(f"portfolio:outcome:{key}"),
            decision_id=decision, event_type="accepted", occurred_at=AS_OF,
            detail={"synthetic": True, "visitor_confirmed": True})
        add("sales_leads", id=stable_uuid(f"portfolio:lead:{key}"), cdp_profile_id=profile,
            visitor_id=visitor, chat_session_id=session, project_id=project, unit_id=unit,
            source_channel="webchat", source_campaign="demo_website_2026",
            requirements={"bedrooms": bedrooms, "desired_budget_max": price, "synthetic": True},
            budget_band=f"{price:,} VND", preferred_contact_time="18:00-20:00",
            status=lead_status, qualification_status=qualification_status,
            assigned_owner_subject=subject if lead_status not in {"new", "lost"} else None,
            assigned_team="Khối Kinh doanh" if lead_status != "new" else None,
            consent_id=consent,
            duplicate_status=("unique", "unique", "possible_duplicate")[(index - 1) % 3],
            first_response_at=(
                f"2026-12-04T07:{5 + ((index * 7) % 50):02d}:00+07:00"
                if lead_status != "new" else None
            ),
            handoff_at=AS_OF if lead_status in {"assigned", "meeting", "viewing", "proposal", "won", "closed"} else None,
            accepted_at=AS_OF if lead_status in {"won", "closed"} else None,
            closed_at=AS_OF if lead_status in {"won", "lost", "closed"} else None,
            close_reason=(
                "Đã chuyển đổi sau buổi xem dự án" if lead_status == "won"
                else "Ngân sách không phù hợp" if lead_status == "lost"
                else "Không phản hồi trong 14 ngày" if lead_status == "closed"
                else None
            ),
            source_record_id=f"LEAD-PORTFOLIO-{key}",
            created_at="2026-12-04T07:00:00+07:00")

    def sql_value(value: Any) -> str:
        if isinstance(value, (dict, list)):
            return jsonb(value)
        if isinstance(value, tuple):
            if value[0] == "point":
                return point(value[1], value[2])
            if value[0] == "embedding":
                return f"seed_vec768({quote(value[1])})"
            return text_array(value)
        return nullable(value)

    for table, rows in tables.items():
        if any(row.keys() != rows[0].keys() for row in rows):
            raise ValueError(f"Inconsistent seed columns for {table}")

    statements = "\n".join(
        insert(table, tuple(rows[0]), [
            [sql_value(row[column]) for column in rows[0]] for row in rows
        ], "ON CONFLICT DO NOTHING")
        for table, rows in tables.items()
    )
    return statements + "\n" + _knowledge_chunk_count_update_sql()



def customer_project_profiles_sql() -> str:
    """Seed diverse Faker personas linked to real projects, units and leads."""
    rng = random.Random(20261207)
    Faker.seed(20261207)
    fake = Faker(["vi_VN", "en_US"])
    fake.seed_instance(20261207)
    kinds = (
        ["lead"] * 55
        + ["customer"] * 30
        + ["partner"] * 6
        + ["employee"] * 5
        + ["anonymous"] * 4
    )
    statuses = ["active"] * 86 + ["inactive"] * 8 + ["archived"] * 4 + ["blocked"] * 2
    projects = [{
        "id": stable_uuid("project:river-park"),
        "code": "HCM_TP_RIVER_01",
        "name": "Khu đô thị ENTERPRISE River Park",
        "district": "Bình Chánh",
        "city": "TP. Hồ Chí Minh",
        "property_type": "mixed_use",
        "portfolio_index": 0,
        "units": [
            (stable_uuid(f"unit:{code}"), code, bedrooms, unit_type)
            for code, unit_type, bedrooms in (
                ("A-1205", "apartment", 2),
                ("A-1808", "apartment", 3),
                ("S-003", "shophouse", 0),
                ("A-0902", "apartment", 2),
                ("A-1501", "apartment", 3),
            )
        ],
    }]
    projects.extend({
        "id": stable_uuid(f"portfolio:project:{index:02d}"),
        "code": f"DEMO-PORTFOLIO-{index:02d}",
        "name": f"ENTERPRISE {name}",
        "district": district,
        "city": city,
        "property_type": "apartment",
        "portfolio_index": index,
        "units": [
            (
                portfolio_unit_id(index, position),
                portfolio_unit_code(index, position),
                (
                    0
                    if portfolio_unit_type(index, position) == "shophouse"
                    else 4
                    if portfolio_unit_type(index, position) in {"duplex", "penthouse"}
                    else (1, 2, 2, 3)[(position - 1) % 4]
                ),
                portfolio_unit_type(index, position),
            )
            for position in range(1, PORTFOLIO_UNITS_PER_PROJECT + 1)
        ],
    } for index, (name, district, city, *_rest) in enumerate(
        PORTFOLIO_PROJECT_LOCATIONS, 1
    ))

    rows: list[list[str]] = []
    consent_rows: list[list[str]] = []
    lead_rows: list[list[str]] = []
    for index in range(1, 1001):
        project = projects[(index - 1) % len(projects)]
        unit_id, unit_code, unit_bedrooms, unit_type = project["units"][
            (index * 7 + len(project["units"])) % len(project["units"])
        ]
        profile_kind = rng.choice(kinds)
        profile_status = rng.choice(statuses)
        person_region = rng.choice(list(PROFILE_REGIONS))
        person_city = rng.choice(PROFILE_REGIONS[person_region])
        min_age, max_age = rng.choice(PROFILE_AGE_GROUPS)
        person = {
            "full_name": fake.name(),
            "email": fake.email(),
            "phone": fake.phone_number(),
            "gender": rng.choice(PROFILE_GENDERS),
            "age": rng.randint(min_age, max_age),
            "region": person_region,
            "city": person_city,
            "occupation": rng.choice(PROFILE_OCCUPATIONS),
            "income_level": rng.choice(PROFILE_INCOME_LEVELS),
        }
        bedrooms = unit_bedrooms if unit_bedrooms else rng.choice([1, 2, 3, 4])
        budget_min = rng.randint(25, 80) * 100_000_000
        budget_max = budget_min + rng.randint(8, 35) * 100_000_000
        acquisition = rng.choice(
            ["website", "social_media", "landing_page", "paid_ads", "remarketing"]
            if profile_kind == "lead"
            else ["website", "showroom", "sales_referral", "event", "partner_channel"]
        )
        is_anonymous = profile_kind == "anonymous"
        profile_id = f"real-estate-profile-{index:04d}"
        if profile_kind == "customer":
            transaction = {
                "transaction_code": f"TXN-RE-{index:06d}",
                "type": rng.choice(["booking_deposit", "sales_contract", "completed_purchase"]),
                "status": rng.choice(["completed", "completed", "completed", "signed"]),
                "amount_vnd": rng.randint(4, 40) * 100_000_000,
                "transaction_date": f"2026-{rng.randint(1, 10):02d}-{rng.randint(1, 28):02d}",
                "unit_id": str(unit_id),
                "unit_code": unit_code,
            }
            relationship = {
                "lifecycle": "customer",
                "has_transaction": True,
                "transaction": transaction,
                "lead_stage": "converted",
                "converted_at": transaction["transaction_date"],
            }
        elif profile_kind == "lead":
            relationship = {
                "lifecycle": "lead",
                "has_transaction": False,
                "lead_stage": rng.choice(["new", "contacted", "qualified", "site_visit", "negotiating"]),
                "lead_score": rng.randint(25, 95),
                "source_campaign": rng.choice([
                    "meta_lead_ads_2026",
                    "google_search_2026",
                    "landing_page_2026",
                    "remarketing_2026",
                ]),
            }
        elif profile_kind == "partner":
            relationship = {
                "lifecycle": "partner",
                "has_transaction": False,
                "partner_type": rng.choice(["broker", "bank", "construction", "consulting"]),
                "collaboration_status": rng.choice(["active", "watchlist", "renewal"]),
                "referred_leads": rng.randint(0, 18),
                "partner_company": fake.company(),
            }
        elif profile_kind == "employee":
            relationship = {
                "lifecycle": "employee",
                "has_transaction": False,
                "employee_role": rng.choice([
                    "Sales", "Sales", "Sales",
                    "Finance", "Legal & Compliance",
                    "Business Director", "IT & Security",
                ]),
                "employee_code": f"DEMO-EMP-{index:04d}",
                "sales_team": (
                    f"Sales {project['district']}"
                    if project["portfolio_index"]
                    else "Sales TP. Hồ Chí Minh"
                ),
                "employment_status": "active" if profile_status == "active" else profile_status,
            }
        else:
            relationship = {
                "lifecycle": "anonymous",
                "has_transaction": False,
                "visitor_segment": rng.choice(["first_visit", "returning", "campaign", "retargeting"]),
                "identified": False,
            }
        rows.append([
            quote(TENANT_ID),
            quote(profile_id),
            quote(profile_kind),
            quote(profile_status),
            "NULL" if is_anonymous else quote(str(person["full_name"])),
            (
                "NULL"
                if is_anonymous
                else quote(
                    f"{re.sub(r'[^a-z0-9]+', '.', str(person['email']).split('@')[0].lower()).strip('.')}"
                    f".{index:04d}@example.invalid"
                )
            ),
            "NULL" if is_anonymous else quote(str(person["phone"])),
            quote("VN"),
            "NULL" if is_anonymous else str(person["age"]),
            "NULL" if is_anonymous else quote(str(person["gender"])),
            quote("vi" if rng.random() < 0.86 else "en"),
            quote(f"2026-12-{rng.randint(1, 7):02d}T{rng.randint(8, 18):02d}:30:00+07:00"),
            quote("internal" if profile_kind in {"anonymous", "partner"} else "confidential"),
            jsonb({
                "synthetic": True,
                "project_id": str(project["id"]),
                "project_code": project["code"],
                "project_name": project["name"],
                "project_city": project["city"],
                "project_district": project["district"],
                "property_type": project["property_type"],
                "unit_id": str(unit_id),
                "unit_code": unit_code,
                "unit_type": unit_type,
                "unit_bedrooms": unit_bedrooms,
                "preferred_bedrooms": bedrooms,
                "budget_min_vnd": budget_min,
                "budget_max_vnd": budget_max,
                "purchase_purpose": rng.choice([
                    "primary_residence", "investment", "upgrade",
                    "second_home",
                ]),
                "acquisition_channel": acquisition,
                "person_region": person["region"],
                "person_city": person["city"],
                "occupation": person["occupation"],
                "income_level": person["income_level"],
                **relationship,
            }),
            f"seed_vec768('customer-project-profile:{index:04d}')",
        ])

        if profile_kind in {"lead", "customer"}:
            consent_id = stable_uuid(f"profile-sales-consent:{index:04d}")
            profile_user_id = synthetic_profile_user_id(profile_id)
            consent_rows.append([
                quote(str(consent_id)),
                quote(TENANT_ID),
                quote(profile_user_id),
                quote(profile_id),
                quote("interaction"),
                quote("sales_handoff"),
                quote("Kết nối chuyên viên tư vấn"),
                quote(
                    "crm_import"
                    if profile_kind == "customer"
                    else "webchat"
                ),
                quote("granted"),
                quote("demo-privacy-v1"),
                quote("2026-12-01T08:00:00+07:00"),
                quote("2027-12-01T08:00:00+07:00"),
                quote(f"demo-profile-consent-{index:04d}"),
            ])
            lead_status = (
                "won"
                if profile_kind == "customer"
                else {
                    "new": "new",
                    "contacted": "contacted",
                    "qualified": "qualified",
                    "site_visit": "viewing",
                    "negotiating": "proposal",
                }[str(relationship["lead_stage"])]
            )
            first_response_at = (
                f"2026-12-{1 + index % 7:02d}T"
                f"{8 + index % 10:02d}:{15 + index % 40:02d}:00+07:00"
                if lead_status != "new"
                else None
            )
            assigned = lead_status != "new"
            won = lead_status == "won"
            lead_rows.append([
                quote(str(stable_uuid(f"profile-sales-lead:{index:04d}"))),
                quote(TENANT_ID),
                quote(profile_id),
                "NULL",
                "NULL",
                quote(str(project["id"])),
                quote(str(unit_id)),
                quote(
                    "partner_referral"
                    if acquisition == "partner_channel"
                    else "crm_import"
                    if profile_kind == "customer"
                    else "webchat"
                ),
                quote(
                    str(relationship.get("source_campaign", "customer_care_2026"))
                ),
                jsonb({
                    "bedrooms": bedrooms,
                    "unit_type": unit_type,
                    "desired_budget_min": budget_min,
                    "desired_budget_max": budget_max,
                    "project_code": project["code"],
                    "unit_code": unit_code,
                    "synthetic": True,
                }),
                quote(f"{budget_min // 100_000_000 / 10:g}-{budget_max // 100_000_000 / 10:g} tỷ VND"),
                quote(rng.choice(["08:00-12:00", "13:00-17:00", "18:00-20:00"])),
                quote(lead_status),
                quote("converted" if won else "qualified" if lead_status in {"qualified", "viewing", "proposal"} else "nurture"),
                quote(
                    "demo-sales-advisor"
                    if not project["portfolio_index"]
                    else f"demo-portfolio-advisor-{project['portfolio_index']:02d}"
                ) if assigned else "NULL",
                quote("Sales") if assigned else "NULL",
                quote(str(consent_id)),
                quote("unique"),
                "NULL",
                quote(first_response_at) if first_response_at else "NULL",
                (
                    quote(first_response_at)
                    if first_response_at and lead_status in {"viewing", "proposal", "won"}
                    else "NULL"
                ),
                quote(first_response_at) if won and first_response_at else "NULL",
                quote(first_response_at) if won and first_response_at else "NULL",
                quote("Đã hoàn tất giao dịch demo") if won else "NULL",
                quote(f"PROFILE-LEAD-{index:04d}"),
                quote("2026-12-01T08:00:00+07:00"),
            ])

    profiles_sql = insert(
        "customer_profile",
        CUSTOMER_PROFILE_COLUMNS,
        rows,
        "ON CONFLICT (tenant_id, cdp_profile_id) DO NOTHING",
    )
    sales_leads_sql = insert(
        "sales_leads",
        (
            "id", "tenant_id", "cdp_profile_id", "visitor_id", "chat_session_id",
            "project_id", "unit_id", "source_channel", "source_campaign",
            "requirements", "budget_band", "preferred_contact_time", "status",
            "qualification_status", "assigned_owner_subject", "assigned_team",
            "consent_id", "duplicate_status", "duplicate_group_id",
            "first_response_at", "handoff_at", "accepted_at", "closed_at",
            "close_reason", "source_record_id", "created_at",
        ),
        lead_rows,
        "ON CONFLICT (id) DO NOTHING",
    )
    consents_sql = insert(
        "persona_consents",
        CONSENT_COLUMNS,
        consent_rows,
        "ON CONFLICT (id) DO NOTHING",
    )
    return profiles_sql + "\n" + consents_sql + "\n" + sales_leads_sql


SURVEY_SEED_DIR = Path(__file__).with_name("surveys")


def _load_seed_survey(filename: str) -> tuple[str, dict[str, Any]]:
    path = SURVEY_SEED_DIR / filename
    if not path.is_file():
        raise FileNotFoundError(f"Missing seeded survey definition: {path}")
    markdown = path.read_text(encoding="utf-8")
    try:
        schema = parse_survey_markdown(markdown)
    except SurveyParseError as error:
        raise ValueError(
            f"Invalid seeded survey Markdown '{path.name}': {error}"
        ) from error
    return markdown, schema


def customer_surveys_sql() -> str:
    """Seed survey lifecycle from canonical Markdown files."""
    survey_specs = [
        {
            "key": "ai-housing-needs",
            "code": "AI_HOUSING_NEEDS_2026",
            "name": "KHẢO SÁT NHU CẦU AI TRONG LĨNH VỰC NHÀ Ở",
            "description": "Khảo sát nhu cầu ứng dụng AI trong tìm kiếm, mua bán, cho thuê và định giá nhà ở tại Việt Nam.",
            "type": "customer",
            "status": "published",
            "markdown_file": "ai-housing-needs.md",
            "answers": {
                "A1": ["Căn hộ chung cư", "Nhà phố / Nhà riêng"],
                "A2": "Mua để ở",
                "B1": ["Tìm kiếm nhà theo vị trí và ngân sách", "Tư vấn mua / thuê nhà", "So sánh giá nhà trong khu vực"],
                "B2": ["Website", "Zalo"],
                "C1": "3–5 tỷ VNĐ",
                "respondent_name": "Khách khảo sát demo",
                "respondent_email": "survey@example.invalid",
                "respondent_phone": "0900000000",
            },
            "responses": 48,
        },
        {
            "key": "viewing-feedback",
            "code": "VIEWING_FEEDBACK_2026",
            "name": "Phản hồi sau tham quan dự án",
            "description": "Đánh giá trải nghiệm tham quan và mức độ quan tâm sau sự kiện.",
            "type": "feedback",
            "status": "published",
            "markdown_file": "viewing-feedback.md",
            "answers": {
                "visit_rating": "4/5",
                "next_action": "Gặp tư vấn",
                "improvement_note": "Cần cung cấp thêm thông tin pháp lý",
            },
            "responses": 31,
        },
        {
            "key": "partner-pulse",
            "code": "PARTNER_PULSE_Q4",
            "name": "Khảo sát đối tác kinh doanh quý 4",
            "description": "Đo mức sẵn sàng phối hợp của kênh đối tác.",
            "type": "business",
            "status": "archived",
            "markdown_file": "partner-pulse.md",
            "answers": {
                "lead_quality": "Tốt",
                "collaboration_score": "Cao",
            },
            "responses": 12,
        },
        {
            "key": "employee-service",
            "code": "EMPLOYEE_SERVICE_DRAFT",
            "name": "Khảo sát chất lượng dịch vụ nội bộ",
            "description": "Bản nháp dành cho đội vận hành và QC dữ liệu.",
            "type": "assessment",
            "status": "draft",
            "markdown_file": "employee-service.md",
            "answers": {},
            "responses": 0,
        },
    ]
    survey_rows: list[list[str]] = []
    version_rows: list[list[str]] = []
    response_rows: list[list[str]] = []
    survey_consent_rows: list[list[str]] = []
    survey_lead_rows: list[list[str]] = []
    for survey_index, spec in enumerate(survey_specs, start=1):
        survey_id = stable_uuid(f"survey:{spec['key']}")
        version_id = stable_uuid(f"survey-version:{spec['key']}:1")
        version_status = "draft" if spec["status"] == "draft" else "published"
        published_at = (
            "NULL"
            if version_status == "draft"
            else quote(f"2026-11-{10 + survey_index:02d}T09:00:00+07:00")
        )
        survey_rows.append([
            quote(str(survey_id)),
            quote(TENANT_ID),
            quote(str(spec["code"])),
            quote(str(spec["name"])),
            quote(str(spec["description"])),
            quote(str(spec["type"])),
            quote(str(spec["code"]).lower()),
            "TRUE",
            quote(str(spec["name"])),
            quote(str(spec["status"])),
            "1",
            quote(str(version_id)) if version_status == "draft" else "NULL",
            quote("demo-survey-owner"),
            quote("demo-survey-owner"),
            quote("2026-11-01T08:00:00+07:00"),
            quote(AS_OF),
        ])
        markdown, schema = _load_seed_survey(spec["markdown_file"])
        question_ids = {
            question["id"]
            for section in schema["sections"]
            for question in section["questions"]
        }
        version_rows.append([
            quote(str(version_id)),
            quote(TENANT_ID),
            quote(str(survey_id)),
            "1",
            quote(version_status),
            quote(markdown),
            jsonb(schema),
            published_at,
            quote("demo-survey-owner"),
            quote("2026-11-01T08:00:00+07:00"),
        ])
        for response_index in range(1, int(spec["responses"]) + 1):
            response_status = (
                "submitted", "submitted", "submitted",
                "in_progress", "submitted", "abandoned",
            )[(response_index - 1) % 6]
            profile_number = ((survey_index - 1) * 20 + response_index) % 1000 + 1
            profile_id = f"real-estate-profile-{profile_number:04d}"
            answers: dict[str, Any] = {}
            if response_status == "submitted":
                answers = dict(spec["answers"])
                answers = {key: value for key, value in answers.items() if key in question_ids}
                if response_index % 11 == 0:
                    answers = {}
            response_code = f"SUR-{survey_index:02d}-{response_index:03d}"
            response_id = stable_uuid(f"survey-response:{spec['key']}:{response_index:03d}")
            submitted_at = (
                quote(f"2026-11-{15 + survey_index:02d}T{8 + response_index % 10:02d}:30:00+07:00")
                if response_status == "submitted"
                else "NULL"
            )
            response_rows.append([
                quote(str(response_id)),
                quote(TENANT_ID),
                quote(str(survey_id)),
                quote(str(version_id)),
                quote(response_code),
                quote(profile_id),
                quote(f"Khách khảo sát {survey_index}-{response_index}"),
                quote(f"survey-{survey_index}-{response_index}@example.invalid"),
                quote(f"098{survey_index}{response_index:06d}"),
                jsonb(answers),
                quote(response_status),
                quote(f"2026-11-{14 + survey_index:02d}T08:00:00+07:00"),
                submitted_at,
                quote("web_survey"),
                jsonb({
                    "synthetic": True,
                    "language": "vi",
                    "channel": "qr" if response_index % 3 == 0 else "web",
                }),
                quote(f"2026-11-{14 + survey_index:02d}T08:00:00+07:00"),
                submitted_at if response_status == "submitted" else quote(AS_OF),
            ])
            if response_status == "submitted" and response_index % 7 == 0:
                lead_status = ("new", "contacted", "qualified", "assigned")[
                    (response_index // 7 - 1) % 4
                ]
                consent_id = stable_uuid(
                    f"survey-lead-consent:{spec['key']}:{response_index:03d}"
                )
                profile_user_id = synthetic_profile_user_id(profile_id)
                survey_consent_rows.append([
                    quote(str(consent_id)),
                    quote(TENANT_ID),
                    quote(profile_user_id),
                    quote(profile_id),
                    quote("interaction"),
                    quote("sales_handoff"),
                    quote("Kết nối chuyên viên tư vấn"),
                    quote("web_survey"),
                    quote("granted"),
                    quote("demo-privacy-v1"),
                    submitted_at,
                    quote("2027-11-15T08:00:00+07:00"),
                    quote(f"demo-{response_code.lower()}-consent"),
                ])
                survey_lead_rows.append([
                    quote(str(stable_uuid(f"survey-lead:{spec['key']}:{response_index:03d}"))),
                    quote(TENANT_ID),
                    quote(profile_id),
                    "NULL",
                    "NULL",
                    "NULL",
                    "NULL",
                    quote("survey"),
                    quote(str(spec["code"])),
                    jsonb({"survey_response_code": response_code, "synthetic": True}),
                    quote("Chưa xác định"),
                    "NULL",
                    quote(lead_status),
                    quote("survey_qualified")
                    if lead_status == "qualified"
                    else "NULL",
                    "NULL",
                    quote("Sales"),
                    quote(str(consent_id)),
                    quote("unchecked"),
                    "NULL",
                    "NULL",
                    "NULL",
                    "NULL",
                    "NULL",
                    quote(response_code),
                    quote("2026-11-15T08:00:00+07:00"),
                ])

    surveys = insert(
        "customer_surveys",
        (
            "id", "tenant_id", "code", "name", "description", "survey_type",
            "public_slug", "qr_enabled", "qr_label", "status",
            "current_version", "draft_version_id", "created_by",
            "updated_by", "created_at", "updated_at",
        ),
        survey_rows,
        "ON CONFLICT (tenant_id, code) DO NOTHING",
    )
    versions = insert(
        "customer_survey_versions",
        (
            "id", "tenant_id", "survey_id", "version", "status",
            "markdown_content", "schema_json", "published_at", "created_by",
            "created_at",
        ),
        version_rows,
        "ON CONFLICT (tenant_id, survey_id, version) DO NOTHING",
    )
    responses = insert(
        "customer_survey_responses",
        (
            "id", "tenant_id", "survey_id", "survey_version_id", "response_code",
            "customer_profile_id", "respondent_name", "respondent_email",
            "respondent_phone", "answers_jsonb", "status", "started_at",
            "submitted_at", "source", "metadata_jsonb", "created_at", "updated_at",
        ),
        response_rows,
        "ON CONFLICT (tenant_id, response_code) DO NOTHING",
    )
    survey_leads = insert(
        "sales_leads",
        SALES_LEAD_COLUMNS,
        survey_lead_rows,
        "ON CONFLICT (id) DO NOTHING",
    )
    survey_consents = insert(
        "persona_consents",
        CONSENT_COLUMNS,
        survey_consent_rows,
        "ON CONFLICT (id) DO NOTHING",
    )
    return (
        surveys
        + "\n"
        + versions
        + "\n"
        + responses
        + "\n"
        + survey_consents
        + "\n"
        + survey_leads
    )


def validation_sql() -> str:
    tenant = quote(TENANT_ID)
    return f"""
DO $$
DECLARE
    public_project_count INTEGER;
    public_unit_count INTEGER;
    public_knowledge_count INTEGER;
    internal_opportunity_count INTEGER;
    unit_count INTEGER;
    project_profile_count INTEGER;
    invalid_project_profile_count INTEGER;
    invalid_project_unit_profile_count INTEGER;
    linked_profile_lead_count INTEGER;
    invalid_persona_consent_count INTEGER;
    invalid_sales_lead_source_count INTEGER;
    table_name TEXT;
    row_count INTEGER;
BEGIN
    SET LOCAL app.tenant_id = {tenant};

    SELECT count(*) INTO public_project_count
    FROM public_real_estate_projects
    WHERE tenant_id = {tenant};

    SELECT count(*) INTO public_unit_count
    FROM public_real_estate_units
    WHERE tenant_id = {tenant};

    SELECT count(*) INTO public_knowledge_count
    FROM public_project_knowledge
    WHERE tenant_id = {tenant};

    SELECT count(*) INTO internal_opportunity_count
    FROM investment_opportunities
    WHERE tenant_id = {tenant};
    SELECT count(*) INTO unit_count
    FROM real_estate_units
    WHERE tenant_id = {tenant};
    SELECT count(*) INTO project_profile_count
    FROM customer_profile
    WHERE tenant_id = {tenant}
      AND cdp_profile_id LIKE 'real-estate-profile-%';
    SELECT count(*) INTO invalid_project_profile_count
    FROM customer_profile AS profile
    WHERE profile.tenant_id = {tenant}
      AND profile.cdp_profile_id LIKE 'real-estate-profile-%'
      AND NOT EXISTS (
          SELECT 1
          FROM real_estate_projects AS project
          WHERE project.tenant_id = profile.tenant_id
            AND project.id::text = profile.metadata ->> 'project_id'
            AND project.project_code = profile.metadata ->> 'project_code'
            AND project.name = profile.metadata ->> 'project_name'
            AND project.city = profile.metadata ->> 'project_city'
      );
    SELECT count(*) INTO invalid_project_unit_profile_count
    FROM customer_profile AS profile
    WHERE profile.tenant_id = {tenant}
      AND profile.cdp_profile_id LIKE 'real-estate-profile-%'
      AND NOT EXISTS (
          SELECT 1
          FROM real_estate_units AS unit
          JOIN real_estate_projects AS project
            ON project.tenant_id = unit.tenant_id
           AND project.id = unit.project_id
          WHERE unit.tenant_id = profile.tenant_id
            AND unit.id::text = profile.metadata ->> 'unit_id'
            AND unit.unit_code = profile.metadata ->> 'unit_code'
            AND project.id::text = profile.metadata ->> 'project_id'
      );
    SELECT count(DISTINCT cdp_profile_id) INTO linked_profile_lead_count
    FROM sales_leads
    WHERE tenant_id = {tenant}
      AND cdp_profile_id LIKE 'real-estate-profile-%'
      AND project_id IS NOT NULL
      AND unit_id IS NOT NULL;
    SELECT count(*) INTO invalid_persona_consent_count
    FROM persona_consents
    WHERE tenant_id = {tenant}
      AND (user_id IS NULL OR BTRIM(user_id) = '');
    SELECT count(*) INTO invalid_sales_lead_source_count
    FROM sales_leads
    WHERE tenant_id = {tenant}
      AND (
          (visitor_id IS NULL) <> (chat_session_id IS NULL)
      );

    IF public_project_count < 1 THEN
        RAISE EXCEPTION 'Real-estate seed has no approved public project.';
    END IF;
    IF public_unit_count < 2 THEN
        RAISE EXCEPTION 'Real-estate seed has fewer than two public units.';
    END IF;
    IF public_knowledge_count < 2 THEN
        RAISE EXCEPTION 'Real-estate seed has fewer than two public knowledge chunks.';
    END IF;
    IF internal_opportunity_count < 1 THEN
        RAISE EXCEPTION 'Real-estate seed has no protected investment opportunity.';
    END IF;
    IF project_profile_count <> 1000 THEN
        RAISE EXCEPTION 'Real-estate seed expected 1000 project profiles, found %.',
            project_profile_count;
    END IF;
    IF EXISTS (
        SELECT 1
        FROM customer_profile
        WHERE tenant_id = {tenant}
          AND cdp_profile_id LIKE 'real-estate-profile-%'
          AND (
              (profile_kind = 'customer'
               AND metadata ->> 'has_transaction' IS DISTINCT FROM 'true')
              OR (profile_kind = 'lead'
                  AND metadata ->> 'has_transaction' IS DISTINCT FROM 'false')
          )
    ) THEN
        RAISE EXCEPTION 'Project profile transaction classification is inconsistent.';
    END IF;
    IF invalid_project_profile_count <> 0 THEN
        RAISE EXCEPTION 'Real-estate seed has % profiles with invalid project links.',
            invalid_project_profile_count;
    END IF;
    IF invalid_project_unit_profile_count <> 0 THEN
        RAISE EXCEPTION
            'Real-estate seed has % profiles with invalid project/unit links.',
            invalid_project_unit_profile_count;
    END IF;
    IF linked_profile_lead_count < 700 THEN
        RAISE EXCEPTION
            'Real-estate seed expected at least 700 project/unit-linked leads, found %.',
            linked_profile_lead_count;
    END IF;
    IF invalid_persona_consent_count <> 0 THEN
        RAISE EXCEPTION
            'Real-estate seed has % persona consents without a user_id.',
            invalid_persona_consent_count;
    END IF;
    IF invalid_sales_lead_source_count <> 0 THEN
        RAISE EXCEPTION
            'Real-estate seed has % sales leads with mismatched visitor/session IDs.',
            invalid_sales_lead_source_count;
    END IF;
    IF (SELECT count(DISTINCT profile_kind) FROM customer_profile WHERE tenant_id = {tenant}) < 5 THEN
        RAISE EXCEPTION 'Real-estate seed must cover all five profile kinds.';
    END IF;
    IF (SELECT count(DISTINCT status) FROM legal_entities WHERE tenant_id = {tenant}) < 3 THEN
        RAISE EXCEPTION 'Real-estate seed must cover active and inactive legal-entity states.';
    END IF;
    IF (SELECT count(DISTINCT status) FROM real_estate_projects WHERE tenant_id = {tenant}) < 4
       OR (SELECT count(DISTINCT sales_approval_status) FROM real_estate_projects WHERE tenant_id = {tenant}) < 3 THEN
        RAISE EXCEPTION 'Real-estate seed project lifecycle or approval coverage is incomplete.';
    END IF;
    IF (SELECT count(DISTINCT inventory_status) FROM real_estate_units WHERE tenant_id = {tenant}) < 7 THEN
        RAISE EXCEPTION 'Real-estate seed unit inventory coverage is incomplete.';
    END IF;
    IF unit_count <= 1000 THEN
        RAISE EXCEPTION 'Real-estate seed expected more than 1000 units, found %.',
            unit_count;
    END IF;
    IF EXISTS (
        SELECT 1
        FROM real_estate_projects AS project
        LEFT JOIN real_estate_units AS unit
          ON unit.tenant_id = project.tenant_id
         AND unit.project_id = project.id
         AND project.project_code LIKE 'DEMO-PORTFOLIO-%'
        WHERE project.tenant_id = {tenant}
          AND project.project_code LIKE 'DEMO-PORTFOLIO-%'
        GROUP BY project.id
        HAVING count(unit.id) < {PORTFOLIO_UNITS_PER_PROJECT}
    ) THEN
        RAISE EXCEPTION
            'Each portfolio project must have at least % seeded units.',
            {PORTFOLIO_UNITS_PER_PROJECT};
    END IF;
    IF (SELECT count(DISTINCT status) FROM investment_opportunities WHERE tenant_id = {tenant}) < 6
       OR (SELECT count(DISTINCT verification_status) FROM investment_opportunities WHERE tenant_id = {tenant}) < 4 THEN
        RAISE EXCEPTION 'Real-estate seed investment pipeline or verification coverage is incomplete.';
    END IF;
    IF (SELECT count(DISTINCT status) FROM investment_scenarios WHERE tenant_id = {tenant}) < 4 THEN
        RAISE EXCEPTION 'Real-estate seed investment scenario coverage is incomplete.';
    END IF;
    IF (SELECT count(DISTINCT quality_status) FROM business_metric_values WHERE tenant_id = {tenant}) < 4
       OR (SELECT count(DISTINCT data_status) FROM business_metric_values WHERE tenant_id = {tenant}) < 4 THEN
        RAISE EXCEPTION 'Real-estate seed KPI quality coverage is incomplete.';
    END IF;
    IF (SELECT count(DISTINCT status) FROM sales_leads WHERE tenant_id = {tenant}) < 8 THEN
        RAISE EXCEPTION 'Real-estate seed sales funnel coverage is incomplete.';
    END IF;
    IF (SELECT count(*) FROM customer_surveys WHERE tenant_id = {tenant}) < 4 THEN
        RAISE EXCEPTION 'Real-estate seed requires published, archived, and draft surveys.';
    END IF;
    IF (SELECT count(*) FROM customer_survey_versions WHERE tenant_id = {tenant}) < 4 THEN
        RAISE EXCEPTION 'Real-estate seed requires at least one version per survey.';
    END IF;
    IF (SELECT count(DISTINCT status) FROM customer_survey_responses WHERE tenant_id = {tenant}) < 3 THEN
        RAISE EXCEPTION 'Real-estate seed survey response coverage is incomplete.';
    END IF;
    IF (
        SELECT 1
        FROM customer_survey_responses
        WHERE tenant_id = {tenant}
          AND status = 'submitted'
          AND answers_jsonb <> '{{}}'::jsonb
        LIMIT 1
    ) IS NULL THEN
        RAISE EXCEPTION 'Real-estate seed has no submitted survey responses with answers.';
    END IF;

    FOREACH table_name IN ARRAY ARRAY[
        'legal_entities', 'system_users', 'customer_profile', 'real_estate_projects',
        'real_estate_units', 'investment_opportunities', 'ai_work_runs',
        'investment_scenarios', 'investment_reports', 'domain_audit_events',
        'knowledge_sources', 'knowledge_chunks', 'business_metric_definitions',
        'business_metric_values', 'executive_briefs', 'management_actions',
        'access_grants', 'persona_consents', 'persona_contexts', 'chat_sessions',
        'chat_messages', 'recommendation_items', 'recommendation_decisions',
        'recommendation_outcomes', 'sales_leads',
        'customer_survey_responses'
    ] LOOP
        EXECUTE format('SELECT count(*) FROM %I WHERE tenant_id = $1', table_name)
            INTO row_count USING {tenant};
        IF row_count < 11 THEN
            RAISE EXCEPTION 'Real-estate seed table % has only % rows; at least 11 required.',
                table_name, row_count;
        END IF;
    END LOOP;
END
$$;
"""


def render_sql(ai_client: Any | None = None) -> str:
    body = f"""-- Real-estate demo seed generated by data_seeding/gen_real_estate.py.
-- All people, projects, organizations, numbers, and transactions are synthetic.
-- Tenant: {TENANT_ID}
-- Do not use this dataset as a real offer, valuation, credit assessment, or legal record.

BEGIN;

{SEED_VECTOR_FUNCTION_SQL}

SET LOCAL app.tenant_id = {quote(TENANT_ID)};
"""
    body += section("1. Legal entities", legal_entities_sql())
    body += section("2. Authorized staff and synthetic customer profiles", users_and_profiles_sql())
    body += section("3. Public project catalog and unit inventory", project_and_units_sql())
    body += section("3.1 Approved role-group resource scopes", role_access_grants_sql())
    body += section("4. Demo 1 – investment opportunity and report", investment_sql())
    body += section(
        "5. Knowledge/evidence for Demo 1 and Demo 3",
        knowledge_sql(ai_client),
    )
    body += section("6. Demo 2 – metric snapshots, morning brief and action", executive_sql())
    body += section("7. Demo 3 – anonymous chat, consent and sales handoff", public_chat_sql())
    body += section("8. Additional connected portfolio cases", portfolio_sql())
    body += section("9. Project-linked customer profiles", customer_project_profiles_sql())
    body += section("10. Survey lifecycle and response analytics", customer_surveys_sql())
    body += section("10.1 Canonical user-role assignments", role_assignments_sql())
    body += section("11. Seed completeness checks", validation_sql())
    body += "\nDROP FUNCTION seed_vec768(TEXT);\nCOMMIT;\n"
    return body


def main(argv: Sequence[str] | None = None) -> int:
    arguments = list(sys.argv[1:] if argv is None else argv)
    ai_knowledge = False
    if "--ai-knowledge" in arguments:
        ai_knowledge = True
        arguments.remove("--ai-knowledge")
    if len(arguments) > 1:
        print(
            "Usage: env/bin/python data_seeding/gen_real_estate.py "
            "[--ai-knowledge] [output.sql]",
            file=sys.stderr,
        )
        return 2
    output_path = Path(arguments[0]) if arguments else DEFAULT_OUTPUT
    ai_client = None
    if ai_knowledge:
        from leoai.ai.client import AIClient

        ai_client = AIClient()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(render_sql(ai_client), encoding="utf-8")
    print(
        f"Generated {output_path} for tenant '{TENANT_ID}' "
        f"({output_path.stat().st_size:,} bytes)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
