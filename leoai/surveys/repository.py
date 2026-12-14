from contextlib import asynccontextmanager
from datetime import datetime, timedelta
import json
from typing import Any, AsyncGenerator, Callable, Mapping
from uuid import UUID

from sqlalchemy import and_, func, insert, or_, select, text, update
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from uuid6 import uuid7

from leoai.surveys.models import (
    customer_survey_responses,
    customer_survey_versions,
    customer_surveys,
)
from leoai.enterprise.models import domain_audit_events
from leoai.enterprise.repository import async_database_url
from leoai.infrastructure.database import DATABASE_URL


class SurveyUnitOfWork:
    def __init__(self, session: AsyncSession, tenant_id: str):
        self.session = session
        self.tenant_id = tenant_id


class SurveyRepository:
    def __init__(
        self,
        engine: AsyncEngine | None = None,
        session_factory: Callable[[], Any] | None = None,
    ):
        if engine is not None and session_factory is not None:
            raise ValueError("Provide either engine or session_factory, not both.")
        if session_factory is None:
            self.engine = engine or create_async_engine(
                async_database_url(DATABASE_URL), pool_pre_ping=True
            )
            session_factory = async_sessionmaker(
                self.engine, expire_on_commit=False
            )
        self.session_factory = session_factory

    @asynccontextmanager
    async def transaction(
        self, tenant_id: str
    ) -> AsyncGenerator[SurveyUnitOfWork, None]:
        async with self.session_factory() as session:
            async with session.begin():
                await session.execute(
                    select(func.set_config("app.tenant_id", tenant_id, True))
                )
                yield SurveyUnitOfWork(session, tenant_id)

    async def list_surveys(
        self,
        tenant_id: str,
        *,
        page: int,
        page_size: int,
        search: str | None = None,
        status: str | None = None,
        survey_type: str | None = None,
    ) -> tuple[list[dict[str, Any]], int]:
        conditions = [customer_surveys.c.tenant_id == tenant_id]
        if search:
            term = f"%{search.strip()}%"
            conditions.append(
                or_(
                    customer_surveys.c.name.ilike(term),
                    customer_surveys.c.code.ilike(term),
                    customer_surveys.c.description.ilike(term),
                )
            )
        if status:
            conditions.append(customer_surveys.c.status == status)
        if survey_type:
            conditions.append(customer_surveys.c.survey_type == survey_type)

        response_stats = (
            select(
                customer_survey_responses.c.survey_id.label("survey_id"),
                func.count().label("response_count"),
                func.count()
                .filter(customer_survey_responses.c.status == "submitted")
                .label("submitted_count"),
                (
                    func.count().filter(
                        customer_survey_responses.c.status == "submitted"
                    )
                    * 100.0
                    / func.nullif(func.count(), 0)
                )
                .label("completion_rate"),
            )
            .where(customer_survey_responses.c.tenant_id == tenant_id)
            .group_by(customer_survey_responses.c.survey_id)
            .subquery()
        )
        statement = (
            select(
                customer_surveys,
                customer_surveys.c.draft_version_id.is_not(None).label(
                    "has_draft"
                ),
                func.coalesce(response_stats.c.response_count, 0).label(
                    "response_count"
                ),
                func.coalesce(response_stats.c.submitted_count, 0).label(
                    "submitted_count"
                ),
                response_stats.c.completion_rate,
            )
            .select_from(
                customer_surveys.outerjoin(
                    response_stats,
                    response_stats.c.survey_id == customer_surveys.c.id,
                )
            )
            .where(*conditions)
        )
        async with self.transaction(tenant_id) as unit:
            total = int(
                (
                    await unit.session.execute(
                        select(func.count()).select_from(customer_surveys).where(
                            *conditions
                        )
                    )
                ).scalar_one()
            )
            result = await unit.session.execute(
                statement.order_by(customer_surveys.c.updated_at.desc())
                .offset((page - 1) * page_size)
                .limit(page_size)
            )
            rows = [dict(row) for row in result.mappings()]
        return rows, total

    async def survey_overview(self, tenant_id: str) -> dict[str, Any]:
        async with self.transaction(tenant_id) as unit:
            survey_count = int(
                (
                    await unit.session.execute(
                        select(func.count()).select_from(customer_surveys).where(
                            customer_surveys.c.tenant_id == tenant_id
                        )
                    )
                ).scalar_one()
            )
            result = await unit.session.execute(
                select(
                    func.count().label("total_responses"),
                    func.count()
                    .filter(customer_survey_responses.c.status == "submitted")
                    .label("submitted_responses"),
                    func.avg(
                        func.extract(
                            "epoch",
                            customer_survey_responses.c.submitted_at
                            - customer_survey_responses.c.started_at,
                        )
                    )
                    .filter(
                        customer_survey_responses.c.status == "submitted"
                    )
                    .label("average_completion_seconds"),
                ).where(customer_survey_responses.c.tenant_id == tenant_id)
            )
            values = dict(result.mappings().one())
        total = int(values["total_responses"] or 0)
        submitted = int(values["submitted_responses"] or 0)
        return {
            "total_surveys": survey_count,
            "total_responses": submitted,
            "total_sessions": total,
            "completion_rate": (
                submitted / total * 100 if total else None
            ),
            "average_completion_seconds": (
                float(values["average_completion_seconds"])
                if values["average_completion_seconds"] is not None
                else None
            ),
        }

    async def get_survey(
        self, tenant_id: str, survey_id: UUID
    ) -> dict[str, Any] | None:
        async with self.transaction(tenant_id) as unit:
            result = await unit.session.execute(
                select(customer_surveys).where(
                    customer_surveys.c.tenant_id == tenant_id,
                    customer_surveys.c.id == survey_id,
                )
            )
            survey = result.mappings().one_or_none()
            if survey is None:
                return None
            survey_data = dict(survey)
            target_version_id = survey_data["draft_version_id"]
            if target_version_id is None and survey_data["current_version"] > 0:
                version_result = await unit.session.execute(
                    select(customer_survey_versions.c.id).where(
                        customer_survey_versions.c.tenant_id == tenant_id,
                        customer_survey_versions.c.survey_id == survey_id,
                        customer_survey_versions.c.version
                        == survey_data["current_version"],
                    )
                )
                target_version_id = version_result.scalar_one_or_none()
            version_result = await unit.session.execute(
                select(customer_survey_versions).where(
                    customer_survey_versions.c.tenant_id == tenant_id,
                    customer_survey_versions.c.survey_id == survey_id,
                    customer_survey_versions.c.id == target_version_id,
                )
            )
            version = version_result.mappings().one_or_none()
            versions_result = await unit.session.execute(
                select(
                    customer_survey_versions.c.id,
                    customer_survey_versions.c.version,
                    customer_survey_versions.c.status,
                    customer_survey_versions.c.published_at,
                    customer_survey_versions.c.created_at,
                )
                .where(
                    customer_survey_versions.c.tenant_id == tenant_id,
                    customer_survey_versions.c.survey_id == survey_id,
                )
                .order_by(customer_survey_versions.c.version.desc())
            )
            survey_data["versions"] = [
                dict(row) for row in versions_result.mappings()
            ]
            if version is not None:
                survey_data["draft_version"] = (
                    version["version"]
                    if version["status"] == "draft"
                    else None
                )
                survey_data["markdown_content"] = version["markdown_content"]
                survey_data["schema_json"] = version["schema_json"]
            else:
                survey_data["draft_version"] = None
                survey_data["markdown_content"] = ""
                survey_data["schema_json"] = {
                    "title": "",
                    "description": "",
                    "sections": [],
                }
            return survey_data

    async def create_survey(
        self,
        tenant_id: str,
        payload: Mapping[str, Any],
        schema: Mapping[str, Any],
        subject: str,
    ) -> UUID:
        survey_id = uuid7()
        version_id = uuid7()
        now = datetime.now().astimezone()
        async with self.transaction(tenant_id) as unit:
            await unit.session.execute(
                insert(customer_surveys).values(
                    id=survey_id,
                    tenant_id=tenant_id,
                    code=payload["code"],
                    name=payload["name"],
                    description=payload.get("description"),
                    survey_type=payload["survey_type"],
                    public_slug=payload.get("public_slug") or payload["code"],
                    qr_enabled=payload.get("qr_enabled", True),
                    qr_label=payload.get("qr_label"),
                    status="draft",
                    current_version=0,
                    draft_version_id=version_id,
                    created_by=subject,
                    updated_by=subject,
                    created_at=now,
                    updated_at=now,
                )
            )
            await unit.session.execute(
                insert(customer_survey_versions).values(
                    id=version_id,
                    tenant_id=tenant_id,
                    survey_id=survey_id,
                    version=1,
                    status="draft",
                    markdown_content=payload["markdown_content"],
                    schema_json=dict(schema),
                    created_by=subject,
                    created_at=now,
                )
            )
            await self._audit(
                unit,
                subject,
                "customer_survey.created",
                survey_id,
                {"code": payload["code"], "version": 1},
            )
        return survey_id

    async def save_draft(
        self,
        tenant_id: str,
        survey_id: UUID,
        payload: Mapping[str, Any],
        markdown_content: str,
        schema: Mapping[str, Any],
        subject: str,
    ) -> dict[str, Any] | None:
        now = datetime.now().astimezone()
        async with self.transaction(tenant_id) as unit:
            result = await unit.session.execute(
                select(customer_surveys)
                .where(
                    customer_surveys.c.tenant_id == tenant_id,
                    customer_surveys.c.id == survey_id,
                )
                .with_for_update()
            )
            survey = result.mappings().one_or_none()
            if survey is None:
                return None
            draft_id = survey["draft_version_id"]
            version = None
            if draft_id is not None:
                version_result = await unit.session.execute(
                    select(customer_survey_versions).where(
                        customer_survey_versions.c.tenant_id == tenant_id,
                        customer_survey_versions.c.id == draft_id,
                        customer_survey_versions.c.status == "draft",
                    )
                )
                version = version_result.mappings().one_or_none()
            if version is None:
                draft_id = uuid7()
                version_result = await unit.session.execute(
                    select(
                        func.max(customer_survey_versions.c.version).label(
                            "latest_version"
                        )
                    ).where(
                        customer_survey_versions.c.tenant_id == tenant_id,
                        customer_survey_versions.c.survey_id == survey_id,
                    )
                )
                version_number = int(
                    version_result.scalar_one_or_none() or 0
                ) + 1
                await unit.session.execute(
                    insert(customer_survey_versions).values(
                        id=draft_id,
                        tenant_id=tenant_id,
                        survey_id=survey_id,
                        version=version_number,
                        status="draft",
                        markdown_content=markdown_content,
                        schema_json=dict(schema),
                        created_by=subject,
                        created_at=now,
                    )
                )
            else:
                version_number = int(version["version"])
                await unit.session.execute(
                    update(customer_survey_versions)
                    .where(
                        customer_survey_versions.c.tenant_id == tenant_id,
                        customer_survey_versions.c.id == draft_id,
                        customer_survey_versions.c.status == "draft",
                    )
                    .values(
                        markdown_content=markdown_content,
                        schema_json=dict(schema),
                    )
                )
            master_values: dict[str, Any] = {
                "draft_version_id": draft_id,
                "updated_by": subject,
                "updated_at": now,
            }
            for field in (
                "name",
                "description",
                "survey_type",
                "public_slug",
                "qr_enabled",
                "qr_label",
            ):
                if field in payload:
                    master_values[field] = payload[field]
            await unit.session.execute(
                update(customer_surveys)
                .where(
                    customer_surveys.c.tenant_id == tenant_id,
                    customer_surveys.c.id == survey_id,
                )
                .values(**master_values)
            )
            await self._audit(
                unit,
                subject,
                "customer_survey.draft_saved",
                survey_id,
                {"version": version_number},
            )
        return await self.get_survey(tenant_id, survey_id)

    async def publish_survey(
        self, tenant_id: str, survey_id: UUID, subject: str
    ) -> dict[str, Any] | None:
        now = datetime.now().astimezone()
        async with self.transaction(tenant_id) as unit:
            result = await unit.session.execute(
                select(customer_surveys)
                .where(
                    customer_surveys.c.tenant_id == tenant_id,
                    customer_surveys.c.id == survey_id,
                )
                .with_for_update()
            )
            survey = result.mappings().one_or_none()
            if survey is None or survey["draft_version_id"] is None:
                return None
            draft_id = survey["draft_version_id"]
            version_result = await unit.session.execute(
                select(customer_survey_versions)
                .where(
                    customer_survey_versions.c.tenant_id == tenant_id,
                    customer_survey_versions.c.survey_id == survey_id,
                    customer_survey_versions.c.id == draft_id,
                    customer_survey_versions.c.status == "draft",
                )
                .with_for_update()
            )
            version = version_result.mappings().one_or_none()
            if version is None:
                return None
            await unit.session.execute(
                update(customer_survey_versions)
                .where(
                    customer_survey_versions.c.tenant_id == tenant_id,
                    customer_survey_versions.c.id == draft_id,
                )
                .values(status="published", published_at=now)
            )
            await unit.session.execute(
                update(customer_surveys)
                .where(
                    customer_surveys.c.tenant_id == tenant_id,
                    customer_surveys.c.id == survey_id,
                )
                .values(
                    status="published",
                    current_version=version["version"],
                    draft_version_id=None,
                    updated_by=subject,
                    updated_at=now,
                )
            )
            await self._audit(
                unit,
                subject,
                "customer_survey.published",
                survey_id,
                {"version": version["version"]},
            )
        return await self.get_survey(tenant_id, survey_id)

    async def archive_survey(
        self, tenant_id: str, survey_id: UUID, subject: str
    ) -> dict[str, Any] | None:
        async with self.transaction(tenant_id) as unit:
            result = await unit.session.execute(
                update(customer_surveys)
                .where(
                    customer_surveys.c.tenant_id == tenant_id,
                    customer_surveys.c.id == survey_id,
                )
                .values(
                    status="archived",
                    updated_by=subject,
                    updated_at=datetime.now().astimezone(),
                )
                .returning(customer_surveys.c.id)
            )
            if result.scalar_one_or_none() is None:
                return None
            await self._audit(
                unit,
                subject,
                "customer_survey.archived",
                survey_id,
                {},
            )
        return await self.get_survey(tenant_id, survey_id)

    async def delete_draft(
        self, tenant_id: str, survey_id: UUID, subject: str
    ) -> bool:
        async with self.transaction(tenant_id) as unit:
            survey_result = await unit.session.execute(
                select(customer_surveys.c.current_version).where(
                    customer_surveys.c.tenant_id == tenant_id,
                    customer_surveys.c.id == survey_id,
                    customer_surveys.c.status == "draft",
                )
            )
            current_version = survey_result.scalar_one_or_none()
            if current_version != 0:
                return False
            await unit.session.execute(
                update(customer_surveys)
                .where(
                    customer_surveys.c.tenant_id == tenant_id,
                    customer_surveys.c.id == survey_id,
                )
                .values(draft_version_id=None)
            )
            result = await unit.session.execute(
                customer_surveys.delete().where(
                    customer_surveys.c.tenant_id == tenant_id,
                    customer_surveys.c.id == survey_id,
                )
            )
            if result.rowcount != 1:
                return False
            await self._audit(
                unit,
                subject,
                "customer_survey.deleted",
                survey_id,
                {},
            )
        return True

    async def get_markdown_version(
        self, tenant_id: str, survey_id: UUID, version: int | None = None
    ) -> dict[str, Any] | None:
        async with self.transaction(tenant_id) as unit:
            statement = select(customer_survey_versions).where(
                customer_survey_versions.c.tenant_id == tenant_id,
                customer_survey_versions.c.survey_id == survey_id,
            )
            if version is None:
                statement = statement.where(
                    or_(
                        customer_survey_versions.c.status == "draft",
                        customer_survey_versions.c.version
                        == select(customer_surveys.c.current_version)
                        .where(
                            customer_surveys.c.tenant_id == tenant_id,
                            customer_surveys.c.id == survey_id,
                        )
                        .scalar_subquery(),
                    )
                ).order_by(
                    (customer_survey_versions.c.status == "draft").desc(),
                    customer_survey_versions.c.version.desc(),
                )
            else:
                statement = statement.where(
                    customer_survey_versions.c.version == version
                )
            row = (
                await unit.session.execute(statement.limit(1))
            ).mappings().one_or_none()
        return dict(row) if row else None

    async def get_public_survey(
        self, tenant_id: str, code: str
    ) -> dict[str, Any] | None:
        async with self.transaction(tenant_id) as unit:
            result = await unit.session.execute(
                select(
                    customer_surveys.c.id,
                    customer_surveys.c.code,
                    customer_surveys.c.name,
                    customer_surveys.c.description,
                    customer_surveys.c.survey_type,
                    customer_surveys.c.public_slug,
                    customer_surveys.c.qr_enabled,
                    customer_surveys.c.qr_label,
                    customer_survey_versions.c.id.label("version_id"),
                    customer_survey_versions.c.version,
                    customer_survey_versions.c.schema_json,
                )
                .join(
                    customer_survey_versions,
                    and_(
                        customer_survey_versions.c.tenant_id
                        == customer_surveys.c.tenant_id,
                        customer_survey_versions.c.survey_id
                        == customer_surveys.c.id,
                        customer_survey_versions.c.version
                        == customer_surveys.c.current_version,
                        customer_survey_versions.c.status == "published",
                    ),
                )
                .where(
                    customer_surveys.c.tenant_id == tenant_id,
                    or_(
                        customer_surveys.c.public_slug == code,
                        customer_surveys.c.code == code,
                    ),
                    customer_surveys.c.status == "published",
                )
            )
            row = result.mappings().one_or_none()
        return dict(row) if row else None

    async def start_session(
        self,
        tenant_id: str,
        survey: Mapping[str, Any],
        *,
        source: str | None,
        respondent_name: str | None,
        respondent_email: str | None,
        metadata: Mapping[str, Any],
    ) -> dict[str, Any]:
        response_id = uuid7()
        response_code = f"R-{str(response_id).replace('-', '')[:20].upper()}"
        now = datetime.now().astimezone()
        async with self.transaction(tenant_id) as unit:
            await unit.session.execute(
                update(customer_survey_responses)
                .where(
                    customer_survey_responses.c.tenant_id == tenant_id,
                    customer_survey_responses.c.survey_id == survey["id"],
                    customer_survey_responses.c.status == "in_progress",
                    customer_survey_responses.c.started_at
                    <= now - timedelta(hours=24),
                )
                .values(status="abandoned", updated_at=now)
            )
            result = await unit.session.execute(
                insert(customer_survey_responses)
                .values(
                    id=response_id,
                    tenant_id=tenant_id,
                    survey_id=survey["id"],
                    survey_version_id=survey["version_id"],
                    response_code=response_code,
                    respondent_name=respondent_name,
                    respondent_email=respondent_email,
                    answers_jsonb={},
                    status="in_progress",
                    started_at=now,
                    source=source,
                    metadata_jsonb=dict(metadata),
                    created_at=now,
                    updated_at=now,
                )
                .returning(customer_survey_responses)
            )
            row = dict(result.mappings().one())
        return row

    async def submit_session(
        self,
        tenant_id: str,
        survey_id: UUID,
        session_id: UUID,
        survey_version_id: UUID,
        answers: Mapping[str, Any],
        profile_data: Mapping[str, Any],
        profile_kind: str,
        source: str | None,
    ) -> dict[str, Any] | None:
        submitted_at = datetime.now().astimezone()
        async with self.transaction(tenant_id) as unit:
            result = await unit.session.execute(
                select(customer_survey_responses)
                .where(
                    customer_survey_responses.c.tenant_id == tenant_id,
                    customer_survey_responses.c.survey_id == survey_id,
                    customer_survey_responses.c.id == session_id,
                    customer_survey_responses.c.survey_version_id
                    == survey_version_id,
                )
                .with_for_update()
            )
            response = result.mappings().one_or_none()
            if response is None or response["status"] != "in_progress":
                return None

            profile_id = response["customer_profile_id"]
            contact_present = any(
                profile_data.get(field)
                for field in (
                    "respondent_name",
                    "respondent_email",
                    "respondent_phone",
                )
            )
            if contact_present and profile_id is None:
                existing_profile = await unit.session.execute(
                    text(
                        """
                        SELECT cdp_profile_id
                        FROM customer_profile
                        WHERE tenant_id = :tenant_id
                          AND (
                            (
                                CAST(:email AS TEXT) IS NOT NULL
                                AND lower(email) = lower(CAST(:email AS TEXT))
                            )
                            OR (
                                CAST(:phone AS TEXT) IS NOT NULL
                                AND phone = CAST(:phone AS TEXT)
                            )
                          )
                        ORDER BY updated_at DESC
                        LIMIT 1
                        FOR UPDATE
                        """
                    ),
                    {
                        "tenant_id": tenant_id,
                        "email": profile_data.get("respondent_email"),
                        "phone": profile_data.get("respondent_phone"),
                    },
                )
                profile_id = existing_profile.scalar_one_or_none()
                if profile_id is None:
                    profile_id = f"survey-{str(response['id'])}"
                await unit.session.execute(
                    text(
                        """
                        INSERT INTO customer_profile (
                            tenant_id, cdp_profile_id, profile_kind,
                            profile_status, full_name, email, phone,
                            data_classification, metadata
                        ) VALUES (
                            :tenant_id, :profile_id, :profile_kind,
                            'active', :full_name, :email, :phone,
                            'confidential',
                            jsonb_build_object(
                                'source', 'survey',
                                'survey_id', CAST(:survey_id AS TEXT),
                                'survey_response_id', CAST(:response_id AS TEXT),
                                'company_name', CAST(:company_name AS TEXT)
                            )
                        )
                        ON CONFLICT (tenant_id, cdp_profile_id)
                        DO UPDATE SET
                            full_name = COALESCE(EXCLUDED.full_name, customer_profile.full_name),
                            email = COALESCE(EXCLUDED.email, customer_profile.email),
                            phone = COALESCE(EXCLUDED.phone, customer_profile.phone),
                            metadata = COALESCE(customer_profile.metadata, '{}'::jsonb)
                                || EXCLUDED.metadata,
                            updated_at = NOW()
                        """
                    ),
                    {
                        "tenant_id": tenant_id,
                        "profile_id": profile_id,
                        "profile_kind": profile_kind,
                        "full_name": profile_data.get("respondent_name"),
                        "email": profile_data.get("respondent_email"),
                        "phone": profile_data.get("respondent_phone"),
                        "company_name": profile_data.get("company_name"),
                        "survey_id": str(survey_id),
                        "response_id": str(session_id),
                    },
                )
                if profile_kind == "lead":
                    await unit.session.execute(
                        text(
                            """
                            INSERT INTO sales_leads (
                                id, tenant_id, cdp_profile_id, source_channel,
                                source_campaign, source_record_id,
                                requirements, status
                            ) VALUES (
                                uuidv7(), :tenant_id, :profile_id, 'survey',
                                :source_campaign, :source_record_id,
                                CAST(:requirements AS JSONB), 'new'
                            )
                            ON CONFLICT (
                                tenant_id, source_channel, source_record_id
                            )
                            WHERE source_channel = 'survey'
                              AND source_record_id IS NOT NULL
                            DO NOTHING
                            """
                        ),
                        {
                            "tenant_id": tenant_id,
                            "profile_id": profile_id,
                            "source_campaign": response["metadata_jsonb"].get(
                                "campaign"
                            )
                            or str(survey_id),
                            "source_record_id": str(session_id),
                            "requirements": json.dumps(
                                dict(answers), ensure_ascii=False
                            ),
                        },
                    )

            updated = await unit.session.execute(
                update(customer_survey_responses)
                .where(
                    customer_survey_responses.c.tenant_id == tenant_id,
                    customer_survey_responses.c.id == session_id,
                    customer_survey_responses.c.status == "in_progress",
                )
                .values(
                    answers_jsonb=dict(answers),
                    respondent_name=profile_data.get("respondent_name")
                    or response["respondent_name"],
                    respondent_email=profile_data.get("respondent_email")
                    or response["respondent_email"],
                    respondent_phone=profile_data.get("respondent_phone"),
                    customer_profile_id=profile_id,
                    status="submitted",
                    submitted_at=submitted_at,
                    source=source or response["source"],
                    updated_at=submitted_at,
                )
                .returning(customer_survey_responses)
            )
            row = dict(updated.mappings().one())
        return row

    async def list_responses(
        self,
        tenant_id: str,
        survey_id: UUID,
        *,
        page: int,
        page_size: int,
        status: str | None,
        search: str | None,
    ) -> tuple[list[dict[str, Any]], int]:
        conditions = [
            customer_survey_responses.c.tenant_id == tenant_id,
            customer_survey_responses.c.survey_id == survey_id,
        ]
        if status:
            conditions.append(customer_survey_responses.c.status == status)
        if search:
            term = f"%{search.strip()}%"
            conditions.append(
                or_(
                    customer_survey_responses.c.response_code.ilike(term),
                    customer_survey_responses.c.respondent_name.ilike(term),
                    customer_survey_responses.c.respondent_email.ilike(term),
                )
            )
        statement = (
            select(
                customer_survey_responses.c.id,
                customer_survey_responses.c.response_code,
                customer_survey_responses.c.survey_id,
                customer_survey_versions.c.version.label("survey_version"),
                customer_survey_responses.c.respondent_name,
                customer_survey_responses.c.respondent_email,
                customer_survey_responses.c.status,
                customer_survey_responses.c.started_at,
                customer_survey_responses.c.submitted_at,
                func.extract(
                    "epoch",
                    customer_survey_responses.c.submitted_at
                    - customer_survey_responses.c.started_at,
                ).label("duration_seconds"),
            )
            .join(
                customer_survey_versions,
                and_(
                    customer_survey_versions.c.tenant_id
                    == customer_survey_responses.c.tenant_id,
                    customer_survey_versions.c.id
                    == customer_survey_responses.c.survey_version_id,
                ),
            )
            .where(*conditions)
        )
        async with self.transaction(tenant_id) as unit:
            total = int(
                (
                    await unit.session.execute(
                        select(func.count())
                        .select_from(customer_survey_responses)
                        .where(*conditions)
                    )
                ).scalar_one()
            )
            result = await unit.session.execute(
                statement.order_by(
                    customer_survey_responses.c.created_at.desc()
                )
                .offset((page - 1) * page_size)
                .limit(page_size)
            )
            rows = [dict(row) for row in result.mappings()]
        return rows, total

    async def get_response(
        self, tenant_id: str, survey_id: UUID, response_id: UUID
    ) -> dict[str, Any] | None:
        async with self.transaction(tenant_id) as unit:
            result = await unit.session.execute(
                select(
                    customer_survey_responses,
                    customer_survey_versions.c.version.label("survey_version"),
                    customer_survey_versions.c.schema_json,
                    customer_survey_versions.c.markdown_content,
                )
                .join(
                    customer_survey_versions,
                    and_(
                        customer_survey_versions.c.tenant_id
                        == customer_survey_responses.c.tenant_id,
                        customer_survey_versions.c.id
                        == customer_survey_responses.c.survey_version_id,
                    ),
                )
                .where(
                    customer_survey_responses.c.tenant_id == tenant_id,
                    customer_survey_responses.c.survey_id == survey_id,
                    customer_survey_responses.c.id == response_id,
                )
            )
            row = result.mappings().one_or_none()
        return dict(row) if row else None

    async def report_rows(
        self,
        tenant_id: str,
        survey_id: UUID,
        *,
        version: int | None = None,
        submitted_from: datetime | None = None,
        submitted_to: datetime | None = None,
    ) -> list[dict[str, Any]]:
        conditions = [
            customer_survey_responses.c.tenant_id == tenant_id,
            customer_survey_responses.c.survey_id == survey_id,
        ]
        if version is not None:
            conditions.append(customer_survey_versions.c.version == version)
        if submitted_from is not None:
            conditions.append(
                func.coalesce(
                    customer_survey_responses.c.submitted_at,
                    customer_survey_responses.c.started_at,
                )
                >= submitted_from
            )
        if submitted_to is not None:
            conditions.append(
                func.coalesce(
                    customer_survey_responses.c.submitted_at,
                    customer_survey_responses.c.started_at,
                )
                <= submitted_to
            )
        async with self.transaction(tenant_id) as unit:
            result = await unit.session.execute(
                select(
                    customer_survey_responses.c.id,
                    customer_survey_responses.c.status,
                    customer_survey_responses.c.started_at,
                    customer_survey_responses.c.submitted_at,
                    customer_survey_responses.c.answers_jsonb,
                    customer_survey_versions.c.version,
                    customer_survey_versions.c.schema_json,
                )
                .join(
                    customer_survey_versions,
                    and_(
                        customer_survey_versions.c.tenant_id
                        == customer_survey_responses.c.tenant_id,
                        customer_survey_versions.c.id
                        == customer_survey_responses.c.survey_version_id,
                    ),
                )
                .where(*conditions)
            )
            rows = [dict(row) for row in result.mappings()]
        return rows

    async def _audit(
        self,
        unit: SurveyUnitOfWork,
        subject: str,
        action: str,
        survey_id: UUID,
        detail: Mapping[str, Any],
    ) -> None:
        await unit.session.execute(
            insert(domain_audit_events).values(
                id=uuid7(),
                tenant_id=unit.tenant_id,
                actor_subject=subject,
                action=action,
                entity_type="customer_surveys",
                entity_id=survey_id,
                detail=dict(detail),
            )
        )
