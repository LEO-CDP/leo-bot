import os
import time
import json
import logging
import secrets
import asyncio
import urllib3
import httpx
from pydantic import BaseModel, Field, field_validator
from psycopg import Error as PsycopgError
from redis.exceptions import RedisError
from uuid6 import uuid7
from dotenv import load_dotenv
from fastapi import APIRouter, Depends, Query, Request, HTTPException, Header
from fastapi.responses import HTMLResponse, RedirectResponse, JSONResponse
from fastapi.templating import Jinja2Templates
from fastapi_keycloak import FastAPIKeycloak
from fastapi_keycloak.exceptions import KeycloakError
from leobot_apps.main_config import (
    HOSTNAME,
    LEOBOT_DEV_MODE,
    REDIS_CLIENT,
    TEMPLATES_DIR,
)
from leoai.dashboard_user_service import DashboardUserService
from leoai.dashboard_auth import EXECUTIVE_ROLE_ORDER
from leoai.tenant_knowledge_models import (
    ExecutiveRole,
    default_executive_permissions,
    normalize_executive_permissions,
    normalize_executive_role,
)

# ------------------------------------------------------------------------------
# Setup & Config
# ------------------------------------------------------------------------------
logger = logging.getLogger("leobot-admin")
load_dotenv(override=True)

router = APIRouter()
templates = Jinja2Templates(directory=TEMPLATES_DIR)
dashboard_user_service = DashboardUserService()

keycloak_enabled = os.getenv("KEYCLOAK_ENABLED", "false").lower() in {"true", "1", "yes"}
verify_ssl = os.getenv("KEYCLOAK_VERIFY_SSL", "true").lower() not in {"false", "0", "no"}
admin_role = os.getenv("KEYCLOAK_ADMIN_ROLE", "leo-admin").strip() or "leo-admin"
tenant_claim = os.getenv("KEYCLOAK_TENANT_CLAIM", "tenant_id").strip() or "tenant_id"
admin_session_ttl_seconds = 30 * 60


def _dashboard_response(request: Request, context: dict) -> HTMLResponse:
    nonce = secrets.token_urlsafe(24)
    csp = (
        "default-src 'self'; "
        "base-uri 'self'; "
        "connect-src 'self' https://cdn.jsdelivr.net; "
        "frame-src 'self' https://www.google.com https://maps.google.com; "
        "frame-ancestors 'none'; "
        "form-action 'self'; "
        "img-src 'self' data: https:; "
        "font-src 'self' https://cdn.jsdelivr.net; "
        "style-src 'self' 'nonce-{nonce}' https://cdn.jsdelivr.net; "
        "script-src 'self' 'nonce-{nonce}' https://cdn.jsdelivr.net"
    ).format(nonce=nonce)
    return templates.TemplateResponse(
        request,
        "admin/dashboard.html",
        {
            **context,
            "csp_nonce": nonce,
            "role_permissions": {
                role: default_executive_permissions(role)
                for role in EXECUTIVE_ROLE_ORDER
            },
        },
        headers={
            "Content-Security-Policy": csp,
            "Referrer-Policy": "same-origin",
            "X-Content-Type-Options": "nosniff",
            "X-Frame-Options": "DENY",
        },
    )

if not verify_ssl:
    urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

keycloak_openid = None

