from typing import Annotated, Any, Literal, cast
from uuid import UUID
import asyncio
from datetime import datetime, timezone
import json
import logging
import time
import uuid
from urllib.parse import urlencode

from pydantic import BaseModel, Field, field_validator
from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Path,
    Query,
    Request,
    Response,
    UploadFile,
)
from fastapi.responses import StreamingResponse, Response as FastAPIResponse
from redis.exceptions import RedisError
from leobot_apps.main_config import (
    RATE_LIMIT_MAX_MESSAGES,
    RATE_LIMIT_WINDOW_SECONDS,
    REDIS_CLIENT,
)

from leoai.infrastructure.cache.chat import ChatResponseCache
from leoai.enterprise.models import (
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
    ManagementActionCreateRequest,
    ManagementActionUpdateRequest,
    InvestmentOpportunityDetail,
    InvestmentPipelineWorkspace,
    PaginatedRecords,
    ProjectPerformanceWorkspace,
    ProjectCustomerProfilePage,
    PublicKnowledgeChatRequest,
    PublicKnowledgeChatResponse,
    DataImportResult,
    LegalEntityRelationshipSummary,
    TenantIdentity,
    TenantOverview,
    ExecutiveRole,
    identity_can_access,
    normalize_executive_role,
)
from leoai.enterprise.knowledge_governance import (
    KnowledgeSourceGovernancePolicy,
)
from leoai.enterprise.errors import (
    TenantKnowledgeConflictError,
    TenantKnowledgeError,
    TenantKnowledgeNotFoundError,
    TenantKnowledgePermissionError,
    TenantKnowledgeUnavailableError,
    TenantKnowledgeValidationError,
)
from leoai.enterprise.authorization import (
    ScopedAccessPolicy,
)
from leoai.enterprise.service import EnterpriseChatService, TenantKnowledgeService
from leoai.knowledge.documents import MAX_KNOWLEDGE_UPLOAD_BYTES
from leoai.public_share import qr_png
from leoai.knowledge.ingestion.dagster import (
    get_knowledge_ingestion_dagster_status,
)
from leoai.knowledge.ingestion.events import (
    knowledge_ingestion_source_event_key,
    decode_knowledge_ingestion_event,
    subscribe_knowledge_ingestion_events,
)
from leobot_router.leobot_admin_router import (
    _active_executive_permissions,
    require_authenticated_admin,
    require_user_admin,
)


router = APIRouter(
    prefix="/api/v1/tenant-knowledge",
    tags=["tenant-knowledge"],
)
public_knowledge_router = APIRouter(
    prefix="/api/v1/public/knowledge",
    tags=["public-knowledge"],
)
service = TenantKnowledgeService()
enterprise_chat_service = EnterpriseChatService()
chat_response_cache = ChatResponseCache()
logger = logging.getLogger(__name__)

PUBLIC_KNOWLEDGE_RATE_LIMIT_SCRIPT = """
local window_start = ARGV[1] - ARGV[2]
redis.call('ZREMRANGEBYSCORE', KEYS[1], 0, window_start)
if redis.call('ZCARD', KEYS[1]) >= tonumber(ARGV[3]) then
    return 0
end
redis.call('ZADD', KEYS[1], ARGV[1], ARGV[4])
redis.call('EXPIRE', KEYS[1], ARGV[5])
return 1
"""


def _public_knowledge_rate_limit(request: Request) -> None:
    now_ms = int(time.time() * 1000)
    client_id = (
        request.client.host
        if request.client and request.client.host
        else "unknown"
    )
    key = f"public_knowledge_chat_rate_limit:{client_id}"
    try:
        allowed = REDIS_CLIENT.eval(
            PUBLIC_KNOWLEDGE_RATE_LIMIT_SCRIPT,
            1,
            key,
            now_ms,
            RATE_LIMIT_WINDOW_SECONDS * 1000,
            RATE_LIMIT_MAX_MESSAGES,
            f"{now_ms}:{uuid.uuid4().hex}",
            RATE_LIMIT_WINDOW_SECONDS,
        )
    except Exception as exc:
        logger.exception("Public knowledge rate-limit store unavailable.")
        raise HTTPException(
            status_code=503,
            detail="Public document chat is temporarily unavailable.",
        ) from exc
    if not allowed:
        raise HTTPException(
            status_code=429,
            detail="Too many public document questions.",
            headers={"Retry-After": str(RATE_LIMIT_WINDOW_SECONDS)},
        )


def _public_knowledge_tenant(value: str) -> str:
    tenant_id = value.strip()
    if (
        not tenant_id
        or len(tenant_id) > 50
        or not all(
            character.isalnum() or character in "-_"
            for character in tenant_id
        )
    ):
        raise TenantKnowledgeValidationError("Invalid public tenant.")
    return tenant_id


def _public_knowledge_slug(value: str) -> str:
    slug = value.strip().lower()
    if (
        not slug
        or len(slug) > 120
        or not all(
            character.isalnum() or character in "-_"
            for character in slug
        )
    ):
        raise TenantKnowledgeValidationError("Invalid public source slug.")
    return slug


