import logging
import re
from pathlib import Path
from urllib.parse import urlencode

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse

from leobot_apps.main_config import RESOURCES_DIR
from leoai.infrastructure.database import DEFAULT_TENANT_ID

logger = logging.getLogger("leobot-assets")

router = APIRouter()
ICONS_DIR = Path(RESOURCES_DIR) / "icons"
SURVEY_MARKDOWN_DIR = Path(RESOURCES_DIR) / "markdown"
SURVEY_FORM_PATTERN = re.compile(
    r"[A-Za-z0-9][A-Za-z0-9._-]*\.md",
    re.IGNORECASE,
)


def serve_file(path: Path, media_type: str, name: str):
    """Helper to safely serve static asset files."""
    if path.exists():
        return FileResponse(path, media_type=media_type)
    logger.warning(f"⚠️ Missing asset: {name} at {path}")
    return JSONResponse(status_code=404, content={"error": f"{name} not found"})


@router.get("/survey", response_class=HTMLResponse)
async def survey(
    request: Request,
    form: str = Query("leobot-survey.md", max_length=255),
):
    """Render a survey using a Markdown form from the resources directory."""
    if SURVEY_FORM_PATTERN.fullmatch(form) is None:
        raise HTTPException(status_code=400, detail="Invalid survey form.")

    form_path = SURVEY_MARKDOWN_DIR / form
    if (
        not form_path.is_file()
        or form_path.resolve().parent != SURVEY_MARKDOWN_DIR.resolve()
    ):
        raise HTTPException(status_code=404, detail="Survey form not found.")

    survey_url = request.url_for("resources", path=f"markdown/{form}")
    return request.app.state.templates.TemplateResponse(
        request,
        "survey/preview.html",
        {
            "survey_id": form_path.stem,
            "survey_url": survey_url.path,
        },
    )


@router.get("/survey/{code}", response_class=HTMLResponse)
async def published_survey(
    request: Request,
    code: str,
):
    if (
        not code
        or len(code) > 120
        or not all(character.isalnum() or character in "-_" for character in code)
    ):
        raise HTTPException(status_code=400, detail="Invalid survey code.")
    tenant = request.query_params.get("tenant", DEFAULT_TENANT_ID)
    if not 1 <= len(tenant) <= 50:
        raise HTTPException(status_code=422, detail="Invalid survey tenant.")
    survey_url = request.url_for("resources", path="js/survey.js")
    return request.app.state.templates.TemplateResponse(
        request,
        "survey/preview.html",
        {
            "survey_id": code,
            "survey_api_url": (
                f"/api/v1/public/surveys/{code}?{urlencode({'tenant': tenant})}"
            ),
            "survey_url": str(survey_url.path),
        },
    )


@router.get("/knowledge/{public_slug}", response_class=HTMLResponse)
async def public_knowledge_page(
    request: Request,
    public_slug: str,
):
    if (
        not public_slug
        or len(public_slug) > 120
        or not all(
            character.isalnum() or character in "-_"
            for character in public_slug
        )
    ):
        raise HTTPException(status_code=400, detail="Invalid knowledge source slug.")
    tenant = request.query_params.get("tenant", DEFAULT_TENANT_ID)
    if (
        not 1 <= len(tenant) <= 50
        or not all(
            character.isalnum() or character in "-_"
            for character in tenant
        )
    ):
        raise HTTPException(status_code=422, detail="Invalid tenant.")
    return request.app.state.templates.TemplateResponse(
        request,
        "public/knowledge.html",
        {
            "public_slug": public_slug,
            "public_tenant": tenant,
            "knowledge_api_url": (
                f"/api/v1/public/knowledge/{public_slug}?"
                f"{urlencode({'tenant': tenant})}"
            ),
        },
    )


@router.get("/favicon.ico")
async def favicon():
    """Serve favicon.ico"""
    return serve_file(ICONS_DIR / "favicon.ico", "image/x-icon", "favicon.ico")


@router.get("/apple-touch-icon.png")
async def apple_touch_icon():
    """Serve Apple touch icon (iOS home screen icon)."""
    return serve_file(ICONS_DIR / "apple-touch-icon.png", "image/png", "apple-touch-icon.png")


@router.get("/favicon-32x32.png")
async def favicon_32():
    """Serve 32x32 favicon."""
    return serve_file(ICONS_DIR / "favicon-32x32.png", "image/png", "favicon-32x32.png")


@router.get("/favicon-16x16.png")
async def favicon_16():
    """Serve 16x16 favicon."""
    return serve_file(ICONS_DIR / "favicon-16x16.png", "image/png", "favicon-16x16.png")


@router.get("/site.webmanifest")
async def manifest():
    """Serve web app manifest (for PWA metadata)."""
    return serve_file(ICONS_DIR / "site.webmanifest", "application/manifest+json", "site.webmanifest")
