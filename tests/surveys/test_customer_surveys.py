import asyncio
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from fastapi import FastAPI, HTTPException, Request
from fastapi.testclient import TestClient

from leoai.surveys.parser import (
    SurveyParseError,
    normalize_answers,
    parse_survey_markdown,
)
from leoai.surveys.repository import SurveyRepository
from leoai.surveys.service import SurveyService
from leobot_router import leobot_survey_router as routes
from leobot_router.leobot_admin_router import require_authenticated_admin


MARKDOWN = """# Cost Assessment

> Enterprise requirements.

## Contact

### contact_name. Full name
- type: text
- required: true
- maps_to: respondent_name

### contact_email. Email
- type: email
- required: true
- maps_to: respondent_email

## Requirements

### storage. Storage volume
- type: radio
- required: true
- options:
  - Under 10 GB
  - 10–50 GB

### departments. Departments
- type: checkbox
- required: false
- options:
  - Sales
  - Finance

### budget. Budget
- type: number
- min: 1
- max: 100
"""


def principal():
    return {
        "session_id": "test-session",
        "subject": "admin@example.test",
        "tenant_id": "enterprise",
        "roles": ["leo-admin", "CEO"],
        "permissions": {"surveys": {"view": True, "manage": True}},
    }


def make_client() -> TestClient:
    app = FastAPI()
    app.include_router(routes.management_router)
    app.include_router(routes.public_router)
    app.dependency_overrides[require_authenticated_admin] = principal
    app.dependency_overrides[routes._survey_rate_limit] = lambda: None
    return TestClient(app)


def test_public_survey_rate_limit_allows_50_requests_per_minute(monkeypatch):
    class RateLimitStore:
        def __init__(self):
            self.args = None

        def eval(self, *args):
            self.args = args
            return 1

    store = RateLimitStore()
    monkeypatch.setattr(routes, "REDIS_CLIENT", store)
    monkeypatch.setattr(routes, "SURVEY_RATE_LIMIT_MAX_REQUESTS", 50)
    monkeypatch.setattr(routes, "SURVEY_RATE_LIMIT_WINDOW_SECONDS", 60)
    request = Request({"type": "http", "client": ("127.0.0.1", 12345)})

    routes._survey_rate_limit(request)

    assert store.args[4] == 60_000
    assert store.args[5] == 50
    assert store.args[7] == 60


def test_public_survey_rate_limit_reports_retry_window(monkeypatch):
    class RateLimitStore:
        def eval(self, *args):
            return 0

    monkeypatch.setattr(routes, "REDIS_CLIENT", RateLimitStore())
    monkeypatch.setattr(routes, "SURVEY_RATE_LIMIT_WINDOW_SECONDS", 60)
    request = Request({"type": "http", "client": ("127.0.0.1", 12345)})

    with pytest.raises(HTTPException) as error:
        routes._survey_rate_limit(request)

    assert error.value.status_code == 429
    assert error.value.detail == "Too many survey requests."
    assert error.value.headers == {"Retry-After": "60"}


def test_parse_survey_supports_fields_options_and_profile_mapping():
    schema = parse_survey_markdown(MARKDOWN)

    assert schema["title"] == "Cost Assessment"
    assert schema["description"] == "Enterprise requirements."
    assert len(schema["sections"]) == 2
    questions = schema["sections"][1]["questions"]
    assert questions[0]["id"] == "storage"
    assert questions[0]["options"] == ["Under 10 GB", "10–50 GB"]
    assert schema["sections"][0]["questions"][0]["maps_to"] == "respondent_name"


def test_parse_survey_supports_multiple_fields_in_one_heading():
    schema = parse_survey_markdown("""
# Housing AI Survey

## C. Contact

### C2. Thông tin liên hệ
- type: text
- required: true
- maps_to: respondent_name
- placeholder: Họ và tên

- type: email
- required: true
- maps_to: respondent_email
- placeholder: Email liên hệ

- type: tel
- required: false
- maps_to: respondent_phone
- placeholder: Số điện thoại
""")

    questions = schema["sections"][0]["questions"]
    assert [question["id"] for question in questions] == [
        "respondent_name",
        "respondent_email",
        "respondent_phone",
    ]
    assert [question["type"] for question in questions] == ["text", "email", "tel"]


def test_parse_survey_management_api_accepts_markdown_content():
    response = make_client().post(
        "/api/v1/tenant-knowledge/surveys/parse",
        json={"markdown_content": MARKDOWN},
    )

    assert response.status_code == 200
    assert response.json()["title"] == "Cost Assessment"
    assert len(response.json()["sections"]) == 2


