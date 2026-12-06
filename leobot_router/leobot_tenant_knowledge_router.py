from typing import Annotated
from uuid import UUID
import logging

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from redis.exceptions import RedisError

from leoai.chat_response_cache import ChatResponseCache
from leoai.tenant_knowledge_models import (
    EnterpriseChatRequest,
    EnterpriseChatResponse,
    GovernanceTransitionRequest,
    GovernanceTransitionResult,
    ExecutiveBriefWorkspace,
    InvestmentOpportunityDetail,
    InvestmentPipelineWorkspace,
    PaginatedRecords,
    ProjectPerformanceWorkspace,
    TenantIdentity,
    TenantOverview,
)
from leoai.tenant_knowledge_errors import (
    TenantKnowledgeConflictError,
    TenantKnowledgeError,
    TenantKnowledgeNotFoundError,
    TenantKnowledgeUnavailableError,
    TenantKnowledgeValidationError,
)
from leoai.tenant_knowledge_service import EnterpriseChatService, TenantKnowledgeService
from leobot_router.leobot_admin_router import require_authenticated_admin


router = APIRouter(
    prefix="/api/v1/tenant-knowledge",
    tags=["tenant-knowledge"],
)
service = TenantKnowledgeService()
enterprise_chat_service = EnterpriseChatService()
chat_response_cache = ChatResponseCache()
logger = logging.getLogger(__name__)


def _identity(principal: dict = Depends(require_authenticated_admin)) -> TenantIdentity:
    return TenantIdentity(
        tenant_id=principal["tenant_id"],
        subject=principal["subject"],
        authentication_provider="development"
        if principal.get("development") else "keycloak",
        roles=principal["roles"],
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


@router.get("/overview", response_model=TenantOverview)
async def get_overview(identity: TenantIdentity = Depends(_identity)):
    try:
        return await service.overview(identity)
    except TenantKnowledgeError as exc:
        raise _error(exc) from exc


@router.get("/executive/brief", response_model=ExecutiveBriefWorkspace)
async def get_executive_brief(identity: TenantIdentity = Depends(_identity)):
    try:
        return await service.executive_brief(identity)
    except TenantKnowledgeError as exc:
        raise _error(exc) from exc


@router.get("/executive/investment-pipeline", response_model=InvestmentPipelineWorkspace)
async def get_investment_pipeline(identity: TenantIdentity = Depends(_identity)):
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
    try:
        return await service.project_performance(identity)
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
    filters = {
        key: value
        for key, value in request.query_params.items()
        if key not in {"page", "page_size", "search"}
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
    try:
        return await service.get_record(identity, resource, record_id)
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
        return result
    except TenantKnowledgeError as exc:
        raise _error(exc) from exc


@router.post("/knowledge-sources/{source_id}/retry")
async def retry_knowledge_ingestion(
    source_id: UUID,
    identity: TenantIdentity = Depends(_identity),
):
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
        return result
    except TenantKnowledgeError as exc:
        raise _error(exc) from exc


@router.post("/enterprise-chat", response_model=EnterpriseChatResponse)
async def enterprise_chat(
    payload: EnterpriseChatRequest,
    identity: TenantIdentity = Depends(_identity),
):
    try:
        return await enterprise_chat_service.answer(
            identity,
            payload.question,
            payload.language,
            payload.agent_type,
        )
    except TenantKnowledgeError as exc:
        raise _error(exc) from exc
