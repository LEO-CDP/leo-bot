import json
import re
from collections import Counter, defaultdict
from datetime import datetime, timezone
from statistics import mean
from typing import Any, Mapping
from uuid import UUID

from leoai.surveys.models import (
    PublicSurvey,
    SurveyDetail,
    SurveyListItem,
    SurveyListResponse,
    SurveyMarkdownRequest,
    SurveyReport,
    SurveyResponseItem,
    SurveyResponsesPage,
    SurveySessionRequest,
    SurveySessionResponse,
    SurveySubmissionResponse,
)
from leoai.surveys.parser import (
    SurveyParseError,
    normalize_answers,
    parse_survey_markdown,
)
from leoai.surveys.repository import SurveyRepository
from leoai.enterprise.errors import (
    TenantKnowledgeConflictError,
    TenantKnowledgeNotFoundError,
    TenantKnowledgePermissionError,
    TenantKnowledgeValidationError,
)
from leoai.enterprise.models import TenantIdentity
from leoai.enterprise.authorization import (
    ScopedAccessPolicy,
    identity_has_tenant_wide_scope,
)
from leoai.enterprise.repository import TenantKnowledgeRepository


def _tenant(identity: TenantIdentity) -> str:
    tenant_id = identity.tenant_id.strip()
    if not tenant_id:
        raise TenantKnowledgeValidationError("Tenant identity is required.")
    return tenant_id


def _survey_schema(markdown: str) -> dict[str, Any]:
    try:
        return parse_survey_markdown(markdown)
    except SurveyParseError as exc:
        raise TenantKnowledgeValidationError(str(exc)) from exc


def _duration(row: Mapping[str, Any]) -> int | None:
    started_at = row.get("started_at")
    submitted_at = row.get("submitted_at")
    if started_at is None or submitted_at is None:
        return None
    return max(0, int((submitted_at - started_at).total_seconds()))


def _infer_profile_field(question: Mapping[str, Any]) -> str | None:
    label = str(question.get("label") or "").strip().casefold()
    question_type = question.get("type")

    if any(
        marker in label
        for marker in (
            "company name",
            "business name",
            "organization name",
            "organisation name",
            "tên doanh nghiệp",
            "tên công ty",
        )
    ):
        return "company_name"
    if question_type == "email" or "email" in label:
        return "respondent_email"
    if question_type == "tel" or any(
        marker in label for marker in ("phone", "điện thoại", "số di động")
    ):
        return "respondent_phone"
    if any(
        marker in label
        for marker in (
            "full name",
            "contact name",
            "respondent name",
            "họ và tên",
            "người phụ trách",
        )
    ):
        return "respondent_name"
    return None


def _profile_data(
    schema: Mapping[str, Any], answers: Mapping[str, Any]
) -> dict[str, str | None]:
    profile_data: dict[str, str | None] = {
        "respondent_name": None,
        "respondent_email": None,
        "respondent_phone": None,
        "company_name": None,
    }
    for section in schema.get("sections", []):
        for question in section.get("questions", []):
            destination = question.get("maps_to") or _infer_profile_field(
                question
            )
            if not destination or profile_data.get(destination):
                continue
            value = answers.get(question["id"])
            if value not in (None, "", []):
                profile_data[destination] = str(value)
    return profile_data


