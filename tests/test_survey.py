from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.testclient import TestClient

from leobot_router.leobot_assets_router import router


RESOURCES_DIR = Path(__file__).parents[1] / "resources"


def make_client() -> TestClient:
    app = FastAPI()
    app.mount(
        "/resources",
        StaticFiles(directory=RESOURCES_DIR),
        name="resources",
    )
    app.state.templates = Jinja2Templates(
        directory=RESOURCES_DIR / "templates"
    )
    app.include_router(router)
    return TestClient(app)


def test_survey_loads_selected_markdown_and_external_javascript():
    response = make_client().get(
        "/survey",
        params={"form": "leobot-survey.md"},
    )

    assert response.status_code == 200
    assert 'data-survey-id="leobot-survey"' in response.text
    assert "/resources/markdown/leobot-survey.md" in response.text
    assert 'src="/resources/js/survey.js"' in response.text
    assert "MARKDOWN PARSER" not in response.text


def test_survey_defaults_to_leobot_form():
    response = make_client().get("/survey")

    assert response.status_code == 200
    assert "/resources/markdown/leobot-survey.md" in response.text


def test_survey_resources_are_publicly_available():
    client = make_client()

    markdown = client.get("/resources/markdown/leobot-survey.md")
    javascript = client.get("/resources/js/survey.js")

    assert markdown.status_code == 200
    assert markdown.text.startswith("# LEO BOT")
    assert javascript.status_code == 200
    assert "async function initSurvey()" in javascript.text


def test_survey_rejects_form_paths_and_non_markdown_files():
    client = make_client()

    traversal = client.get("/survey", params={"form": "../leobot-survey.md"})
    non_markdown = client.get("/survey", params={"form": "survey.js"})

    assert traversal.status_code == 400
    assert non_markdown.status_code == 400


def test_survey_returns_not_found_for_missing_form():
    response = make_client().get(
        "/survey",
        params={"form": "missing-survey.md"},
    )

    assert response.status_code == 404


def test_published_survey_page_uses_public_api():
    response = make_client().get(
        "/survey/cost-assessment",
        params={"tenant": "enterprise"},
    )

    assert response.status_code == 200
    assert (
        'data-survey-api-url="/api/v1/public/surveys/cost-assessment?tenant=enterprise"'
        in response.text
    )
    assert 'data-survey-url="/resources/js/survey.js"' in response.text


def test_published_survey_rejects_invalid_codes():
    response = make_client().get("/survey/not%2Fallowed")

    assert response.status_code in {400, 404}
