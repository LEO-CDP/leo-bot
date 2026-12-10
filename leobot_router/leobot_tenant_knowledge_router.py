from typing import Annotated, Any, cast
from uuid import UUID
import asyncio
import json
import logging

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Path,
    Query,
    Request,
    UploadFile,
)
from fastapi.responses import StreamingResponse
from redis.exceptions import RedisError

from leoai.chat_response_cache import ChatResponseCache
from leoai.tenant_knowledge_models import (
    CustomerProfileDetail,
    CustomerProfileDeleteRequest,
    CustomerProfileCreateRequest,
    CustomerProfilePage,
    CustomerProfileUpdateRequest,
    EnterpriseChatRequest,
    EnterpriseChatResponse,
    ExecutiveQuestionPreferences,
    GovernanceTransitionRequest,
    GovernanceTransitionResult,
    GovernanceAction,
    ExecutiveBriefWorkspace,
    InvestmentOpportunityDetail,
    InvestmentPipelineWorkspace,
    PaginatedRecords,
    ProjectPerformanceWorkspace,
    ProjectCustomerProfilePage,
    DataImportResult,
    LegalEntityRelationshipSummary,
    TenantIdentity,
    TenantOverview,
    ExecutiveRole,
    KNOWLEDGE_APPROVER_ROLES,
    identity_can_access,
    normalize_executive_role,
)
from leoai.tenant_knowledge_errors import (
    TenantKnowledgeConflictError,
    TenantKnowledgeError,
    TenantKnowledgeNotFoundError,
    TenantKnowledgeUnavailableError,
    TenantKnowledgeValidationError,
)
from leoai.tenant_knowledge_service import EnterpriseChatService, TenantKnowledgeService
from leoai.knowledge_document_utils import MAX_KNOWLEDGE_UPLOAD_BYTES
from leoai.knowledge_ingestion_dagster import (
    get_knowledge_ingestion_dagster_status,
)
from leoai.knowledge_ingestion_events import (
    knowledge_ingestion_source_event_key,
    decode_knowledge_ingestion_event,
    subscribe_knowledge_ingestion_events,
)
from leobot_router.leobot_admin_router import (
    _active_executive_permissions,
    require_authenticated_admin,
)


router = APIRouter(
    prefix="/api/v1/tenant-knowledge",
    tags=["tenant-knowledge"],
)
service = TenantKnowledgeService()
enterprise_chat_service = EnterpriseChatService()
chat_response_cache = ChatResponseCache()
logger = logging.getLogger(__name__)


def _identity(
    request: Request,
    principal: dict = Depends(require_authenticated_admin),
) -> TenantIdentity:
    active_role, permissions = _active_executive_permissions(
        principal,
        request.headers.get("x-dashboard-role"),
    )
    if active_role is None:
        raise HTTPException(
            status_code=403,
            detail="An executive role is required.",
        )
    return TenantIdentity(
        tenant_id=principal["tenant_id"],
        subject=principal["subject"],
        authentication_provider="development"
        if principal.get("development") else "keycloak",
        roles=[active_role],
        permissions=permissions,
    )


def _require_view_access(
    identity: TenantIdentity,
    view: str,
    action: str = "view",
) -> ExecutiveRole:
    role = normalize_executive_role(identity.roles[0])
    if role is None or not identity_can_access(identity, view, action):
        raise HTTPException(
            status_code=403,
            detail=f"Your {role or 'current'} role cannot access this view.",
        )
    return role


def _require_source_manage_access(identity: TenantIdentity) -> ExecutiveRole:
    role = _require_view_access(
        identity, "knowledge-sources", action="manage"
    )
    if role not in KNOWLEDGE_APPROVER_ROLES:
        raise HTTPException(
            status_code=403,
            detail="This role cannot manage knowledge sources.",
        )
    return role


def _require_source_approval_access(identity: TenantIdentity) -> None:
    role = _require_source_manage_access(identity)
    if role not in KNOWLEDGE_APPROVER_ROLES:
        raise HTTPException(
            status_code=403,
            detail=(
                "Only Super Admin, CEO / Executive, Business Director, and "
                "Legal & Compliance roles can approve knowledge sources."
            ),
        )


