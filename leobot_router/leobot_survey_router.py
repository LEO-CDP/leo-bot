import logging
from urllib.parse import urlencode
import time
import unicodedata
import uuid
from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from fastapi.responses import PlainTextResponse

from leoai.infrastructure.database import DEFAULT_TENANT_ID
from leoai.surveys.models import (
    SurveyCreateRequest,
    SurveyDetail,
    SurveyListResponse,
    SurveyMarkdownRequest,
    SurveyReport,
    SurveyResponsesPage,
    SurveySessionRequest,
    SurveySessionResponse,
    SurveySubmissionRequest,
    SurveySubmissionResponse,
    SurveyUpdateRequest,
)
from leoai.surveys.service import SurveyService
from leoai.public_share import qr_png
from leoai.surveys.parser import SurveyParseError, parse_survey_markdown
from leoai.enterprise.errors import (
    TenantKnowledgeConflictError,
    TenantKnowledgeError,
    TenantKnowledgeNotFoundError,
    TenantKnowledgePermissionError,
    TenantKnowledgeUnavailableError,
    TenantKnowledgeValidationError,
)
from leoai.enterprise.models import TenantIdentity
from leobot_router.leobot_tenant_knowledge_router import (
    _identity,
    _require_view_access,
)
from leobot_apps.main_config import (
    REDIS_CLIENT,
    SURVEY_RATE_LIMIT_MAX_REQUESTS,
    SURVEY_RATE_LIMIT_WINDOW_SECONDS,
)


logger = logging.getLogger(__name__)


def _disable_survey_cache(response: Response) -> None:
    response.headers["Cache-Control"] = (
        "private, no-store, no-cache, must-revalidate"
    )
    response.headers["Pragma"] = "no-cache"
    response.headers["Expires"] = "0"


management_router = APIRouter(
    prefix="/api/v1/tenant-knowledge/surveys",
    tags=["customer-surveys"],
    dependencies=[Depends(_disable_survey_cache)],
)
public_router = APIRouter(
    prefix="/api/v1/public/surveys",
    tags=["public-surveys"],
    dependencies=[Depends(_disable_survey_cache)],
)
service = SurveyService()

PUBLIC_RATE_LIMIT_SCRIPT = """
local window_start = ARGV[1] - ARGV[2]
redis.call('ZREMRANGEBYSCORE', KEYS[1], 0, window_start)
if redis.call('ZCARD', KEYS[1]) >= tonumber(ARGV[3]) then
    return 0
end
redis.call('ZADD', KEYS[1], ARGV[1], ARGV[4])
redis.call('EXPIRE', KEYS[1], ARGV[5])
return 1
"""


def _error(exc: TenantKnowledgeError) -> HTTPException:
    if isinstance(exc, TenantKnowledgeNotFoundError):
        return HTTPException(status_code=404, detail=str(exc))
    if isinstance(exc, TenantKnowledgeConflictError):
        return HTTPException(status_code=409, detail=str(exc))
    if isinstance(exc, TenantKnowledgePermissionError):
        return HTTPException(status_code=403, detail=str(exc))
    if isinstance(exc, TenantKnowledgeValidationError):
        return HTTPException(status_code=422, detail=str(exc))
    if isinstance(exc, TenantKnowledgeUnavailableError):
        return HTTPException(
            status_code=503,
            detail="Survey storage is temporarily unavailable.",
        )
    logger.exception("Unexpected survey domain error: %s", exc)
    return HTTPException(status_code=500, detail="Survey operation failed.")


def _identity_with_manage(
    identity: TenantIdentity = Depends(_identity),
) -> TenantIdentity:
    _require_view_access(identity, "surveys", action="manage")
    return identity


def _identity_with_view(
    identity: TenantIdentity = Depends(_identity),
) -> TenantIdentity:
    _require_view_access(identity, "surveys", action="view")
    return identity


def _public_tenant(value: str) -> str:
    tenant_id = unicodedata.normalize("NFC", value).strip()
    if (
        not 1 <= len(tenant_id) <= 50
        or any(character.isspace() or character == "\x00" for character in tenant_id)
    ):
        raise HTTPException(status_code=422, detail="Invalid survey tenant.")
    return tenant_id