# ------------------------------------------------------------------------------
# Keycloak Initialization (FIXED)
# ------------------------------------------------------------------------------
if keycloak_enabled:
    try:
        # --- FIX START ---
        # Load the client secret from the environment.
        # This is required for a "confidential client" (Client authentication: On).
        client_secret = os.getenv("KEYCLOAK_CLIENT_SECRET")
        if not client_secret:
            # Fail fast if the secret is missing, as Keycloak will reject auth.
            raise ValueError("KEYCLOAK_CLIENT_SECRET is not set in environment.")
        # --- FIX END ---
        
        # This lambda prevents the library from trying to get an admin token,
        # which we don't need for this simple OpenID Connect flow.
        FastAPIKeycloak._get_admin_token = lambda *_, **__: None
        
        keycloak_openid = FastAPIKeycloak(
            server_url=os.getenv("KEYCLOAK_URL"),
            realm=os.getenv("KEYCLOAK_REALM"),
            client_id=os.getenv("KEYCLOAK_CLIENT_ID"),
            callback_uri=os.getenv("KEYCLOAK_CALLBACK_URL"),
            ssl_verification=verify_ssl,
            timeout=10,
            
            # --- FIX ---
            # Pass the loaded secret to the constructor.
            # Setting this to None (as before) makes it a "public client"
            # and will cause a mismatch with Keycloak's settings.
            client_secret=client_secret,
            # --- END FIX ---
            
            admin_client_secret=None,
        )
        
        # Updated log message to reflect the correct client type
        logger.info("✅ Keycloak initialized (confidential client + Redis mode).")
        
    except Exception as e:
        logger.exception(f"❌ Keycloak initialization failed: {e}")
else:
    logger.warning("🚫 Keycloak disabled via environment.")

# ------------------------------------------------------------------------------
# Redis session helpers
# ------------------------------------------------------------------------------
def create_redis_session(user_info: dict, token: dict) -> str:
    """Store user info + token in Redis, return session ID."""
    session_id = f"sid:{uuid7()}"
    data = json.dumps(
        {"user": user_info, "token": token, "timestamp": int(time.time())}
    )
    REDIS_CLIENT.setex(session_id, admin_session_ttl_seconds, data)
    logger.info(f"💾 Created Redis session {session_id} for {user_info.get('preferred_username')}")
    return session_id


def get_session_from_redis(session_id: str):
    """Retrieve session data and refresh the inactivity timeout."""
    data = REDIS_CLIENT.get(session_id)
    if not data:
        return None
    REDIS_CLIENT.expire(session_id, admin_session_ttl_seconds)
    return json.loads(data)


def _session_id_from_headers(
    sid: str | None = None, authorization: str | None = None
) -> str | None:
    if sid:
        return sid
    if not authorization:
        return None
    scheme, separator, token = authorization.partition(" ")
    if separator and scheme.casefold() == "bearer" and token.strip():
        return token.strip()
    return None


def _user_roles(user: dict) -> set[str]:
    roles: set[str] = set()
    realm_access = user.get("realm_access")
    if isinstance(realm_access, dict):
        realm_roles = realm_access.get("roles")
        if isinstance(realm_roles, list):
            roles.update(role for role in realm_roles if isinstance(role, str))
    resource_access = user.get("resource_access")
    if isinstance(resource_access, dict):
        for client in resource_access.values():
            if not isinstance(client, dict):
                continue
            client_roles = client.get("roles")
            if isinstance(client_roles, list):
                roles.update(role for role in client_roles if isinstance(role, str))
    direct_roles = user.get("roles")
    if isinstance(direct_roles, list):
        roles.update(role for role in direct_roles if isinstance(role, str))
    return roles


def _dashboard_executive_roles(principal: dict) -> list[str]:
    available = {
        role
        for value in principal["roles"]
        if (role := normalize_executive_role(value)) is not None
    }
    return [
        role for role in EXECUTIVE_ROLE_ORDER if role in available
    ]


def _active_executive_role(
    principal: dict,
    requested_role: str | None,
) -> str | None:
    available = _dashboard_executive_roles(principal)
    if not available:
        return None
    if requested_role:
        normalized = normalize_executive_role(requested_role)
        if normalized not in available:
            raise HTTPException(
                status_code=403,
                detail="The selected executive role is not available.",
            )
        return normalized
    return next(
        role for role in EXECUTIVE_ROLE_ORDER if role in available
    )


def _active_executive_permissions(
    principal: dict,
    requested_role: str | None,
) -> tuple[str, dict[str, dict[str, bool]]]:
    role = _active_executive_role(principal, requested_role)
    if role is None:
        raise HTTPException(status_code=403, detail="An executive role is required.")
    configured = principal.get("permissions")
    if configured is None:
        configured = principal.get("user", {}).get("dashboard_permissions")
    try:
        permissions = normalize_executive_permissions(role, configured)
    except ValueError as exc:
        raise HTTPException(
            status_code=403, detail="Invalid dashboard permission configuration."
        ) from exc
    return role, permissions