def _error(exc: TenantKnowledgeError) -> HTTPException:
    if isinstance(exc, TenantKnowledgeNotFoundError):
        return HTTPException(status_code=404, detail=str(exc))
    if isinstance(exc, TenantKnowledgeConflictError):
        return HTTPException(status_code=409, detail=str(exc))
    if isinstance(exc, TenantKnowledgeValidationError):
        return HTTPException(status_code=422, detail=str(exc))
    if isinstance(exc, TenantKnowledgeUnavailableError):
        return HTTPException(status_code=503, detail="Enterprise AI is temporarily unavailable.")
    raise HTTPException(status_code=500, detail="Tenant knowledge operation failed.")


async def _invalidate_mutation_caches(identity: TenantIdentity) -> None:
    try:
        await enterprise_chat_service.invalidate_tenant(identity.tenant_id)
    except RedisError:
        logger.exception(
            "Enterprise chat cache invalidation failed after data mutation."
        )
    try:
        await service.invalidate_overview_cache(identity.tenant_id)
    except ValueError:
        logger.exception(
            "Dashboard overview cache invalidation failed after data mutation."
        )


@router.get("/overview", response_model=TenantOverview)
async def get_overview(
    refresh: bool = Query(default=False),
    identity: TenantIdentity = Depends(_identity),
):
    role = _require_view_access(identity, "overview")
    try:
        if refresh:
            await service.invalidate_overview_cache(identity.tenant_id)
        overview = TenantOverview.model_validate(
            await service.overview(identity)
        )
        if not identity_can_access(identity, "legal-entities"):
            overview.counts.legal_entities = 0
        if not identity_can_access(identity, "opportunities"):
            overview.counts.investment_opportunities = 0
        return overview
    except TenantKnowledgeError as exc:
        raise _error(exc) from exc


@router.get("/executive/brief", response_model=ExecutiveBriefWorkspace)
async def get_executive_brief(identity: TenantIdentity = Depends(_identity)):
    _require_view_access(identity, "executive-brief")
    try:
        return await service.executive_brief(identity)
    except TenantKnowledgeError as exc:
        raise _error(exc) from exc


@router.get("/executive/investment-pipeline", response_model=InvestmentPipelineWorkspace)
async def get_investment_pipeline(identity: TenantIdentity = Depends(_identity)):
    _require_view_access(identity, "investment-pipeline")
    try:
        return await service.investment_pipeline(identity)
    except TenantKnowledgeError as exc:
        raise _error(exc) from exc


@router.get(
    "/executive/investment-pipeline/{opportunity_id}",
    response_model=InvestmentOpportunityDetail,
)
async def get_investment_opportunity_detail(
    opportunity_id: UUID,
    identity: TenantIdentity = Depends(_identity),
):
    _require_view_access(identity, "investment-pipeline")
    try:
        return await service.investment_opportunity_detail(
            identity, opportunity_id
        )
    except TenantKnowledgeError as exc:
        raise _error(exc) from exc


@router.get(
    "/executive/project-performance",
    response_model=ProjectPerformanceWorkspace,
)
async def get_project_performance(identity: TenantIdentity = Depends(_identity)):
    _require_view_access(identity, "project-performance")
    try:
        return await service.project_performance(identity)
    except TenantKnowledgeError as exc:
        raise _error(exc) from exc


@router.get(
    "/executive/project-performance/{project_id}/profiles",
    response_model=ProjectCustomerProfilePage,
)
async def get_project_customer_profiles(
    project_id: UUID,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    search: str | None = Query(default=None, max_length=200),
    profile_kind: str | None = Query(
        default=None, pattern="^(lead|customer)$"
    ),
    identity: TenantIdentity = Depends(_identity),
):
    _require_view_access(identity, "project-performance")
    try:
        return await service.project_customer_profiles(
            identity,
            project_id,
            page=page,
            page_size=page_size,
            search=search,
            profile_kind=profile_kind,
        )
    except TenantKnowledgeError as exc:
        raise _error(exc) from exc


@router.get("/customer-profiles", response_model=CustomerProfilePage)
async def get_customer_profiles(
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    search: str | None = Query(default=None, max_length=200),
    profile_kind: str | None = Query(
        default=None,
        pattern="^(customer|lead|partner|employee|anonymous)$",
    ),
    profile_status: str | None = Query(
        default=None,
        pattern="^(active|inactive|archived|blocked)$",
    ),
    identity: TenantIdentity = Depends(_identity),
):
    _require_view_access(identity, "customer-profiles")
    try:
        return await service.customer_profiles(
            identity,
            page=page,
            page_size=page_size,
            search=search,
            profile_kind=profile_kind,
            profile_status=profile_status,
        )
    except TenantKnowledgeError as exc:
        raise _error(exc) from exc