def _survey_rate_limit(request: Request) -> None:
    now_ms = int(time.time() * 1000)
    client_id = (
        request.client.host
        if request.client and request.client.host
        else "unknown"
    )
    key = f"survey_public_rate_limit:{client_id}"
    try:
        allowed = REDIS_CLIENT.eval(
            PUBLIC_RATE_LIMIT_SCRIPT,
            1,
            key,
            now_ms,
            SURVEY_RATE_LIMIT_WINDOW_SECONDS * 1000,
            SURVEY_RATE_LIMIT_MAX_REQUESTS,
            f"{now_ms}:{uuid.uuid4().hex}",
            SURVEY_RATE_LIMIT_WINDOW_SECONDS,
        )
    except Exception as exc:
        logger.exception("Survey public rate-limit store unavailable.")
        raise HTTPException(
            status_code=503,
            detail="Survey service is temporarily unavailable.",
        ) from exc
    if not allowed:
        raise HTTPException(
            status_code=429,
            detail="Too many survey requests.",
            headers={"Retry-After": str(SURVEY_RATE_LIMIT_WINDOW_SECONDS)},
        )


@management_router.get("", response_model=SurveyListResponse)
async def list_surveys(
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    search: str | None = Query(default=None, max_length=200),
    status: str | None = Query(
        default=None, pattern="^(draft|published|archived)$"
    ),
    survey_type: str | None = Query(
        default=None,
        pattern="^(assessment|business|customer|feedback|research)$",
    ),
    identity: TenantIdentity = Depends(_identity_with_view),
):
    try:
        return await service.list_surveys(
            identity,
            page=page,
            page_size=page_size,
            search=search,
            status=status,
            survey_type=survey_type,
        )
    except TenantKnowledgeError as exc:
        raise _error(exc) from exc


@management_router.post("", response_model=SurveyDetail, status_code=201)
async def create_survey(
    payload: SurveyCreateRequest,
    identity: TenantIdentity = Depends(_identity_with_manage),
):
    try:
        return await service.create_survey(identity, payload)
    except TenantKnowledgeError as exc:
        raise _error(exc) from exc


@management_router.post("/parse")
async def parse_markdown(
    payload: SurveyMarkdownRequest,
    identity: TenantIdentity = Depends(_identity_with_view),
):
    try:
        return parse_survey_markdown(payload.markdown_content)
    except SurveyParseError as exc:
        raise HTTPException(status_code=422, detail=exc.to_dict()) from exc


@management_router.get("/overview")
async def get_survey_overview(
    identity: TenantIdentity = Depends(_identity_with_view),
):
    try:
        return await service.overview(identity)
    except TenantKnowledgeError as exc:
        raise _error(exc) from exc


@management_router.get("/{survey_id}", response_model=SurveyDetail)
async def get_survey(
    survey_id: UUID,
    identity: TenantIdentity = Depends(_identity_with_view),
):
    try:
        return await service.get_survey(identity, survey_id)
    except TenantKnowledgeError as exc:
        raise _error(exc) from exc


@management_router.put("/{survey_id}", response_model=SurveyDetail)
async def update_survey(
    survey_id: UUID,
    payload: SurveyUpdateRequest,
    identity: TenantIdentity = Depends(_identity_with_manage),
):
    try:
        return await service.update_survey(identity, survey_id, payload)
    except TenantKnowledgeError as exc:
        raise _error(exc) from exc


@management_router.delete("/{survey_id}", status_code=204)
async def delete_survey(
    survey_id: UUID,
    identity: TenantIdentity = Depends(_identity_with_manage),
):
    try:
        await service.delete_survey(identity, survey_id)
    except TenantKnowledgeError as exc:
        raise _error(exc) from exc


@management_router.post("/{survey_id}/publish", response_model=SurveyDetail)
async def publish_survey(
    survey_id: UUID,
    identity: TenantIdentity = Depends(_identity_with_manage),
):
    try:
        return await service.publish_survey(identity, survey_id)
    except TenantKnowledgeError as exc:
        raise _error(exc) from exc


@management_router.post("/{survey_id}/archive", response_model=SurveyDetail)
async def archive_survey(
    survey_id: UUID,
    identity: TenantIdentity = Depends(_identity_with_manage),
):
    try:
        return await service.archive_survey(identity, survey_id)
    except TenantKnowledgeError as exc:
        raise _error(exc) from exc


@management_router.post("/{survey_id}/duplicate", response_model=SurveyDetail)
async def duplicate_survey(
    survey_id: UUID,
    identity: TenantIdentity = Depends(_identity_with_manage),
):
    try:
        return await service.duplicate_survey(identity, survey_id)
    except TenantKnowledgeError as exc:
        raise _error(exc) from exc