class SurveyService:
    def __init__(
        self,
        repository: SurveyRepository | None = None,
        access_repository: TenantKnowledgeRepository | None = None,
    ):
        self.repository = repository or SurveyRepository()
        self.access_policy = ScopedAccessPolicy(
            access_repository or TenantKnowledgeRepository()
        )

    async def _require_survey_access(
        self,
        identity: TenantIdentity,
        action: str,
        survey: Mapping[str, Any],
    ) -> None:
        if not await self.access_policy.allows(
            identity, "surveys", action, survey
        ):
            raise TenantKnowledgePermissionError(
                f"You do not have {action} access to this survey."
            )

    async def list_surveys(
        self,
        identity: TenantIdentity,
        *,
        page: int = 1,
        page_size: int = 20,
        search: str | None = None,
        status: str | None = None,
        survey_type: str | None = None,
    ) -> SurveyListResponse:
        rows, total = await self.repository.list_surveys(
            _tenant(identity),
            page=max(1, page),
            page_size=min(100, max(1, page_size)),
            search=search,
            status=status,
            survey_type=survey_type,
        )
        scoped_rows = []
        for row in rows:
            if await self.access_policy.allows(
                identity, "surveys", "view", row
            ):
                scoped_rows.append(row)
        rows = scoped_rows
        if not identity_has_tenant_wide_scope(identity):
            total = len(rows)
        return SurveyListResponse(
            items=[
                SurveyListItem.model_validate(
                    {
                        **row,
                        "completion_rate": (
                            float(row["completion_rate"])
                            if row.get("completion_rate") is not None
                            else None
                        ),
                    }
                )
                for row in rows
            ],
            total=total,
            page=max(1, page),
            page_size=min(100, max(1, page_size)),
            has_next=max(1, page) * min(100, max(1, page_size)) < total,
        )

    async def overview(self, identity: TenantIdentity) -> dict[str, Any]:
        result = await self.repository.survey_overview(_tenant(identity))
        if not await self.access_policy.allows(
            identity, "surveys", "view", {}
        ):
            return {"survey_count": 0, "response_count": 0, "submitted_count": 0}
        return result

    async def get_survey(
        self, identity: TenantIdentity, survey_id: UUID
    ) -> SurveyDetail:
        row = await self.repository.get_survey(_tenant(identity), survey_id)
        if row is None:
            raise TenantKnowledgeNotFoundError("Survey not found.")
        await self._require_survey_access(identity, "view", row)
        return SurveyDetail.model_validate(row)

    async def create_survey(
        self, identity: TenantIdentity, payload: Any
    ) -> SurveyDetail:
        values = payload.model_dump()
        await self._require_survey_access(identity, "manage", values)
        schema = _survey_schema(values["markdown_content"])
        if schema["title"] and not values["name"]:
            values["name"] = schema["title"]
        try:
            survey_id = await self.repository.create_survey(
                _tenant(identity),
                values,
                schema,
                identity.subject,
            )
        except Exception as exc:
            if "customer_surveys_tenant_id_code_key" in str(exc):
                raise TenantKnowledgeConflictError(
                    "A survey with this code already exists."
                ) from exc
            raise
        return await self.get_survey(identity, survey_id)

    async def update_survey(
        self, identity: TenantIdentity, survey_id: UUID, payload: Any
    ) -> SurveyDetail:
        current = await self.repository.get_survey(
            _tenant(identity), survey_id
        )
        if current is None:
            raise TenantKnowledgeNotFoundError("Survey not found.")
        await self._require_survey_access(identity, "manage", current)
        if current["status"] == "archived":
            raise TenantKnowledgeConflictError(
                "Archived surveys cannot be edited."
            )
        values = payload.model_dump(exclude_unset=True)
        markdown = values.pop("markdown_content", current["markdown_content"])
        schema = _survey_schema(markdown)
        row = await self.repository.save_draft(
            _tenant(identity),
            survey_id,
            values,
            markdown,
            schema,
            identity.subject,
        )
        if row is None:
            raise TenantKnowledgeNotFoundError("Survey not found.")
        return SurveyDetail.model_validate(row)

    async def save_markdown(
        self,
        identity: TenantIdentity,
        survey_id: UUID,
        payload: SurveyMarkdownRequest,
    ) -> SurveyDetail:
        current = await self.repository.get_survey(
            _tenant(identity), survey_id
        )
        if current is None:
            raise TenantKnowledgeNotFoundError("Survey not found.")
        await self._require_survey_access(identity, "manage", current)
        schema = _survey_schema(payload.markdown_content)
        row = await self.repository.save_draft(
            _tenant(identity),
            survey_id,
            {},
            payload.markdown_content,
            schema,
            identity.subject,
        )
        if row is None:
            raise TenantKnowledgeNotFoundError("Survey not found.")
        return SurveyDetail.model_validate(row)

    async def publish_survey(
        self, identity: TenantIdentity, survey_id: UUID
    ) -> SurveyDetail:
        current = await self.repository.get_survey(
            _tenant(identity), survey_id
        )
        if current is None:
            raise TenantKnowledgeNotFoundError("Survey not found.")
        await self._require_survey_access(identity, "manage", current)
        if current["status"] == "archived":
            raise TenantKnowledgeConflictError(
                "Archived surveys cannot be published."
            )
        _survey_schema(current["markdown_content"])
        row = await self.repository.publish_survey(
            _tenant(identity), survey_id, identity.subject
        )
        if row is None:
            raise TenantKnowledgeConflictError(
                "There is no draft version to publish."
            )
        return SurveyDetail.model_validate(row)

    async def archive_survey(
        self, identity: TenantIdentity, survey_id: UUID
    ) -> SurveyDetail:
        current = await self.repository.get_survey(
            _tenant(identity), survey_id
        )
        if current is None:
            raise TenantKnowledgeNotFoundError("Survey not found.")
        await self._require_survey_access(identity, "manage", current)
        row = await self.repository.archive_survey(
            _tenant(identity), survey_id, identity.subject
        )
        if row is None:
            raise TenantKnowledgeNotFoundError("Survey not found.")
        return SurveyDetail.model_validate(row)

    async def delete_survey(
        self, identity: TenantIdentity, survey_id: UUID
    ) -> None:
        current = await self.repository.get_survey(
            _tenant(identity), survey_id
        )
        if current is None:
            raise TenantKnowledgeNotFoundError("Survey not found.")
        await self._require_survey_access(identity, "manage", current)
        deleted = await self.repository.delete_draft(
            _tenant(identity), survey_id, identity.subject
        )
        if not deleted:
            raise TenantKnowledgeConflictError(
                "Only an unpublished draft without responses can be deleted."
            )

    async def duplicate_survey(
        self, identity: TenantIdentity, survey_id: UUID
    ) -> SurveyDetail:
        source = await self.repository.get_survey(
            _tenant(identity), survey_id
        )
        if source is None:
            raise TenantKnowledgeNotFoundError("Survey not found.")
        await self._require_survey_access(identity, "manage", source)
        schema = _survey_schema(source["markdown_content"])
        suffix = 1
        while True:
            code = re.sub(r"[^a-z0-9_-]+", "-", source["code"])[:105]
            candidate = f"{code}-copy{'' if suffix == 1 else f'-{suffix}'}"
            rows, _ = await self.repository.list_surveys(
                _tenant(identity),
                page=1,
                page_size=1,
                search=candidate,
            )
            if not any(row["code"] == candidate for row in rows):
                break
            suffix += 1
        duplicate_id = await self.repository.create_survey(
            _tenant(identity),
            {
                "code": candidate,
                "name": f"{source['name']} (Copy)"[:255],
                "description": source.get("description"),
                "survey_type": source["survey_type"],
                "markdown_content": source["markdown_content"],
            },
            schema,
            identity.subject,
        )
        return await self.get_survey(identity, duplicate_id)

    async def markdown(
        self,
        identity: TenantIdentity,
        survey_id: UUID,
        version: int | None = None,
    ) -> str:
        await self.get_survey(identity, survey_id)
        row = await self.repository.get_markdown_version(
            _tenant(identity), survey_id, version
        )
        if row is None:
            raise TenantKnowledgeNotFoundError(
                "Survey Markdown version not found."
            )
        return row["markdown_content"]

    async def public_survey(
        self, tenant_id: str, code: str
    ) -> dict[str, Any]:
        row = await self.repository.get_public_survey(tenant_id, code)
        if row is None:
            raise TenantKnowledgeNotFoundError(
                "Published survey not found."
            )
        row["schema"] = PublicSurvey.model_validate(
            {
                **row,
                "schema": row.pop("schema_json"),
            }
        ).survey_schema.model_dump()
        return row

    async def start_session(
        self,
        tenant_id: str,
        code: str,
        payload: SurveySessionRequest,
    ) -> SurveySessionResponse:
        survey = await self.public_survey(tenant_id, code)
        row = await self.repository.start_session(
            tenant_id,
            survey,
            source=payload.source or "public_link",
            respondent_name=payload.respondent_name,
            respondent_email=payload.respondent_email,
            metadata=payload.metadata,
        )
        return SurveySessionResponse(
            session_id=row["id"],
            response_code=row["response_code"],
            survey_id=row["survey_id"],
            version=survey["version"],
            started_at=row["started_at"],
        )

    async def submit(
        self,
        tenant_id: str,
        code: str,
        session_id: UUID,
        answers: Mapping[str, Any],
        source: str | None = None,
    ) -> SurveySubmissionResponse:
        survey = await self.public_survey(tenant_id, code)
        try:
            normalized = normalize_answers(survey["schema"], dict(answers))
        except SurveyParseError as exc:
            raise TenantKnowledgeValidationError(str(exc)) from exc
        profile_data = _profile_data(survey["schema"], normalized)
        row = await self.repository.submit_session(
            tenant_id,
            survey["id"],
            session_id,
            survey["version_id"],
            normalized,
            profile_data,
            "customer" if survey["survey_type"] == "customer" else "lead",
            source,
        )
        if row is None:
            raise TenantKnowledgeConflictError(
                "Survey session is invalid, expired, or already submitted."
            )
        return SurveySubmissionResponse(
            response_id=row["id"],
            response_code=row["response_code"],
            submitted_at=row["submitted_at"],
        )

    async def list_responses(
        self,
        identity: TenantIdentity,
        survey_id: UUID,
        *,
        page: int = 1,
        page_size: int = 20,
        status: str | None = None,
        search: str | None = None,
    ) -> SurveyResponsesPage:
        await self.get_survey(identity, survey_id)
        rows, total = await self.repository.list_responses(
            _tenant(identity),
            survey_id,
            page=max(1, page),
            page_size=min(100, max(1, page_size)),
            status=status,
            search=search,
        )
        items = [
            SurveyResponseItem.model_validate(
                {
                    **row,
                    "duration_seconds": (
                        int(row["duration_seconds"])
                        if row.get("duration_seconds") is not None
                        else None
                    ),
                }
            )
            for row in rows
        ]
        return SurveyResponsesPage(
            items=items,
            total=total,
            page=max(1, page),
            page_size=min(100, max(1, page_size)),
            has_next=max(1, page) * min(100, max(1, page_size)) < total,
        )

    async def get_response(
        self,
        identity: TenantIdentity,
        survey_id: UUID,
        response_id: UUID,
    ) -> dict[str, Any]:
        await self.get_survey(identity, survey_id)
        row = await self.repository.get_response(
            _tenant(identity), survey_id, response_id
        )
        if row is None:
            raise TenantKnowledgeNotFoundError("Survey response not found.")
        row["duration_seconds"] = _duration(row)
        return row

    async def response_markdown(
        self,
        identity: TenantIdentity,
        survey_id: UUID,
        response_id: UUID,
    ) -> str:
        response = await self.get_response(identity, survey_id, response_id)
        schema = response["schema_json"]
        lines = [
            f"# {schema.get('title', 'Survey Response')}",
            "",
            f"**Response ID:** {response['response_code']}",
            f"**Survey Version:** {response['survey_version']}",
            f"**Status:** {response['status'].replace('_', ' ').title()}",
        ]
        answers = response.get("answers_jsonb") or {}
        for section in schema.get("sections", []):
            lines.extend(["", f"## {section['title']}"])
            for question in section.get("questions", []):
                lines.extend(["", f"### {question['id']}. {question['label']}", ""])
                value = answers.get(question["id"])
                if isinstance(value, list):
                    lines.extend([f"- {item}" for item in value] or ["—"])
                else:
                    lines.append(str(value) if value not in (None, "") else "—")
        lines.extend(
            [
                "",
                "## Submission Information",
                "",
                f"- Started At: {response['started_at'].isoformat()}",
                (
                    f"- Submitted At: {response['submitted_at'].isoformat()}"
                    if response.get("submitted_at")
                    else "- Submitted At: —"
                ),
                (
                    f"- Duration: {response['duration_seconds']} seconds"
                    if response.get("duration_seconds") is not None
                    else "- Duration: —"
                ),
            ]
        )
        return "\n".join(lines)

    async def report(
        self,
        identity: TenantIdentity,
        survey_id: UUID,
        *,
        version: int | None = None,
        submitted_from: datetime | None = None,
        submitted_to: datetime | None = None,
    ) -> SurveyReport:
        survey_row = await self.repository.get_survey(_tenant(identity), survey_id)
        if survey_row is None:
            raise TenantKnowledgeNotFoundError("Survey not found.")
        await self._require_survey_access(identity, "export", survey_row)
        survey = SurveyDetail.model_validate(survey_row)
        rows = await self.repository.report_rows(
            _tenant(identity),
            survey_id,
            version=version,
            submitted_from=submitted_from,
            submitted_to=submitted_to,
        )
        submitted = [row for row in rows if row["status"] == "submitted"]
        durations = [
            duration
            for row in submitted
            if (duration := _duration(row)) is not None
        ]
        return SurveyReport(
            survey_id=survey.id,
            survey_code=survey.code,
            survey_name=survey.name,
            total_sessions=len(rows),
            submitted_responses=len(submitted),
            in_progress_responses=sum(
                row["status"] == "in_progress" for row in rows
            ),
            abandoned_responses=sum(
                row["status"] == "abandoned" for row in rows
            ),
            completion_rate=(
                len(submitted) / len(rows) * 100 if rows else None
            ),
            average_completion_seconds=mean(durations) if durations else None,
            period_start=submitted_from,
            period_end=submitted_to,
        )

    async def question_report(
        self,
        identity: TenantIdentity,
        survey_id: UUID,
        *,
        version: int | None = None,
        submitted_from: datetime | None = None,
        submitted_to: datetime | None = None,
    ) -> dict[str, Any]:
        survey = await self.repository.get_survey(_tenant(identity), survey_id)
        if survey is None:
            raise TenantKnowledgeNotFoundError("Survey not found.")
        await self._require_survey_access(identity, "export", survey)
        rows = await self.repository.report_rows(
            _tenant(identity),
            survey_id,
            version=version,
            submitted_from=submitted_from,
            submitted_to=submitted_to,
        )
        submitted = [row for row in rows if row["status"] == "submitted"]
        if not submitted:
            return {"items": [], "submitted_responses": 0}

        question_data: dict[str, dict[str, Any]] = {}
        for row in submitted:
            for section in row["schema_json"].get("sections", []):
                for question in section.get("questions", []):
                    question_id = question["id"]
                    item = question_data.setdefault(
                        question_id,
                        {
                            "id": question_id,
                            "label": question["label"],
                            "type": question["type"],
                            "options": question.get("options", []),
                            "_values": [],
                        },
                    )
                    item["_values"].append(
                        (row["answers_jsonb"] or {}).get(question_id)
                    )

        items = []
        for item in question_data.values():
            values = item.pop("_values")
            answered = [value for value in values if value not in (None, "", [])]
            if item["type"] in {"radio", "select", "checkbox"}:
                counter: Counter[str] = Counter()
                for value in answered:
                    if isinstance(value, list):
                        counter.update(value)
                    else:
                        counter[value] += 1
                denominator = len(submitted)
                item["distribution"] = [
                    {
                        "option": option,
                        "count": counter[option],
                        "percentage": (
                            counter[option] / denominator * 100
                            if denominator
                            else 0
                        ),
                    }
                    for option in item["options"]
                ]
            else:
                item["response_count"] = len(answered)
                if item["type"] == "number":
                    numbers = [float(value) for value in answered]
                    item["average"] = mean(numbers) if numbers else None
                    item["minimum"] = min(numbers) if numbers else None
                    item["maximum"] = max(numbers) if numbers else None
                else:
                    item["answers"] = answered
            items.append(item)
        return {"items": items, "submitted_responses": len(submitted)}

    async def trends(
        self,
        identity: TenantIdentity,
        survey_id: UUID,
        *,
        version: int | None = None,
        submitted_from: datetime | None = None,
        submitted_to: datetime | None = None,
    ) -> dict[str, Any]:
        survey = await self.repository.get_survey(_tenant(identity), survey_id)
        if survey is None:
            raise TenantKnowledgeNotFoundError("Survey not found.")
        await self._require_survey_access(identity, "export", survey)
        rows = await self.repository.report_rows(
            _tenant(identity),
            survey_id,
            version=version,
            submitted_from=submitted_from,
            submitted_to=submitted_to,
        )
        buckets: dict[str, dict[str, int]] = defaultdict(
            lambda: {"started": 0, "submitted": 0, "abandoned": 0}
        )
        for row in rows:
            started_day = row["started_at"].date().isoformat()
            buckets[started_day]["started"] += 1
            if row["status"] in {"submitted", "abandoned"}:
                target = (
                    row["submitted_at"] or row["started_at"]
                ).date().isoformat()
                buckets[target][row["status"]] += 1
        return {
            "items": [
                {"date": day, **values}
                for day, values in sorted(buckets.items())
            ]
        }

    async def markdown_report(
        self,
        identity: TenantIdentity,
        survey_id: UUID,
        *,
        version: int | None = None,
        submitted_from: datetime | None = None,
        submitted_to: datetime | None = None,
    ) -> str:
        report = await self.report(
            identity,
            survey_id,
            version=version,
            submitted_from=submitted_from,
            submitted_to=submitted_to,
        )
        questions = await self.question_report(
            identity,
            survey_id,
            version=version,
            submitted_from=submitted_from,
            submitted_to=submitted_to,
        )
        period_start = (
            submitted_from.date().isoformat() if submitted_from else "All time"
        )
        period_end = submitted_to.date().isoformat() if submitted_to else "Now"
        completion = (
            f"{report.completion_rate:.1f}%"
            if report.completion_rate is not None
            else "Not available"
        )
        lines = [
            f"# {report.survey_name} — Survey Report",
            "",
            f"**Survey Code:** {report.survey_code}",
            f"**Period:** {period_start} to {period_end}",
            "",
            "## Overview",
            "",
            f"- Total sessions: {report.total_sessions}",
            f"- Submitted responses: {report.submitted_responses}",
            f"- In-progress responses: {report.in_progress_responses}",
            f"- Abandoned responses: {report.abandoned_responses}",
            f"- Completion rate: {completion}",
            (
                f"- Average completion time: {report.average_completion_seconds:.1f} seconds"
                if report.average_completion_seconds is not None
                else "- Average completion time: Not available"
            ),
        ]
        for question in questions["items"]:
            lines.extend(["", f"## {question['id']}. {question['label']}"])
            if "distribution" in question:
                for option in question["distribution"]:
                    lines.append(
                        f"- {option['option']}: {option['count']} "
                        f"({option['percentage']:.1f}%)"
                    )
            elif question.get("type") == "number":
                lines.extend(
                    [
                        f"- Responses: {question.get('response_count', 0)}",
                        f"- Average: {question.get('average')}",
                        f"- Minimum: {question.get('minimum')}",
                        f"- Maximum: {question.get('maximum')}",
                    ]
                )
            else:
                lines.append(f"- Responses: {question.get('response_count', 0)}")
        lines.extend(
            [
                "",
                "## Calculation Notes",
                "",
                "- Completion rate = submitted sessions / all started sessions.",
                "- Average completion time includes submitted responses only.",
                "- Checkbox percentages use submitted responses as the denominator.",
                "- Free-text fields are not averaged.",
            ]
        )
        return "\n".join(lines)