@router.post(
    "/customer-profiles",
    response_model=dict[str, Any],
    status_code=201,
)
async def create_customer_profile(
    payload: CustomerProfileCreateRequest,
    identity: TenantIdentity = Depends(_identity),
):
    _require_view_access(
        identity, "customer-profiles", action="manage"
    )
    try:
        result = await service.create_customer_profile(
            identity, payload.model_dump()
        )
        await _invalidate_mutation_caches(identity)
        return result
    except TenantKnowledgeError as exc:
        raise _error(exc) from exc


@router.post(
    "/customer-profiles/import",
    response_model=DataImportResult,
)
async def import_customer_profiles(
    file: UploadFile = File(...),
    identity: TenantIdentity = Depends(_identity),
):
    _require_view_access(
        identity, "customer-profiles", action="manage"
    )
    try:
        result = await service.import_customer_profiles(
            identity, file.filename or "import", await file.read()
        )
        await _invalidate_mutation_caches(identity)
        return result
    except TenantKnowledgeError as exc:
        raise _error(exc) from exc


@router.get(
    "/customer-profiles/{cdp_profile_id}",
    response_model=CustomerProfileDetail,
)
async def get_customer_profile_detail(
    cdp_profile_id: Annotated[str, Path(min_length=1, max_length=50)],
    identity: TenantIdentity = Depends(_identity),
):
    _require_view_access(identity, "customer-profiles")
    try:
        return await service.customer_profile_detail(identity, cdp_profile_id)
    except TenantKnowledgeError as exc:
        raise _error(exc) from exc


@router.patch("/customer-profiles/{cdp_profile_id}")
async def update_customer_profile(
    cdp_profile_id: Annotated[str, Path(min_length=1, max_length=50)],
    payload: CustomerProfileUpdateRequest,
    identity: TenantIdentity = Depends(_identity),
):
    _require_view_access(
        identity, "customer-profiles", action="manage"
    )
    try:
        result = await service.update_customer_profile(
            identity,
            cdp_profile_id,
            payload.model_dump(exclude_unset=True),
        )
        await _invalidate_mutation_caches(identity)
        return result
    except TenantKnowledgeError as exc:
        raise _error(exc) from exc


@router.delete(
    "/customer-profiles/{cdp_profile_id}",
    status_code=204,
)
async def delete_customer_profile(
    cdp_profile_id: Annotated[str, Path(min_length=1, max_length=50)],
    payload: CustomerProfileDeleteRequest,
    identity: TenantIdentity = Depends(_identity),
):
    _require_view_access(
        identity, "customer-profiles", action="manage"
    )
    try:
        await service.delete_customer_profile(identity, cdp_profile_id)
        await _invalidate_mutation_caches(identity)
    except TenantKnowledgeError as exc:
        raise _error(exc) from exc


@router.get(
    "/legal-entities/{entity_id}/relationships",
    response_model=LegalEntityRelationshipSummary,
)
async def get_legal_entity_relationships(
    entity_id: UUID,
    identity: TenantIdentity = Depends(_identity),
):
    _require_view_access(identity, "legal-entities")
    try:
        return await service.legal_entity_relationships(identity, entity_id)
    except TenantKnowledgeError as exc:
        raise _error(exc) from exc


@router.get("/resources/{resource}", response_model=PaginatedRecords)
async def list_resources(
    resource: str,
    request: Request,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
    search: str | None = Query(default=None, max_length=200),
    identity: TenantIdentity = Depends(_identity),
):
    _require_view_access(identity, resource)
    filters = {
        key: value
        for key, value in request.query_params.items()
        if key not in {"page", "page_size", "search", "sid"}
    }
    try:
        return await service.list_records(
            identity,
            resource,
            page=page,
            page_size=page_size,
            search=search,
            filters=filters,
        )
    except TenantKnowledgeError as exc:
        raise _error(exc) from exc