def require_authenticated_admin(
    sid: str | None = Query(None),
    authorization: str | None = Header(None),
) -> dict:
    """Require an authorized SSO user and return a tenant-bound principal."""
    if LEOBOT_DEV_MODE:
        session_id = _session_id_from_headers(sid, authorization)
        if not session_id:
            raise HTTPException(status_code=401, detail="Admin login is required.")
        session = get_session_from_redis(session_id)
        if not session or not isinstance(session.get("user"), dict):
            raise HTTPException(status_code=401, detail="Invalid or expired admin session.")
        user = session["user"]
        roles = _user_roles(user)
        if admin_role not in roles:
            raise HTTPException(status_code=403, detail="Admin role is required.")
        tenant_id = user.get("tenant_id")
        subject = user.get("sub") or user.get("preferred_username")
        if (
            not isinstance(tenant_id, str)
            or not tenant_id.strip()
            or not isinstance(subject, str)
            or not subject.strip()
        ):
            raise HTTPException(status_code=403, detail="Invalid development principal.")
        return {
            "session_id": session_id,
            "user": user,
            "subject": subject.strip(),
            "tenant_id": tenant_id.strip(),
            "roles": sorted(roles),
            "permissions": user.get("dashboard_permissions"),
            "development": True,
        }
    if keycloak_openid is None:
        raise HTTPException(status_code=503, detail="Admin SSO is not configured.")
    session_id = _session_id_from_headers(sid, authorization)
    if not session_id:
        raise HTTPException(status_code=401, detail="Admin login is required.")
    session = get_session_from_redis(session_id)
    if not session or not isinstance(session.get("user"), dict):
        raise HTTPException(status_code=401, detail="Invalid or expired admin session.")
    user = session["user"]
    if admin_role not in _user_roles(user):
        raise HTTPException(status_code=403, detail="Admin role is required.")
    principal_tenant = user.get(tenant_claim)
    if not isinstance(principal_tenant, str) or not principal_tenant.strip():
        raise HTTPException(
            status_code=403,
            detail=f"Authenticated principal is missing required claim '{tenant_claim}'.",
        )
    subject = user.get("sub") or user.get("preferred_username") or user.get("email")
    if not isinstance(subject, str) or not subject.strip():
        raise HTTPException(status_code=403, detail="Authenticated principal has no subject.")
    return {
        "session_id": session_id,
        "user": user,
        "subject": subject.strip(),
        "tenant_id": principal_tenant.strip(),
        "roles": sorted(_user_roles(user)),
        "permissions": user.get("dashboard_permissions"),
    }


def require_user_admin(
    request: Request,
    principal: dict = Depends(require_authenticated_admin),
) -> dict:
    active_role, permissions = _active_executive_permissions(
        principal,
        request.headers.get("x-dashboard-role"),
    )
    if not permissions.get("user-management", {}).get("manage"):
        raise HTTPException(
            status_code=403,
            detail=f"{active_role} cannot manage dashboard users.",
        )
    return {**principal, "active_dashboard_role": active_role}


def _validate_user_assignment(
    principal: dict,
    target_role: ExecutiveRole,
    permissions: dict[str, dict[str, bool]],
) -> None:
    actor_role = principal["active_dashboard_role"]
    target_roles = {
        "Super Admin": set(EXECUTIVE_ROLE_ORDER),
        "CEO / Executive": set(EXECUTIVE_ROLE_ORDER) - {"Super Admin"},
        "HR": set(EXECUTIVE_ROLE_ORDER) - {
            "Super Admin",
            "CEO / Executive",
            "IT & Security",
        },
        "IT & Security": {
            "IT & Security",
            "Office Administration",
            "Business Partner",
        },
    }
    allowed_roles = target_roles.get(actor_role, set())
    if target_role not in allowed_roles:
        raise HTTPException(
            status_code=403,
            detail=f"{actor_role} cannot assign the {target_role} role.",
        )
    if actor_role in {"HR", "IT & Security"}:
        defaults = normalize_executive_permissions(target_role, permissions)
        if defaults != default_executive_permissions(target_role):
            raise HTTPException(
                status_code=422,
                detail=(
                    f"{actor_role} must use the default permission preset "
                    f"for {target_role}."
                ),
            )



