import logging
import hmac

import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from leobot_apps.main_config import (
    CORS_ALLOWED_ORIGINS,
    LEOBOT_DEV_MODE,
    RESOURCES_DIR,
    TEMPLATES_DIR,
    leobot_lifespan,
    setup_logging,
)
from leobot_router.leobot_admin_router import keycloak_enabled, router as admin_router
from leobot_router.leobot_assets_router import router as assets_router
from leobot_router.leobot_email_router import router as email_router
from leobot_router.leobot_facebook_router import router as facebook_router
from leobot_router.leobot_knowledge_router import router as knowledge_router
from leobot_router.leobot_main_router import router as main_router
from leobot_router.leobot_survey_router import (
    management_router as survey_management_router,
    public_router as public_survey_router,
)
from leobot_router.leobot_tenant_knowledge_router import (
    public_knowledge_router,
    router as tenant_knowledge_router,
)
from leobot_router.leobot_zalo_router import router as zalo_router


setup_logging()
logger = logging.getLogger("leobot_app")


def create_app() -> FastAPI:
    """Create and configure the LEO Bot FastAPI application."""
    app = FastAPI(lifespan=leobot_lifespan)

    @app.middleware("http")
    async def require_admin_csrf(request, call_next):
        if (
            not LEOBOT_DEV_MODE
            and request.method not in {"GET", "HEAD", "OPTIONS"}
            and request.url.path.startswith("/api/v1/")
            and not request.url.path.startswith("/api/v1/public/")
            and "leobot_admin_session" in request.cookies
        ):
            csrf_cookie = request.cookies.get("leobot_admin_csrf", "")
            csrf_header = request.headers.get("x-csrf-token", "")
            if not csrf_cookie or not csrf_header or not hmac.compare_digest(
                csrf_cookie, csrf_header
            ):
                return JSONResponse(
                    status_code=403,
                    content={"detail": "Invalid CSRF token."},
                )
        return await call_next(request)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=CORS_ALLOWED_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.mount("/resources", StaticFiles(directory=RESOURCES_DIR), name="resources")
    app.state.templates = Jinja2Templates(directory=TEMPLATES_DIR)

    routers = [
        main_router,
        assets_router,
        email_router,
        facebook_router,
        zalo_router,
        knowledge_router,
        survey_management_router,
        public_survey_router,
        public_knowledge_router,
        admin_router,
        tenant_knowledge_router,
    ]
    for router in routers:
        app.include_router(router)

    if keycloak_enabled:
        logger.info("🔐 Keycloak enabled → mounting admin routes.")
    else:
        logger.warning("🚫 Keycloak disabled → admin APIs require development mode.")

    return app


leobot = create_app()


if __name__ == "__main__":
    uvicorn.run(
        "leobot_apps.main_app:leobot",
        host="0.0.0.0",
        port=8888,
        reload=True,
    )