@router.get("/resources/{resource}/{record_id}")
async def get_resource(
    resource: str,
    record_id: UUID,
    identity: TenantIdentity = Depends(_identity),
):
    _require_view_access(identity, resource)
    try:
        return await service.get_record(identity, resource, record_id)
    except TenantKnowledgeError as exc:
        raise _error(exc) from exc


@router.get("/resources/metrics/{metric_id}/related-reports")
async def get_metric_related_reports(
    metric_id: UUID,
    identity: TenantIdentity = Depends(_identity),
):
    _require_view_access(identity, "metrics")
    try:
        return await service.metric_related_reports(identity, metric_id)
    except TenantKnowledgeError as exc:
        raise _error(exc) from exc


@router.post(
    "/resources/{resource}",
    response_model=dict[str, Any],
    status_code=201,
)
async def create_resource(
    resource: str,
    payload: dict[str, Any],
    identity: TenantIdentity = Depends(_identity),
):
    if resource == "knowledge-sources":
        _require_source_manage_access(identity)
    else:
        _require_view_access(identity, resource, action="manage")
    try:
        result = await service.create_record(identity, resource, payload)
        await _invalidate_mutation_caches(identity)
        return result
    except TenantKnowledgeError as exc:
        raise _error(exc) from exc


@router.patch(
    "/resources/{resource}/{record_id}",
    response_model=dict[str, Any],
)
async def update_resource(
    resource: str,
    record_id: UUID,
    payload: dict[str, Any],
    identity: TenantIdentity = Depends(_identity),
):
    if resource == "knowledge-sources":
        _require_source_manage_access(identity)
    else:
        _require_view_access(identity, resource, action="manage")
    try:
        result = await service.update_record(
            identity, resource, record_id, payload
        )
        await _invalidate_mutation_caches(identity)
        return result
    except TenantKnowledgeError as exc:
        raise _error(exc) from exc


@router.delete(
    "/resources/{resource}/{record_id}",
    status_code=204,
)
async def delete_resource(
    resource: str,
    record_id: UUID,
    identity: TenantIdentity = Depends(_identity),
):
    if resource == "knowledge-sources":
        _require_source_manage_access(identity)
    else:
        _require_view_access(identity, resource, action="manage")
    try:
        await service.delete_record(identity, resource, record_id)
        await _invalidate_mutation_caches(identity)
    except TenantKnowledgeError as exc:
        raise _error(exc) from exc


@router.post(
    "/resources/{resource}/import",
    response_model=DataImportResult,
)
async def import_resources(
    resource: str,
    file: UploadFile = File(...),
    identity: TenantIdentity = Depends(_identity),
):
    if resource == "knowledge-sources":
        _require_source_manage_access(identity)
    else:
        _require_view_access(identity, resource, action="manage")
    try:
        result = await service.import_records(
            identity, resource, file.filename or "import", await file.read()
        )
        await _invalidate_mutation_caches(identity)
        return result
    except TenantKnowledgeError as exc:
        raise _error(exc) from exc


@router.post(
    "/knowledge-sources/{source_id}/governance",
    response_model=GovernanceTransitionResult,
)
async def transition_knowledge_source(
    source_id: UUID,
    payload: GovernanceTransitionRequest,
    identity: TenantIdentity = Depends(_identity),
):
    if payload.action in {
        GovernanceAction.APPROVE,
        GovernanceAction.REJECT,
    }:
        _require_source_approval_access(identity)
    else:
        _require_source_manage_access(identity)
    try:
        result = await service.transition_source(
            identity,
            source_id,
            action=payload.action,
            reason=payload.reason,
            visibility_scope=payload.visibility_scope,
            expected_updated_at=payload.expected_updated_at,
        )
        try:
            await chat_response_cache.invalidate_places()
        except RedisError:
            logger.exception(
                "Knowledge governance cache invalidation failed after persistence."
            )
        try:
            await enterprise_chat_service.invalidate_tenant(identity.tenant_id)
        except RedisError:
            logger.exception(
                "Enterprise chat cache invalidation failed after persistence."
            )
        try:
            await service.invalidate_overview_cache(identity.tenant_id)
        except RedisError:
            logger.exception(
                "Dashboard overview cache invalidation failed after persistence."
            )
        return result
    except TenantKnowledgeError as exc:
        raise _error(exc) from exc