async def get_user_info_from_token(access_token: str) -> dict:
    """
    Fetch user info via Keycloak's REST API using httpx,
    with verbose debugging for troubleshooting Keycloak and network issues.
    """
    realm = os.getenv("KEYCLOAK_REALM")
    server_url = os.getenv("KEYCLOAK_URL")
    userinfo_url = f"{server_url}/realms/{realm}/protocol/openid-connect/userinfo"
    headers = {"Authorization": f"Bearer {access_token}"}

    logger.debug(f"[SSO] Fetching user info from: {userinfo_url}")
    logger.debug(f"[SSO] Using access token prefix: {access_token[:20]}...")

    try:
        async with httpx.AsyncClient(verify=verify_ssl, timeout=10) as client:
            resp = await client.get(userinfo_url, headers=headers)

        logger.debug(f"[SSO] HTTP status: {resp.status_code}")
        logger.debug(f"[SSO] Raw response: {resp.text}")

        if resp.status_code == 200:
            data = resp.json()
            logger.info(f"[SSO] ✅ Retrieved user info for: {data.get('preferred_username')}")
            return data
        elif resp.status_code == 401:
            logger.error(f"[SSO] ❌ Unauthorized: invalid or expired access token")
        else:
            logger.error(f"[SSO] ❌ Unexpected response {resp.status_code}: {resp.text}")
        return {}

    except httpx.TimeoutException:
        logger.exception("[SSO] ⏱️ Timeout while contacting Keycloak userinfo endpoint")
        return {}
    except httpx.RequestError as e:
        logger.exception(f"[SSO] 🌐 Network error: {e}")
        return {}
    except json.JSONDecodeError:
        logger.exception("[SSO] 🧩 Failed to decode JSON from Keycloak response")
        return {}
    except Exception as e:
        logger.exception(f"[SSO] ⚠️ Unexpected error while fetching user info: {e}")
        return {}