@management_router.get(
    "/{survey_id}/markdown",
    response_class=PlainTextResponse,
)
async def get_current_markdown(
    survey_id: UUID,
    identity: TenantIdentity = Depends(_identity_with_view),
):
    try:
        markdown = await service.markdown(identity, survey_id)
        return PlainTextResponse(markdown, media_type="text/markdown")
    except TenantKnowledgeError as exc:
        raise _error(exc) from exc


@management_router.put("/{survey_id}/markdown", response_model=SurveyDetail)
async def save_markdown(
    survey_id: UUID,
    payload: SurveyMarkdownRequest,
    identity: TenantIdentity = Depends(_identity_with_manage),
):
    try:
        return await service.save_markdown(identity, survey_id, payload)
    except TenantKnowledgeError as exc:
        raise _error(exc) from exc


@management_router.get(
    "/{survey_id}/versions/{version}/markdown",
    response_class=PlainTextResponse,
)
async def get_version_markdown(
    survey_id: UUID,
    version: int,
    identity: TenantIdentity = Depends(_identity_with_view),
):
    try:
        markdown = await service.markdown(identity, survey_id, version)
        return PlainTextResponse(markdown, media_type="text/markdown")
    except TenantKnowledgeError as exc:
        raise _error(exc) from exc


@management_router.get(
    "/{survey_id}/responses",
    response_model=SurveyResponsesPage,
)
async def list_responses(
    survey_id: UUID,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    status: str | None = Query(
        default=None, pattern="^(in_progress|submitted|abandoned)$"
    ),
    search: str | None = Query(default=None, max_length=200),
    identity: TenantIdentity = Depends(_identity_with_view),
):
    try:
        return await service.list_responses(
            identity,
            survey_id,
            page=page,
            page_size=page_size,
            status=status,
            search=search,
        )
    except TenantKnowledgeError as exc:
        raise _error(exc) from exc


@management_router.get("/{survey_id}/responses/{response_id}")
async def get_response(
    survey_id: UUID,
    response_id: UUID,
    identity: TenantIdentity = Depends(_identity_with_view),
):
    try:
        return await service.get_response(identity, survey_id, response_id)
    except TenantKnowledgeError as exc:
        raise _error(exc) from exc


@management_router.get("/{survey_id}/responses/{response_id}/raw")
async def get_response_raw(
    survey_id: UUID,
    response_id: UUID,
    identity: TenantIdentity = Depends(_identity_with_view),
):
    try:
        response = await service.get_response(identity, survey_id, response_id)
        return {
            "id": response["id"],
            "response_code": response["response_code"],
            "survey_id": response["survey_id"],
            "survey_version_id": response["survey_version_id"],
            "survey_version": response["survey_version"],
            "answers": response["answers_jsonb"],
            "metadata": response["metadata_jsonb"],
            "status": response["status"],
            "started_at": response["started_at"],
            "submitted_at": response["submitted_at"],
        }
    except TenantKnowledgeError as exc:
        raise _error(exc) from exc


@management_router.get(
    "/{survey_id}/responses/{response_id}/markdown",
    response_class=PlainTextResponse,
)
async def get_response_markdown(
    survey_id: UUID,
    response_id: UUID,
    identity: TenantIdentity = Depends(_identity_with_view),
):
    try:
        return PlainTextResponse(
            await service.response_markdown(
                identity, survey_id, response_id
            ),
            media_type="text/markdown",
        )
    except TenantKnowledgeError as exc:
        raise _error(exc) from exc


def _report_filters(
    version: int | None,
    submitted_from: str | None,
    submitted_to: str | None,
) -> tuple[datetime | None, datetime | None]:
    try:
        start = (
            datetime.fromisoformat(submitted_from.replace("Z", "+00:00"))
            if submitted_from
            else None
        )
        end = (
            datetime.fromisoformat(submitted_to.replace("Z", "+00:00"))
            if submitted_to
            else None
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=422, detail="Invalid report date."
        ) from exc
    if start and end and start > end:
        raise HTTPException(
            status_code=422, detail="Report start date must not exceed end date."
        )
    return start, end


@management_router.get("/{survey_id}/report", response_model=SurveyReport)
async def survey_report(
    survey_id: UUID,
    version: int | None = Query(default=None, ge=1),
    submitted_from: str | None = Query(default=None),
    submitted_to: str | None = Query(default=None),
    identity: TenantIdentity = Depends(_identity_with_view),
):
    start, end = _report_filters(version, submitted_from, submitted_to)
    try:
        return await service.report(
            identity,
            survey_id,
            version=version,
            submitted_from=start,
            submitted_to=end,
        )
    except TenantKnowledgeError as exc:
        raise _error(exc) from exc