@router.post("/knowledge-sources/{source_id}/retry", status_code=202)
async def retry_knowledge_ingestion(
    source_id: UUID,
    identity: TenantIdentity = Depends(_identity),
):
    _require_source_manage_access(identity)
    try:
        result = await service.retry_ingestion(identity, source_id)
        try:
            await chat_response_cache.invalidate_places()
        except RedisError:
            logger.exception(
                "Knowledge retry cache invalidation failed after persistence."
            )
        try:
            await enterprise_chat_service.invalidate_tenant(identity.tenant_id)
        except RedisError:
            logger.exception(
                "Enterprise chat cache invalidation failed after ingestion retry."
            )
        try:
            await service.invalidate_overview_cache(identity.tenant_id)
        except RedisError:
            logger.exception(
                "Dashboard overview cache invalidation failed after ingestion retry."
            )
        return result
    except TenantKnowledgeError as exc:
        raise _error(exc) from exc


@router.post(
    "/knowledge-sources/upload",
    response_model=dict[str, Any],
    status_code=202,
)
async def upload_knowledge_source(
    file: UploadFile = File(...),
    metadata: str | None = Form(default=None),
    identity: TenantIdentity = Depends(_identity),
):
    _require_source_manage_access(identity)
    try:
        parsed_metadata: dict[str, Any] = {}
        if metadata:
            try:
                raw_metadata = json.loads(metadata)
            except json.JSONDecodeError as exc:
                raise TenantKnowledgeValidationError(
                    "metadata must be a JSON object."
                ) from exc
            if not isinstance(raw_metadata, dict):
                raise TenantKnowledgeValidationError(
                    "metadata must be a JSON object."
                )
            parsed_metadata = raw_metadata
        content = await file.read(MAX_KNOWLEDGE_UPLOAD_BYTES + 1)
        result = await service.upload_knowledge_source(
            identity,
            file.filename or "upload",
            file.content_type,
            content,
            parsed_metadata,
        )
        await _invalidate_mutation_caches(identity)
        return result
    except TenantKnowledgeError as exc:
        raise _error(exc) from exc


@router.get("/knowledge-sources/{source_id}/ingestion-status")
async def get_knowledge_ingestion_status(
    source_id: UUID,
    identity: TenantIdentity = Depends(_identity),
):
    _require_view_access(identity, "knowledge-sources")
    try:
        return await service.ingestion_status(identity, source_id)
    except TenantKnowledgeError as exc:
        raise _error(exc) from exc