@public_knowledge_router.get("/{public_slug}")
async def get_public_knowledge_source(
    public_slug: str,
    tenant: Annotated[str, Query(max_length=50)],
    response: Response,
):
    response.headers["Cache-Control"] = (
        "no-store, no-cache, must-revalidate"
    )
    response.headers["Pragma"] = "no-cache"
    try:
        source = await service.public_knowledge_source(
            _public_knowledge_tenant(tenant),
            _public_knowledge_slug(public_slug),
        )
        return {
            key: value
            for key, value in source.items()
            if key != "chunks"
        }
    except TenantKnowledgeError as exc:
        raise _error(exc) from exc


@public_knowledge_router.get("/{public_slug}/qr.png")
async def get_public_knowledge_qr(
    public_slug: str,
    request: Request,
    tenant: Annotated[str, Query(max_length=50)],
):
    try:
        source = await service.public_knowledge_source(
            _public_knowledge_tenant(tenant),
            _public_knowledge_slug(public_slug),
        )
        if not source.get("qr_enabled"):
            raise TenantKnowledgeNotFoundError(
                "QR sharing is disabled for this knowledge source."
            )
        target = (
            str(request.base_url).rstrip("/")
            + f"/knowledge/{public_slug}"
        )
        target = f"{target}?{urlencode({'tenant': tenant})}"
        return FastAPIResponse(
            qr_png(target),
            media_type="image/png",
            headers={"Cache-Control": "public, max-age=300"},
        )
    except TenantKnowledgeError as exc:
        raise _error(exc) from exc


@public_knowledge_router.post(
    "/{public_slug}/chat",
    response_model=PublicKnowledgeChatResponse,
    dependencies=[Depends(_public_knowledge_rate_limit)],
)
async def chat_with_public_knowledge(
    public_slug: str,
    payload: PublicKnowledgeChatRequest,
    tenant: Annotated[str, Query(max_length=50)],
):
    try:
        return await enterprise_chat_service.public_document_answer(
            _public_knowledge_tenant(tenant),
            _public_knowledge_slug(public_slug),
            payload.question,
            payload.language,
        )
    except TenantKnowledgeError as exc:
        raise _error(exc) from exc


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


def _require_source_manage_access(identity: TenantIdentity) -> None:
    _require_view_access(identity, "knowledge-sources", action="manage")
    if not KnowledgeSourceGovernancePolicy(identity).can_review:
        raise HTTPException(
            status_code=403,
            detail="This role cannot manage knowledge sources.",
        )


class AccessGrantCreateRequest(BaseModel):
    principal_type: Literal["user", "role"] = "user"
    principal_subject: str | None = Field(default=None, max_length=255)
    resource_type: str = Field(min_length=1, max_length=50)
    resource_id: UUID | None = None
    resource_key: str | None = Field(default=None, max_length=255)
    legal_entity_code: str | None = Field(default=None, max_length=100)
    project_id: UUID | None = None
    role: ExecutiveRole
    permissions: list[str] = Field(min_length=1, max_length=10)
    valid_until: datetime | None = None

    @field_validator("principal_subject")
    @classmethod
    def clean_principal_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Value cannot be blank.")
        return cleaned

    @field_validator("role")
    @classmethod
    def normalize_grant_role(cls, value: str) -> ExecutiveRole:
        normalized = normalize_executive_role(value)
        if normalized is None:
            raise ValueError("Unknown executive role.")
        return normalized

    @field_validator("valid_until")
    @classmethod
    def future_expiry(cls, value: datetime | None) -> datetime | None:
        if value is not None and value <= datetime.now(timezone.utc):
            raise ValueError("valid_until must be in the future.")
        return value


def _require_grant_admin(principal: dict) -> dict:
    if principal.get("active_dashboard_role") not in {
        "Super Admin",
        "CEO / Executive",
    }:
        raise HTTPException(
            status_code=403,
            detail="Only Super Admin and CEO / Executive can manage grants.",
        )
    return principal


@router.get("/access-grants")
async def list_access_grants(
    principal_subject: str | None = Query(default=None, max_length=255),
    principal: dict = Depends(require_user_admin),
):
    _require_grant_admin(principal)
    try:
        return await service.list_access_grants(
            principal["tenant_id"], principal_subject
        )
    except TenantKnowledgeError as exc:
        raise _error(exc) from exc