class DashboardLoginRequest(BaseModel):
    tenant_id: str = Field(min_length=1, max_length=50)
    username: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=1, max_length=256)

    @field_validator("tenant_id", "username")
    @classmethod
    def require_nonblank_text(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Value cannot be blank.")
        return cleaned


class DashboardUserCreateRequest(BaseModel):
    display_name: str = Field(min_length=1, max_length=200)
    email: str = Field(min_length=3, max_length=320)
    username: str = Field(min_length=1, max_length=100)
    role: str
    password: str = Field(min_length=8, max_length=256)
    permissions: dict[str, dict[str, bool]] = Field(default_factory=dict)

    @field_validator("role")
    @classmethod
    def normalize_role(cls, value: str) -> ExecutiveRole:
        normalized = normalize_executive_role(value)
        if normalized is None:
            raise ValueError("Unknown dashboard role.")
        return normalized

    @field_validator("display_name", "email", "username")
    @classmethod
    def require_nonblank_text(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Value cannot be blank.")
        return cleaned


class DashboardUserUpdateRequest(BaseModel):
    display_name: str = Field(min_length=1, max_length=200)
    email: str = Field(min_length=3, max_length=320)
    role: str
    is_active: bool
    password: str | None = Field(default=None, min_length=8, max_length=256)
    permissions: dict[str, dict[str, bool]] = Field(default_factory=dict)

    @field_validator("role")
    @classmethod
    def normalize_role(cls, value: str) -> ExecutiveRole:
        normalized = normalize_executive_role(value)
        if normalized is None:
            raise ValueError("Unknown dashboard role.")
        return normalized

    @field_validator("display_name", "email")
    @classmethod
    def require_nonblank_text(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Value cannot be blank.")
        return cleaned


@router.get("/admin/login", response_class=HTMLResponse)
async def admin_login_page(request: Request):
    if not LEOBOT_DEV_MODE:
        if keycloak_openid is not None:
            return RedirectResponse(url="/_leoai/sso/login")
        return HTMLResponse(status_code=503, content="Admin SSO is not configured.")
    return templates.TemplateResponse(
        request,
        "admin/login.html",
        {
            "request": request,
            "timestamp": int(time.time()),
            "tenant_id": os.getenv("LEO_DEFAULT_TENANT_ID", "enterprise_demo"),
        },
    )


@router.post("/admin/login")
async def admin_login(payload: DashboardLoginRequest):
    if not LEOBOT_DEV_MODE:
        raise HTTPException(status_code=404, detail="Local login is disabled.")
    try:
        user = await asyncio.to_thread(
            dashboard_user_service.authenticate,
            payload.tenant_id,
            payload.username,
            payload.password,
        )
    except PsycopgError:
        logger.exception("Dashboard login database lookup failed.")
        raise HTTPException(
            status_code=503, detail="Dashboard login is temporarily unavailable."
        ) from None
    if user is None:
        raise HTTPException(status_code=401, detail="Invalid username or password.")
    role = normalize_executive_role(user["role"])
    if role is None:
        raise HTTPException(status_code=403, detail="Dashboard role is invalid.")
    permissions = normalize_executive_permissions(
        role,
        user.get("permissions"),
    )
    try:
        session_id = create_redis_session(
            {
                "sub": f"local:{user['id']}",
                "preferred_username": user["username"],
                "name": user["display_name"],
                "email": user["email"],
                "tenant_id": user["tenant_id"],
                "auth_provider": "local",
                "realm_access": {"roles": [admin_role, role]},
                "dashboard_permissions": permissions,
            },
            {"auth_provider": "local"},
        )
    except RedisError:
        logger.exception("Dashboard login session creation failed.")
        raise HTTPException(
            status_code=503, detail="Dashboard sessions are temporarily unavailable."
        ) from None
    default_view = next(
        (
            view
            for view in ("enterprise-chat", "overview", "user-management")
            if permissions.get(view, {}).get("view")
        ),
        "overview",
    )
    return {"redirect": f"/admin?sid={session_id}&view={default_view}"}


@router.get("/api/v1/dashboard-users")
async def list_dashboard_users(
    principal: dict = Depends(require_user_admin),
):
    try:
        return await asyncio.to_thread(
            dashboard_user_service.list_users,
            principal["tenant_id"],
        )
    except PsycopgError:
        logger.exception("Dashboard user listing failed.")
        raise HTTPException(
            status_code=503, detail="User management is temporarily unavailable."
        ) from None


@router.post("/api/v1/dashboard-users", status_code=201)
async def create_dashboard_user(
    payload: DashboardUserCreateRequest,
    principal: dict = Depends(require_user_admin),
):
    _validate_user_assignment(principal, payload.role, payload.permissions)
    try:
        return await asyncio.to_thread(
            dashboard_user_service.create_user,
            principal["tenant_id"],
            payload.display_name.strip(),
            payload.email.strip().lower(),
            payload.username.strip(),
            payload.role,
            payload.password,
            payload.permissions,
        )
    except PsycopgError as exc:
        logger.warning("Dashboard user creation failed: %s", exc)
        if exc.sqlstate == "23505":
            raise HTTPException(
                status_code=409, detail="Username or email is already in use."
            ) from None
        raise HTTPException(
            status_code=503, detail="User management is temporarily unavailable."
        ) from None
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.patch("/api/v1/dashboard-users/{user_id}")
async def update_dashboard_user(
    user_id: int,
    payload: DashboardUserUpdateRequest,
    principal: dict = Depends(require_user_admin),
):
    _validate_user_assignment(principal, payload.role, payload.permissions)
    try:
        return await asyncio.to_thread(
            dashboard_user_service.update_user,
            principal["tenant_id"],
            user_id,
            payload.display_name.strip(),
            payload.email.strip().lower(),
            payload.role,
            payload.is_active,
            payload.password,
            payload.permissions,
            principal["user"].get("preferred_username", ""),
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except PsycopgError as exc:
        logger.warning("Dashboard user update failed: %s", exc)
        if exc.sqlstate == "23505":
            raise HTTPException(
                status_code=409, detail="Email is already in use."
            ) from None
        raise HTTPException(
            status_code=503, detail="User management is temporarily unavailable."
        ) from None
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


# ------------------------------------------------------------------------------
# Routes
# ------------------------------------------------------------------------------
@router.get("/_leoai/is-admin-ready", response_class=JSONResponse)
async def is_ready():
    """Simple Keycloak health indicator."""
    return {"ok": keycloak_openid is not None}


# ------------------------------------------------------------------------------
# Authenticated Routes
# ------------------------------------------------------------------------------
if keycloak_openid:

    
    @router.get("/_leoai/sso/error", response_class=HTMLResponse)
    async def sso_error(
        request: Request,
        error: str = Query("unknown", description="Error type from Keycloak or SSO flow"),
        description: str = Query("", description="Optional error details"),
    ):
        """Display or return structured SSO error information."""
        # Mapping known errors to human-friendly messages
        error_map = {
            "invalid_grant": "Invalid or expired authorization code. Please log in again.",
            "unauthorized_client": "The Keycloak client configuration is invalid or missing permissions.",
            "userinfo_fetch_failed": "Unable to retrieve user profile from Keycloak.",
            "server_error": "Internal server error during SSO callback.",
            "unknown": "An unknown SSO error occurred.",
        }

        message = error_map.get(error, error_map["unknown"])
        logger.warning(f"🔁 SSO error occurred: {error} → {message}")

        # Detect if request is API (e.g. AJAX/fetch) or browser
        accept = request.headers.get("accept", "")
        if "application/json" in accept:
            return JSONResponse(
                status_code=400,
                content={
                    "error": error,
                    "message": message,
                    "description": description,
                    "timestamp": int(time.time()),
                },
            )

        # Browser request → render simple error page
        context = {
            "request": request,
            "error": error,
            "message": message,
            "description": description,
            "timestamp": int(time.time()),
        }
        return templates.TemplateResponse(request, "admin/sso_error.html", context, status_code=400)
    
    @router.get("/_leoai/sso/login")
    async def login():
        """Redirect to Keycloak login page."""
        return RedirectResponse(url=keycloak_openid.login_uri)
    

    @router.get("/_leoai/sso/callback", response_class=HTMLResponse)
    async def sso_callback(
        request: Request,
        code: str | None = Query(None),
        session_state: str | None = Query(None),
        error: str | None = Query(None),
        error_description: str | None = Query(None),
        iss: str | None = Query(None),
        logout: str | None = Query(None),
    ):
        """
        Handle Keycloak callback, store session in Redis, and redirect.
        Supports both successful and error responses from Keycloak.
        """
        
        # 1. check logout first
        if logout == 'true':
            logger.error("[SSO] Logout OK!")
            return RedirectResponse(
                url=f"/admin?_t={int(time.time())}",
                status_code=303,
            )

        # 2. Handle error from Keycloak (e.g., expired, invalid, unavailable)
        if error:
            logger.warning(f"[SSO] Callback error: {error} → {error_description}")
            # Redirect user to your existing error page with full details
            return RedirectResponse(
                url=f"/_leoai/sso/error?error={error}&description={error_description or ''}",
                status_code=303,
            )

        # 3. Validate required parameters
        if not code or not session_state:
            logger.error("[SSO] Missing required params in callback (code/session_state).")
            return RedirectResponse(
                url="/_leoai/sso/error?error=invalid_grant&description=Missing+authorization+parameters",
                status_code=303,
            )
        
        try:
            # 4. Exchange authorization code for token
            token = keycloak_openid.exchange_authorization_code(
                session_state=session_state, code=code
            )
            access_token = token.access_token
            token_data = token.model_dump()

            # 5. Retrieve user info
            user_info = await get_user_info_from_token(access_token)
            if not user_info:
                logger.error("[SSO] Failed to fetch user info after successful token exchange.")
                return RedirectResponse(
                    url="/_leoai/sso/error?error=userinfo_fetch_failed",
                    status_code=303,
                )

            # 6. Create Redis session
            session_id = create_redis_session(user_info, token_data)

            # 7. Redirect to admin
            return RedirectResponse(
                url=f"/admin?sid={session_id}&view=enterprise-chat",
                status_code=303,
            )

        except KeycloakError as e:
            logger.error(f"[SSO] Token exchange failed: {e}")
            return RedirectResponse(url="/_leoai/sso/error?error=invalid_grant", status_code=303)

        except Exception as e:
            logger.exception(f"[SSO] Unexpected callback error: {e}")
            return RedirectResponse(url="/_leoai/sso/error?error=server_error", status_code=303)


    @router.get("/dashboard", response_class=HTMLResponse)
    @router.get("/admin", response_class=HTMLResponse)
    async def admin_panel(
        request: Request,
        sid: str = None,
        authorization: str = Header(None),
    ):
        """Render admin dashboard using Redis session."""
        if LEOBOT_DEV_MODE:
            session_id = sid or (
                authorization.split("Bearer ")[-1] if authorization else None
            )
            if not session_id:
                return RedirectResponse(url="/admin/login", status_code=303)
            try:
                principal = require_authenticated_admin(
                    sid=session_id,
                    authorization=None,
                )
            except HTTPException:
                return RedirectResponse(url="/admin/login?expired=true", status_code=303)
            context = {
                "request": request,
                "HOSTNAME": HOSTNAME,
                "LEOBOT_DEV_MODE": True,
                "timestamp": int(time.time()),
                "user": principal["user"],
                "session_id": principal["session_id"],
                "tenant_id": principal["tenant_id"],
                "executive_roles": _dashboard_executive_roles(principal),
                "user_permissions": _active_executive_permissions(
                    principal, None
                )[1],
            }
            return _dashboard_response(request, context)
        
        # Allow session ID to be passed as a query param (after login)
        # or as a Bearer token (for API calls)
        session_id = sid or (authorization.split("Bearer ")[-1] if authorization else None)
        
        if not session_id:
            # No session ID, must log in.
            return RedirectResponse(url="/_leoai/sso/login")

        session_data = get_session_from_redis(session_id)
        if not session_data:
            # Session ID is invalid or expired.
            return RedirectResponse(url="/_leoai/sso/login?expired=true")

        user = session_data["user"]
        if admin_role not in _user_roles(user):
            raise HTTPException(status_code=403, detail="Admin role is required.")
        if not isinstance(user.get(tenant_claim), str) or not user.get(tenant_claim, "").strip():
            raise HTTPException(
                status_code=403,
                detail=f"Authenticated principal is missing required claim '{tenant_claim}'.",
            )
        context = {
            "request": request,
            "HOSTNAME": HOSTNAME,
            "LEOBOT_DEV_MODE": LEOBOT_DEV_MODE,
            "timestamp": int(time.time()),
            "user": {
                "username": user.get("preferred_username"),
                "email": user.get("email"),
                "name": user.get("name"),
            },
            # Pass the session ID to the template so it can be used for API calls
            "session_id": session_id,
            "tenant_id": user.get(tenant_claim),
            "executive_roles": _dashboard_executive_roles({
                "roles": sorted(_user_roles(user)),
                "permissions": user.get("dashboard_permissions"),
            }),
            "user_permissions": normalize_executive_permissions(
                _active_executive_role(
                    {
                        "roles": sorted(_user_roles(user)),
                    },
                    None,
                ),
                user.get("dashboard_permissions"),
            ),
        }
        return _dashboard_response(request, context)

    @router.get("/_leoai/sso/me", response_class=JSONResponse)
    async def get_me(principal: dict = Depends(require_authenticated_admin)):
        """Return current user info based on Redis session."""
        return {
            "user": principal["user"],
            "session_id": principal["session_id"],
            "tenant_id": principal["tenant_id"],
            "roles": principal["roles"],
            "permissions": principal.get("permissions"),
        }

    @router.get("/_leoai/sso/logout")
    async def logout(request: Request, sid: str = None, authorization: str = Header(None)):
        """
        Invalidate Redis session AND logout from Keycloak (global SSO logout).
        """
        session_id = sid or (authorization.split("Bearer ")[-1] if authorization else None)
        keycloak_url = os.getenv("KEYCLOAK_URL")
        realm = os.getenv("KEYCLOAK_REALM")
        client_id = os.getenv("KEYCLOAK_CLIENT_ID")
        logout_callback_url = os.getenv("KEYCLOAK_CALLBACK_URL") + "?logout=true"

        # 1. Clear local Redis session
        if session_id:
            REDIS_CLIENT.delete(session_id)
            logger.info(f"🗑️ Session {session_id} invalidated locally.")

        # 2. Build Keycloak logout URL (end_session_endpoint)
        # Keycloak’s standard endpoint:
        #   /realms/{realm}/protocol/openid-connect/logout
        logout_url = (
            f"{keycloak_url}/realms/{realm}/protocol/openid-connect/logout"
            f"?client_id={client_id}&post_logout_redirect_uri={logout_callback_url}"
        )

        # Optional: If you stored the user's refresh_token in Redis, send it for full revocation:
        # logout_url += f"&refresh_token={refresh_token}"

        logger.info(f"🔒 Redirecting user to Keycloak logout at: {logout_url}")

        # 3. Redirect the browser to Keycloak for global logout
        return RedirectResponse(url=logout_url, status_code=303)



# ------------------------------------------------------------------------------
# Fallback if Keycloak disabled
# ------------------------------------------------------------------------------
else:

    @router.get("/dashboard", response_class=HTMLResponse)
    @router.get("/admin", response_class=HTMLResponse)
    async def admin_panel_disabled(request: Request):
        if LEOBOT_DEV_MODE:
            session_id = request.query_params.get("sid")
            if not session_id:
                return RedirectResponse(url="/admin/login", status_code=303)
            try:
                principal = require_authenticated_admin(
                    sid=session_id,
                    authorization=None,
                )
            except HTTPException:
                return RedirectResponse(url="/admin/login?expired=true", status_code=303)
            return _dashboard_response(
                request,
                {
                    "request": request,
                    "HOSTNAME": HOSTNAME,
                    "LEOBOT_DEV_MODE": True,
                    "timestamp": int(time.time()),
                    "user": principal["user"],
                    "session_id": principal["session_id"],
                    "tenant_id": principal["tenant_id"],
                    "executive_roles": _dashboard_executive_roles(principal),
                    "user_permissions": _active_executive_permissions(
                        principal, None
                    )[1],
                },
            )
        return HTMLResponse(
            """
            <!doctype html><html lang="en"><head><meta charset="utf-8">
            <title>Admin unavailable</title></head><body>
            <main><h1>Admin SSO unavailable</h1>
            <p>Keycloak must be configured before this dashboard can be used.</p></main>
            </body></html>
            """,
            status_code=503,
        )

    @router.get("/_leoai/sso/login")
    async def login_disabled():
        return JSONResponse(status_code=503, content={"error": "Keycloak not configured"})

    @router.get("/_leoai/sso/me", response_class=JSONResponse)
    async def get_me_disabled():
        return JSONResponse(status_code=503, content={"error": "Keycloak not configured"})

    @router.get("/_leoai/dev/me", response_class=JSONResponse)
    async def get_development_me(
        principal: dict = Depends(require_authenticated_admin),
    ):
        if LEOBOT_DEV_MODE:
            return {
                "user": principal["user"],
                "session_id": principal["session_id"],
                "tenant_id": principal["tenant_id"],
                "roles": principal["roles"],
                "development": True,
            }
        raise HTTPException(status_code=404)

    @router.get("/_leoai/sso/logout")
    async def logout_disabled(sid: str | None = None):
        if sid:
            REDIS_CLIENT.delete(sid)
        if LEOBOT_DEV_MODE:
            return RedirectResponse(url="/admin/login", status_code=303)
        return RedirectResponse(url="/")