@router.get("/knowledge-sources/{source_id}/ingestion-events")
async def knowledge_source_ingestion_events(
    source_id: UUID,
    identity: TenantIdentity = Depends(_identity),
):
    _require_view_access(identity, "knowledge-sources")
    try:
        initial = await service.ingestion_status(identity, source_id)
    except TenantKnowledgeError as exc:
        raise _error(exc) from exc
    initial_work_run = initial.get("work_run") or {}
    expected_work_run_id = (
        str(initial_work_run["id"]) if initial_work_run.get("id") else None
    )

    async def event_stream():
        last_event: str | None = None
        yield "retry: 3000\n\n"
        try:
            async with subscribe_knowledge_ingestion_events(
                str(source_id)
            ) as (client, subscription):
                stored = await client.get(
                    knowledge_ingestion_source_event_key(str(source_id))
                )
                if stored:
                    event = decode_knowledge_ingestion_event(
                        stored, str(source_id)
                    )
                    if (
                        expected_work_run_id is None
                        or event["work_run_id"] == expected_work_run_id
                    ):
                        encoded = json.dumps(event, separators=(",", ":"))
                        last_event = encoded
                        yield f"data: {encoded}\n\n"
                        if event["status"] in {"active", "failed"}:
                            return
                next_db_poll = asyncio.get_running_loop().time()
                while True:
                    message = await subscription.get_message(timeout=0.5)
                    if message is not None:
                        event = decode_knowledge_ingestion_event(
                            message["data"], str(source_id)
                        )
                        if (
                            expected_work_run_id is not None
                            and event["work_run_id"] != expected_work_run_id
                        ):
                            continue
                        encoded = json.dumps(event, separators=(",", ":"))
                        if encoded != last_event:
                            last_event = encoded
                            yield f"data: {encoded}\n\n"
                        if event["status"] in {"active", "failed"}:
                            return
                        continue
                    now = asyncio.get_running_loop().time()
                    if now < next_db_poll:
                        yield ": keep-alive\n\n"
                        continue
                    next_db_poll = now + 3
                    status = await service.ingestion_status(identity, source_id)
                    work_run = status.get("work_run") or {}
                    event = {
                        "source_id": str(source_id),
                        "status": status["status"],
                        "chunk_count": status["chunk_count"],
                        "work_run_id": (
                            str(work_run["id"]) if work_run.get("id") else None
                        ),
                    }
                    if status["latest_error"]:
                        event["error"] = status["latest_error"]
                    external_run_id = work_run.get("external_run_id")
                    if (
                        status["status"] not in {"active", "failed"}
                        and external_run_id
                    ):
                        try:
                            event["dagster_status"] = await asyncio.to_thread(
                                get_knowledge_ingestion_dagster_status,
                                str(external_run_id),
                            )
                        except Exception:
                            logger.exception(
                                "Dagster status fallback failed for source %s",
                                source_id,
                            )
                    encoded = json.dumps(event, separators=(",", ":"))
                    if encoded != last_event:
                        last_event = encoded
                        yield f"data: {encoded}\n\n"
                    if status["status"] in {"active", "failed"}:
                        return
        except RedisError:
            logger.exception(
                "Redis ingestion events unavailable for source %s; "
                "streaming database/Dagster status.",
                source_id,
            )
            while True:
                status = await service.ingestion_status(identity, source_id)
                event = {
                    "source_id": str(source_id),
                    "status": status["status"],
                    "chunk_count": status["chunk_count"],
                    "work_run": status["work_run"],
                    "error": status["latest_error"],
                }
                external_run_id = (
                    (status.get("work_run") or {}).get("external_run_id")
                )
                if (
                    status["status"] not in {"active", "failed"}
                    and external_run_id
                ):
                    try:
                        event["dagster_status"] = await asyncio.to_thread(
                            get_knowledge_ingestion_dagster_status,
                            str(external_run_id),
                        )
                    except Exception:
                        logger.exception(
                            "Dagster status fallback failed for source %s",
                            source_id,
                        )
                yield f"data: {json.dumps(event, separators=(',', ':'), default=str)}\n\n"
                if status["status"] in {"active", "failed"}:
                    return
                await asyncio.sleep(3)

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.post("/enterprise-chat", response_model=EnterpriseChatResponse)
async def enterprise_chat(
    payload: EnterpriseChatRequest,
    identity: TenantIdentity = Depends(_identity),
):
    _require_view_access(identity, "enterprise-chat")
    try:
        return await enterprise_chat_service.answer(
            identity,
            payload.question,
            payload.language,
            payload.agent_type,
            payload.role,
            payload.source_ids,
            payload.question_id,
        )
    except TenantKnowledgeError as exc:
        raise _error(exc) from exc


@router.get("/enterprise-chat/questions")
async def enterprise_questions(
    identity: TenantIdentity = Depends(_identity),
):
    _require_view_access(identity, "enterprise-chat")
    role = cast(ExecutiveRole, identity.roles[0])
    try:
        return await enterprise_chat_service.question_catalog(identity, role)
    except (TenantKnowledgeError, RedisError, ValueError) as exc:
        if isinstance(exc, TenantKnowledgeError):
            raise _error(exc) from exc
        logger.warning("Enterprise question preferences unavailable: %s", exc)
        raise HTTPException(
            status_code=503,
            detail="Executive question preferences are temporarily unavailable.",
        ) from exc


@router.put("/enterprise-chat/questions/preferences")
async def update_enterprise_question_preferences(
    payload: ExecutiveQuestionPreferences,
    identity: TenantIdentity = Depends(_identity),
):
    _require_view_access(identity, "enterprise-chat")
    role = cast(ExecutiveRole, identity.roles[0])
    try:
        return await enterprise_chat_service.save_question_preferences(
            identity, role, payload
        )
    except TenantKnowledgeError as exc:
        raise _error(exc) from exc
    except (RedisError, ValueError) as exc:
        logger.warning("Enterprise question preferences unavailable: %s", exc)
        raise HTTPException(
            status_code=503,
            detail="Executive question preferences are temporarily unavailable.",
        ) from exc