def test_parse_survey_management_api_accepts_markdown_alias():
    response = make_client().post(
        "/api/v1/tenant-knowledge/surveys/parse",
        json={"markdown": MARKDOWN},
    )

    assert response.status_code == 200
    assert response.json()["title"] == "Cost Assessment"


def test_parse_survey_management_api_rejects_empty_markdown():
    response = make_client().post(
        "/api/v1/tenant-knowledge/surveys/parse",
        json={"markdown_content": "   "},
    )

    assert response.status_code == 422
    assert response.json()["detail"]["message"] == "Survey Markdown cannot be empty."


def test_parse_existing_leobot_survey_definition():
    markdown = (
        Path(__file__).parents[2]
        / "resources/markdown/leobot-survey.md"
    ).read_text()

    schema = parse_survey_markdown(markdown)

    assert len(schema["sections"]) == 8
    questions = [
        question
        for section in schema["sections"]
        for question in section["questions"]
    ]
    assert len(questions) == 36
    assert {question["maps_to"] for question in questions if question["maps_to"]} == {
        "company_name",
        "respondent_name",
        "respondent_email",
        "respondent_phone",
    }


def test_public_survey_qr_returns_png(monkeypatch):
    monkeypatch.setattr(
        routes.service,
        "public_survey",
        AsyncMock(return_value={
            "id": uuid4(),
            "code": "cost-assessment",
            "public_slug": "cost-assessment",
            "name": "Cost Assessment",
            "qr_enabled": True,
        }),
    )

    response = make_client().get(
        "/api/v1/public/surveys/cost-assessment/qr.png",
        params={"tenant": "enterprise"},
    )

    assert response.status_code == 200
    assert response.headers["content-type"] == "image/png"
    assert response.content.startswith(b"\x89PNG\r\n\x1a\n")


def test_public_survey_qr_hides_when_disabled(monkeypatch):
    monkeypatch.setattr(
        routes.service,
        "public_survey",
        AsyncMock(return_value={
            "id": uuid4(),
            "code": "cost-assessment",
            "public_slug": "cost-assessment",
            "qr_enabled": False,
        }),
    )

    response = make_client().get(
        "/api/v1/public/surveys/cost-assessment/qr.png",
        params={"tenant": "enterprise"},
    )

    assert response.status_code == 404


@pytest.mark.parametrize(
    ("markdown", "message"),
    [
        (
            MARKDOWN.replace("### contact_email.", "### contact_name."),
            "Duplicate question ID",
        ),
        (
            MARKDOWN.replace("- type: radio", "- type: unsupported"),
            "Unsupported question type",
        ),
        (
            MARKDOWN.replace(
                "  - Under 10 GB", '<script>alert("x")</script>'
            ),
            "Raw HTML is not allowed",
        ),
    ],
)
def test_parser_rejects_invalid_or_unsafe_definitions(markdown, message):
    with pytest.raises(SurveyParseError, match=message):
        parse_survey_markdown(markdown)


def test_parser_rejects_duplicate_h1_and_section_ids():
    with pytest.raises(SurveyParseError, match="exactly one H1"):
        parse_survey_markdown("# One\n# Two")
    with pytest.raises(SurveyParseError, match="Duplicate section ID"):
        parse_survey_markdown("# Survey\n## Contact\n### name. Name\n## Contact\n### email. Email")


def test_answer_normalization_validates_required_fields_and_options():
    schema = parse_survey_markdown(MARKDOWN)
    with pytest.raises(SurveyParseError, match="contact_name is required"):
        normalize_answers(schema, {})

    answers = normalize_answers(
        schema,
        {
            "contact_name": " Ada ",
            "contact_email": "ada@example.test",
            "storage": "10–50 GB",
            "departments": ["Sales"],
            "budget": "50",
        },
    )

    assert answers["contact_name"] == "Ada"
    assert answers["budget"] == 50.0

    with pytest.raises(SurveyParseError, match="invalid option"):
        normalize_answers(
            schema,
            {
                "contact_name": "Ada",
                "contact_email": "ada@example.test",
                "storage": "Unlimited",
            },
        )