@management_router.get("/{survey_id}/report/questions")
async def survey_question_report(
    survey_id: UUID,
    version: int | None = Query(default=None, ge=1),
    submitted_from: str | None = None,
    submitted_to: str | None = None,
    identity: TenantIdentity = Depends(_identity_with_view),
):
    start, end = _report_filters(version, submitted_from, submitted_to)
    try:
        return await service.question_report(
            identity,
            survey_id,
            version=version,
            submitted_from=start,
            submitted_to=end,
        )
    except TenantKnowledgeError as exc:
        raise _error(exc) from exc


@management_router.get("/{survey_id}/report/trends")
async def survey_trends(
    survey_id: UUID,
    version: int | None = Query(default=None, ge=1),
    submitted_from: str | None = None,
    submitted_to: str | None = None,
    identity: TenantIdentity = Depends(_identity_with_view),
):
    start, end = _report_filters(version, submitted_from, submitted_to)
    try:
        return await service.trends(
            identity,
            survey_id,
            version=version,
            submitted_from=start,
            submitted_to=end,
        )
    except TenantKnowledgeError as exc:
        raise _error(exc) from exc


@management_router.get(
    "/{survey_id}/report.md",
    response_class=PlainTextResponse,
)
async def survey_markdown_report(
    survey_id: UUID,
    version: int | None = Query(default=None, ge=1),
    submitted_from: str | None = None,
    submitted_to: str | None = None,
    identity: TenantIdentity = Depends(_identity_with_view),
):
    start, end = _report_filters(version, submitted_from, submitted_to)
    try:
        return PlainTextResponse(
            await service.markdown_report(
                identity,
                survey_id,
                version=version,
                submitted_from=start,
                submitted_to=end,
            ),
            media_type="text/markdown",
        )
    except TenantKnowledgeError as exc:
        raise _error(exc) from exc


@public_router.get("/{code}", dependencies=[Depends(_survey_rate_limit)])
async def get_public_survey(
    code: str,
    tenant: str = Query(default=DEFAULT_TENANT_ID, max_length=50),
):
    try:
        survey = await service.public_survey(_public_tenant(tenant), code)
        return {
            "id": survey["id"],
            "code": survey["code"],
            "name": survey["name"],
            "description": survey["description"],
            "survey_type": survey["survey_type"],
            "version": survey["version"],
            "schema": survey["schema"],
        }
    except TenantKnowledgeError as exc:
        raise _error(exc) from exc


@public_router.get(
    "/{code}/qr.png",
    dependencies=[Depends(_survey_rate_limit)],
)
async def get_public_survey_qr(
    code: str,
    request: Request,
    tenant: str = Query(default=DEFAULT_TENANT_ID, max_length=50),
):
    try:
        survey = await service.public_survey(_public_tenant(tenant), code)
        if not survey.get("qr_enabled"):
            raise TenantKnowledgeNotFoundError(
                "QR sharing is disabled for this survey."
            )
        target = str(request.base_url).rstrip("/") + f"/survey/{code}"
        target = f"{target}?{urlencode({'tenant': tenant})}"
        return Response(
            qr_png(target),
            media_type="image/png",
            headers={"Cache-Control": "public, max-age=300"},
        )
    except TenantKnowledgeError as exc:
        raise _error(exc) from exc


@public_router.post(
    "/{code}/sessions",
    response_model=SurveySessionResponse,
    dependencies=[Depends(_survey_rate_limit)],
    status_code=201,
)
async def start_public_session(
    code: str,
    payload: SurveySessionRequest,
    tenant: str = Query(default=DEFAULT_TENANT_ID, max_length=50),
):
    try:
        return await service.start_session(
            _public_tenant(tenant), code, payload
        )
    except TenantKnowledgeError as exc:
        raise _error(exc) from exc


@public_router.post(
    "/{code}/sessions/{session_id}/submit",
    response_model=SurveySubmissionResponse,
    dependencies=[Depends(_survey_rate_limit)],
)
async def submit_public_session(
    code: str,
    session_id: UUID,
    payload: SurveySubmissionRequest,
    tenant: str = Query(default=DEFAULT_TENANT_ID, max_length=50),
):
    try:
        return await service.submit(
            _public_tenant(tenant),
            code,
            session_id,
            payload.answers,
            payload.source,
        )
    except TenantKnowledgeError as exc:
        raise _error(exc) from exc