@router.post("/access-grants", status_code=201)
async def create_access_grant(
    payload: AccessGrantCreateRequest,
    principal: dict = Depends(require_user_admin),
):
    _require_grant_admin(principal)
    try:
        resource_type, permissions = ScopedAccessPolicy.validate_grant(
            payload.resource_type, payload.permissions
        )
        if payload.principal_type == "role":
            principal_subject = f"role:{payload.role}"
        elif not payload.principal_subject:
            raise HTTPException(
                status_code=422,
                detail="principal_subject is required for a user grant.",
            )
        elif payload.principal_subject.startswith("role:"):
            raise HTTPException(
                status_code=422,
                detail="User grants cannot use a role-group principal.",
            )
        else:
            principal_subject = payload.principal_subject
        row = await service.create_access_grant(
            principal["tenant_id"],
            actor_subject=principal["subject"],
            principal_type=payload.principal_type,
            principal_subject=principal_subject,
            resource_type=resource_type,
            resource_id=payload.resource_id,
            resource_key=payload.resource_key,
            legal_entity_code=payload.legal_entity_code,
            project_id=payload.project_id,
            role=payload.role,
            permissions=permissions,
            valid_until=payload.valid_until,
        )
        service.access_policy.invalidate(
            principal["tenant_id"], principal_subject
        )
        try:
            await enterprise_chat_service.invalidate_tenant(
                principal["tenant_id"]
            )
        except RedisError:
            logger.exception(
                "Enterprise chat cache invalidation failed after grant creation."
            )
        return row
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except TenantKnowledgeError as exc:
        raise _error(exc) from exc


@router.delete("/access-grants/{grant_id}", status_code=204)
async def revoke_access_grant(
    grant_id: UUID,
    principal: dict = Depends(require_user_admin),
):
    _require_grant_admin(principal)
    try:
        grant = next(
            (
                item
                for item in await service.list_access_grants(
                    principal["tenant_id"]
                )
                if item["id"] == grant_id
            ),
            None,
        )
        if grant is None:
            raise HTTPException(status_code=404, detail="Grant not found.")
        revoked = await service.revoke_access_grant(
            principal["tenant_id"], grant_id, principal["subject"]
        )
        if not revoked:
            raise HTTPException(status_code=409, detail="Grant is already revoked.")
        service.access_policy.invalidate(
            principal["tenant_id"], str(grant["principal_subject"])
        )
        try:
            await enterprise_chat_service.invalidate_tenant(
                principal["tenant_id"]
            )
        except RedisError:
            logger.exception(
                "Enterprise chat cache invalidation failed after grant revocation."
            )
    except HTTPException:
        raise
    except TenantKnowledgeError as exc:
        raise _error(exc) from exc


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


@router.post("/executive/management-actions")
async def create_management_action(
    payload: ManagementActionCreateRequest,
    identity: TenantIdentity = Depends(_identity),
):
    _require_view_access(identity, "executive-brief", action="manage")
    try:
        return await service.create_management_action(identity, payload)
    except TenantKnowledgeError as exc:
        raise _error(exc) from exc


@router.patch("/executive/management-actions/{action_id}")
async def update_management_action(
    action_id: UUID,
    payload: ManagementActionUpdateRequest,
    identity: TenantIdentity = Depends(_identity),
):
    _require_view_access(identity, "executive-brief", action="manage")
    try:
        return await service.update_management_action(identity, action_id, payload)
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
                    work_run_progress = work_run.get("progress")
                    if isinstance(work_run_progress, int):
                        event["progress"] = work_run_progress
                        if work_run_progress >= 70:
                            event["phase"] = "embed"
                        elif work_run_progress >= 10:
                            event["phase"] = "extract"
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
        args = (
            identity,
            payload.question,
            payload.language,
            payload.agent_type,
            payload.role,
            payload.source_ids,
            payload.question_id,
        )
        if payload.data_source_ids:
            return await enterprise_chat_service.answer(
                *args, data_source_ids=payload.data_source_ids
            )
        return await enterprise_chat_service.answer(*args)
    except TenantKnowledgeError as exc:
        raise _error(exc) from exc


@router.get("/enterprise-chat/sources")
async def enterprise_chat_sources(
    response: Response,
    identity: TenantIdentity = Depends(_identity),
):
    _require_view_access(identity, "enterprise-chat")
    response.headers["Cache-Control"] = (
        "private, no-store, no-cache, must-revalidate"
    )
    response.headers["Pragma"] = "no-cache"
    try:
        data_sources = [
            {
                "id": f"data:{source_id}",
                "kind": "data",
                "data_source_id": source_id,
                **{
                    key: value
                    for key, value in definition.items()
                    if key not in {"entities", "resources", "view"}
                },
            }
            for source_id, definition in (
                enterprise_chat_service.DATA_SOURCE_CATALOG.items()
            )
            if identity_can_access(identity, definition["view"])
        ]
        documents: list[dict[str, Any]] = []
        if identity_can_access(identity, "knowledge-sources"):
            page_number = 1
            while True:
                page = await service.list_records(
                    identity,
                    "knowledge-sources",
                    page=page_number,
                    page_size=100,
                    filters={
                        "status": "active",
                        "approval_status": "approved",
                    },
                )
                documents.extend(
                    {**item, "kind": "document"}
                    for item in page.items
                )
                if not getattr(page, "has_next", False):
                    break
                page_number += 1
        return {
            "items": [*data_sources, *documents],
            "data_source_count": len(data_sources),
            "document_source_count": len(documents),
        }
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