def test_schema_contains_tenant_scoped_versioned_survey_tables():
    schema = (
        Path(__file__).parents[2] / "sql_scripts/leo360_schema.sql"
    ).read_text()

    assert "CREATE TABLE IF NOT EXISTS customer_surveys" in schema
    assert "CREATE TABLE IF NOT EXISTS customer_survey_versions" in schema
    assert "CREATE TABLE IF NOT EXISTS customer_survey_responses" in schema
    assert "UNIQUE (tenant_id, survey_id, version)" in schema
    assert "idx_customer_survey_responses_answers" in schema
    assert "'customer_survey_responses'" in schema


def test_public_survey_api_returns_server_side_published_schema(monkeypatch):
    survey_id = uuid4()
    monkeypatch.setattr(
        routes.service,
        "public_survey",
        AsyncMock(
            return_value={
                "id": survey_id,
                "code": "cost-assessment",
                "name": "Cost Assessment",
                "description": "Description",
                "survey_type": "assessment",
                "version": 2,
                "schema": parse_survey_markdown(MARKDOWN),
                "version_id": uuid4(),
            }
        ),
    )

    response = make_client().get(
        "/api/v1/public/surveys/cost-assessment",
        params={"tenant": "enterprise"},
    )

    assert response.status_code == 200
    assert response.json()["version"] == 2
    assert response.json()["schema"]["sections"][0]["questions"][0]["id"] == "contact_name"
    assert response.headers["cache-control"] == (
        "private, no-store, no-cache, must-revalidate"
    )


def test_management_api_uses_survey_permissions(monkeypatch):
    detail = {
        "items": [],
        "total": 0,
        "page": 1,
        "page_size": 20,
        "has_next": False,
    }
    monkeypatch.setattr(
        routes.service,
        "list_surveys",
        AsyncMock(return_value=detail),
    )

    response = make_client().get("/api/v1/tenant-knowledge/surveys")

    assert response.status_code == 200
    assert response.json() == detail
    assert response.headers["cache-control"] == (
        "private, no-store, no-cache, must-revalidate"
    )


def test_submission_infers_profile_fields_for_legacy_schemas():
    schema = parse_survey_markdown(MARKDOWN)
    for section in schema["sections"]:
        for question in section["questions"]:
            question["maps_to"] = None

    survey_id = uuid4()
    version_id = uuid4()
    session_id = uuid4()
    captured = {}

    class Repository:
        async def get_public_survey(self, tenant_id, code):
            assert tenant_id == "enterprise"
            assert code == "cost-assessment"
            return {
                "id": survey_id,
                "code": code,
                "name": "Cost Assessment",
                "description": None,
                "survey_type": "assessment",
                "version": 1,
                "version_id": version_id,
                "schema_json": schema,
            }

        async def submit_session(
            self,
            tenant_id,
            selected_survey_id,
            selected_session_id,
            selected_version_id,
            answers,
            profile_data,
            profile_kind,
            source,
        ):
            captured.update(
                tenant_id=tenant_id,
                survey_id=selected_survey_id,
                session_id=selected_session_id,
                version_id=selected_version_id,
                answers=answers,
                profile_data=profile_data,
                profile_kind=profile_kind,
                source=source,
            )
            return {
                "id": session_id,
                "response_code": "R-TEST",
                "submitted_at": datetime.now(timezone.utc),
            }

    result = asyncio.run(
        SurveyService(repository=Repository()).submit(
            "enterprise",
            "cost-assessment",
            session_id,
            {
                "contact_name": "Ada Lovelace",
                "contact_email": "ada@example.test",
                "storage": "Under 10 GB",
            },
            "public_link",
        )
    )

    assert result.response_id == session_id
    assert captured["profile_data"] == {
        "respondent_name": "Ada Lovelace",
        "respondent_email": "ada@example.test",
        "respondent_phone": None,
        "company_name": None,
    }
    assert captured["profile_kind"] == "lead"
    assert captured["answers"]["storage"] == "Under 10 GB"


def test_survey_list_completion_rate_expression_is_sqlalchemy_clause():
    captured = {}

    class Result:
        def scalar_one(self):
            return 0

        def mappings(self):
            return self

        def __iter__(self):
            return iter(())

    class Transaction:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return False

    class Session:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return False

        def begin(self):
            return Transaction()

        async def execute(self, statement):
            captured.setdefault("statements", []).append(str(statement))
            return Result()

    repository = SurveyRepository(session_factory=lambda: Session())

    import asyncio

    rows, total = asyncio.run(
        repository.list_surveys(
            "enterprise",
            page=1,
            page_size=20,
        )
    )

    assert rows == []
    assert total == 0
    assert any("completion_rate" in statement for statement in captured["statements"])
