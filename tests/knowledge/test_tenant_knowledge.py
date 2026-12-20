from contextlib import asynccontextmanager
from datetime import datetime, timezone
from io import BytesIO
import json
from pathlib import Path
import re
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, Mock
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from openpyxl import Workbook
from pydantic import ValidationError
from sqlalchemy.dialects import postgresql
from sqlalchemy.dialects.postgresql.asyncpg import PGDialect_asyncpg

from leoai.enterprise.models import (
    CustomerProfileCreateRequest,
    ExecutiveQuestionPreferences,
    GovernanceAction,
    GovernanceTransitionRequest,
    TenantIdentity,
    UnitCreateRequest,
    UnitUpdateRequest,
    MetricCreateRequest,
    MetricUpdateRequest,
    default_executive_permissions,
    normalize_executive_permissions,
)
from leoai.enterprise.errors import (
    TenantKnowledgePermissionError,
    TenantKnowledgeValidationError,
)
from leoai.enterprise.cache import EnterpriseChatCache
from leoai.enterprise.overview_cache import DashboardOverviewCache
from leoai.enterprise.repository import (
    RESOURCE_CATALOG,
    ResourceQueryBuilder,
    TenantKnowledgeRepository,
    async_database_url,
)
from leoai.enterprise.service import (
    EnterpriseChatService,
    TenantKnowledgeService,
)
from leoai.enterprise.data.executive_questions import (
    DATA_PATH,
    ExecutiveQuestionDocument,
    load_executive_question_data,
)
from leoai.enterprise.data.enterprise_chat import (
    DATA_PATH as ENTERPRISE_CHAT_DATA_PATH,
    ENTERPRISE_AGENT_CONFIG,
    ENTERPRISE_CHAT_SYSTEM_INSTRUCTION,
    load_enterprise_chat_data,
)
from leoai.enterprise.data.enterprise_data_query import EnterpriseDataQuery
from leoai.enterprise.data.entity_sql_queries import (
    DATA_PATH as ENTITY_SQL_QUERY_DATA_PATH,
    EntitySqlQueryDocument,
    load_entity_sql_query_data,
)
from leobot_router import leobot_admin_router as admin_routes
from leobot_router.leobot_tenant_knowledge_router import (
    public_knowledge_router,
    router,
)
from leobot_router.leobot_admin_router import require_authenticated_admin


def principal():
    return {
        "session_id": "test-session",
        "subject": "admin@example.test",
        "tenant_id": "enterprise",
        "roles": ["leo-admin", "CEO"],
    }


def tenant_identity():
    return TenantIdentity(
        tenant_id="enterprise",
        subject="admin@example.test",
        roles=["leo-admin", "CEO"],
    )


def make_app():
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[require_authenticated_admin] = principal
    return app


def test_governance_contract_requires_visibility_for_set_action():
    with pytest.raises(ValueError, match="visibility_scope"):
        GovernanceTransitionRequest(action=GovernanceAction.SET_VISIBILITY)

    request = GovernanceTransitionRequest(
        action=GovernanceAction.SET_VISIBILITY,
        visibility_scope="partner",
    )
    assert request.visibility_scope == "partner"


def test_sqlalchemy_uses_asyncpg_database_driver():
    url = async_database_url("postgresql+psycopg://user:secret@localhost/leo360")
    assert url.startswith("postgresql+asyncpg://")
    assert "user:secret@localhost" in url


@pytest.mark.asyncio
async def test_repository_sets_transaction_local_tenant_context():
    captured: dict[str, Any] = {}

    class Result:
        pass

    class SessionTransaction:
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
            return SessionTransaction()

        async def execute(self, statement, parameters=None):
            captured["statement"] = str(statement)
            captured["parameters"] = parameters
            captured["compiled_parameters"] = statement.compile(
                dialect=postgresql.dialect()
            ).params
            return Result()

    session = Session()
    repository = TenantKnowledgeRepository(session_factory=lambda: session)

    async with repository.transaction("enterprise") as unit:
        assert unit.session is session

    assert "set_config(" in captured["statement"]
    assert "app.tenant_id" in captured["compiled_parameters"].values()
    assert "enterprise" in captured["compiled_parameters"].values()
    assert True in captured["compiled_parameters"].values()


@pytest.mark.asyncio
async def test_enterprise_vector_query_compiles_all_bind_parameters():
    captured: dict[str, Any] = {}
    selected_source_id = uuid4()

    class Rows:
        def mappings(self):
            return []

    class Unit:
        session = SimpleNamespace()

    class Session:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return False

        async def execute(self, statement, parameters):
            captured["statement"] = statement
            captured["parameters"] = parameters
            return Rows()

    class SessionTransaction:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return False

    repository = TenantKnowledgeRepository(session_factory=lambda: Session())

    @asynccontextmanager
    async def transaction(_tenant_id):
        session = Session()
        session.begin = SessionTransaction
        yield SimpleNamespace(session=session)

    repository.transaction = transaction
    result = await repository.retrieve_enterprise_chunks(
        "enterprise",
        [1.0] + [0.0] * 767,
        "River Park inventory",
        source_ids=[str(selected_source_id)],
    )

    compiled = str(
        captured["statement"].compile(dialect=PGDialect_asyncpg())
    )
    assert result == []
    assert ":query_vector" not in compiled
    assert ":search_text" not in compiled
    assert "CAST($" in compiled
    assert captured["parameters"]["search_text"] == "River Park inventory"
    assert captured["parameters"]["restrict_sources"] is True
    assert json.loads(captured["parameters"]["source_ids"]) == [
        str(selected_source_id)
    ]


@pytest.mark.asyncio
async def test_tenant_list_uses_authenticated_tenant_and_server_filter():
    captured: dict[str, Any] = {}
    record_id = uuid4()

    class Repository(TenantKnowledgeRepository):
        def __init__(self):
            pass

        async def list_records(self, tenant_id, resource, **kwargs):
            captured.update(
                tenant_id=tenant_id,
                resource=resource,
                **kwargs,
            )
            return (
                [
                    {
                        "id": record_id,
                        "legal_entity_code": "ENT-01",
                        "legal_name": "Enterprise One",
                        "status": "active",
                    }
                ],
                1,
                {"status": "active"},
            )

    result = await TenantKnowledgeService(Repository()).list_records(
        tenant_identity(),
        "legal-entities",
        search="Enterprise",
        filters={"status": "active"},
    )

    assert captured["tenant_id"] == "enterprise"
    assert captured["resource"] == "legal-entities"
    assert captured["search"] == "Enterprise"
    assert captured["filters"] == {"status": "active"}
    assert result.total == 1


@pytest.mark.asyncio
async def test_enterprise_chat_is_grounded_and_tenant_scoped():
    captured: dict[str, Any] = {}
    record_id = uuid4()

    class Vector:
        def tolist(self):
            return [1.0] + [0.0] * 767

    class Embedding:
        def encode(self, question, *, normalize_embeddings):
            captured["question"] = question
            assert normalize_embeddings is True
            return Vector()

    class Repository:
        async def retrieve_enterprise_chunks(
            self, tenant_id, embedding, query, *, source_ids=()
        ):
            captured["chunk_tenant"] = tenant_id
            captured["retrieval_query"] = query
            captured["source_ids"] = source_ids
            assert len(embedding) == 768
            return [
                {
                    "id": uuid4(),
                    "content": "Approved board paper: River Park has 12 units available.",
                    "source_name": "Board inventory report",
                    "uri": "internal://board-report",
                }
            ]

        async def search_enterprise_records(self, tenant_id, resource, terms, *, limit):
            captured.setdefault("record_calls", []).append(
                (tenant_id, resource, terms, limit)
            )
            if resource == "projects":
                return [
                    {
                        "id": record_id,
                        "name": "River Park",
                        "status": "selling",
                    }
                ]
            return []

        async def overview(self, tenant_id):
            captured["overview_tenant"] = tenant_id
            return SimpleNamespace(
                counts={"projects": 1, "active_units": 12}
            )

        async def executive_brief(self, tenant_id):
            return (None, [])

        async def investment_pipeline(self, tenant_id):
            return []

        async def project_performance(self, tenant_id):
            return [
                {
                    "id": record_id,
                    "name": "River Park",
                    "metrics": [],
                }
            ]

        async def enterprise_metric_values(self, tenant_id):
            return [
                {
                    "metric_code": "SALES_CONVERSION",
                    "value": 18.5,
                    "target_value": 20,
                    "unit": "percent",
                }
            ]

        async def enterprise_analytics(self, tenant_id, query):
            captured.setdefault("analytics", []).append(
                (tenant_id, query.data_entity)
            )
            return {
                "entity": query.data_entity,
                "title": query.title,
                "rows": [{
                    "segment": "available",
                    "record_count": 12,
                    "aggregate_list_price": 24000000000,
                }] if query.data_entity == "real_estate_units" else [],
            }

    class Client:
        def generate_content(self, prompt, **kwargs):
            captured["prompt"] = prompt
            captured["generation_kwargs"] = kwargs
            return "River Park has 12 available units [E1]."

    class Cache:
        async def get(self, tenant_id, payload):
            captured["cache_lookup"] = (tenant_id, payload)
            return None

        async def set(self, tenant_id, payload, response):
            captured["cache_store"] = (tenant_id, payload, response)
            return True

        async def invalidate_tenant(self, tenant_id):
            return None

    result = await EnterpriseChatService(
        Repository(), Embedding(), Client(), Cache()
    ).answer(
        tenant_identity(),
        "How many units are available at River Park?",
        "en",
        "projects_inventory",
    )

    assert result.tenant_id == "enterprise"
    assert result.agent_type == "projects_inventory"
    assert result.answer.endswith("[E1].")
    assert captured["chunk_tenant"] == "enterprise"
    assert captured["retrieval_query"].startswith("How many units")
    assert captured["source_ids"] == []
    assert captured["overview_tenant"] == "enterprise"
    assert all(call[0] == "enterprise" for call in captured["record_calls"])
    assert "River Park has 12 units available" in captured["prompt"]
    assert "River Park" in captured["prompt"]
    assert "Internal Facts only" in captured["prompt"]
    assert "parenthetical translations" in captured["generation_kwargs"][
        "system_instruction"
    ].lower()
    assert "never add generic headings" in captured["generation_kwargs"][
        "system_instruction"
    ].lower()
    assert "using only the supplied Internal" in captured[
        "generation_kwargs"
    ]["system_instruction"]
    assert any(item.kind == "knowledge" for item in result.evidence)
    assert any(item.kind == "record" for item in result.evidence)
    assert any(
        item.title.startswith("SQL analytics:")
        for item in result.evidence
    )
    assert captured["analytics"]
    assert {call[1] for call in captured["record_calls"]} == {"projects", "units"}
    assert captured["cache_store"][2]["agent_type"] == "projects_inventory"
    assert captured["cache_store"][1]["source_ids"] == []
    assert captured["generation_kwargs"]["max_output_tokens"] == 3200
    normalized_instruction = " ".join(
        captured["generation_kwargs"]["system_instruction"].lower().split()
    )
    assert "never emit a partial record" in normalized_instruction
    assert not all(
        item.snippet.lstrip().startswith(("{", "["))
        for item in result.evidence
    )


@pytest.mark.asyncio
async def test_enterprise_chat_selected_sources_use_document_content_only():
    source_id = uuid4()
    captured: dict[str, Any] = {}

    class Embedding:
        dimensions = 768

        def encode(self, query, *, normalize_embeddings):
            captured["embedding_query"] = query
            assert normalize_embeddings is True
            return SimpleNamespace(tolist=lambda: [1.0] + [0.0] * 767)

    class Repository:
        async def retrieve_enterprise_chunks(
            self, tenant_id, embedding, query, *, source_ids=()
        ):
            captured["retrieval"] = (tenant_id, query, source_ids)
            assert len(embedding) == 768
            return [
                {
                    "id": uuid4(),
                    "content": (
                        "The selected annual report records a 2026 revenue "
                        "target of 500 billion VND."
                    ),
                    "source_name": "Annual report",
                    "source_id": source_id,
                    "code_name": "DOCUMENT",
                    "source_type": "uploaded_document",
                    "uri": "internal://annual-report",
                }
            ]

        def __getattr__(self, name):
            raise AssertionError(f"structured repository method {name} was used")

    class Client:
        def generate_content(self, prompt, **kwargs):
            captured["prompt"] = prompt
            captured["system_instruction"] = kwargs["system_instruction"]
            return "Mục tiêu doanh thu năm 2026 là 500 tỷ đồng [E1]."

    class Cache:
        async def get(self, tenant_id, payload):
            return None

        async def set(self, tenant_id, payload, response):
            captured["cache"] = (tenant_id, payload, response)
            return True

    result = await EnterpriseChatService(
        Repository(), Embedding(), Client(), Cache()
    ).answer(
        TenantIdentity(
            tenant_id="enterprise",
            subject="director@example.test",
            roles=["leo-admin", "Director"],
        ),
        "summary on Vietnamese",
        "vi",
        "auto",
        "Director",
        [source_id],
    )

    assert captured["retrieval"] == (
        "enterprise",
        "document overview main topics and key details",
        [str(source_id)],
    )
    assert captured["embedding_query"] == (
        "document overview main topics and key details"
    )
    assert "selected annual report" in captured["prompt"].lower()
    assert '"code_name": "DOCUMENT"' in captured["prompt"]
    assert '"source_type": "uploaded_document"' in captured["prompt"]
    assert "portfolio overview" not in captured["prompt"].lower()
    assert "explicitly scopes" in captured["system_instruction"].lower()
    assert "stable enterprise source classification" in captured[
        "system_instruction"
    ].lower()
    assert result.answer.endswith("[E1].")
    assert [item.kind for item in result.evidence] == ["knowledge"]
    assert result.evidence[0].title == "Annual report"


@pytest.mark.asyncio
async def test_enterprise_chat_selected_sources_do_not_fall_back_to_records():
    source_id = uuid4()

    class Embedding:
        dimensions = 768

        def encode(self, *_args, **_kwargs):
            return SimpleNamespace(tolist=lambda: [1.0] + [0.0] * 767)

    class Repository:
        async def retrieve_enterprise_chunks(
            self, tenant_id, embedding, query, *, source_ids=()
        ):
            return []

        def __getattr__(self, name):
            raise AssertionError(f"structured repository method {name} was used")

    class Client:
        def generate_content(self, *_args, **_kwargs):
            raise AssertionError("generation should not run without document content")

    class Cache:
        async def get(self, *_args):
            return None

        async def set(self, *_args):
            return True

    result = await EnterpriseChatService(
        Repository(), Embedding(), Client(), Cache()
    ).answer(
        tenant_identity(),
        "summary on Vietnamese",
        "vi",
        "auto",
        "CEO",
        [source_id],
    )

    assert "không có nội dung" in result.answer.lower()
    assert result.evidence == []


@pytest.mark.asyncio
async def test_executive_question_with_selected_sources_still_runs_analytics():
    source_id = uuid4()
    captured: dict[str, Any] = {}

    class Embedding:
        dimensions = 768

        def encode(self, *_args, **_kwargs):
            return SimpleNamespace(tolist=lambda: [1.0] + [0.0] * 767)

    class Repository:
        async def retrieve_enterprise_chunks(
            self, tenant_id, embedding, query, *, source_ids=()
        ):
            captured["source_ids"] = source_ids
            return [{
                "id": uuid4(),
                "content": "Approved profile definitions.",
                "source_name": "Profile guide",
            }]

        async def overview(self, tenant_id):
            return SimpleNamespace(counts={})

        async def enterprise_analytics(self, tenant_id, query):
            captured["analytics_title"] = query.title
            captured["analytics_entity"] = query.data_entity
            return {
                "entity": query.data_entity,
                "title": query.title,
                "rows": [
                    {"segment": "customer", "detail": "all", "record_count": 3},
                    {"segment": "lead", "detail": "all", "record_count": 2},
                    {"segment": "partner", "detail": "all", "record_count": 1},
                    {"segment": "employee", "detail": "all", "record_count": 0},
                    {"segment": "anonymous", "detail": "all", "record_count": 4},
                ],
            }

        async def search_enterprise_records(self, *_args, **_kwargs):
            return []

        async def customer_profiles(self, *_args, **_kwargs):
            return SimpleNamespace(items=[], total=0)

    class Client:
        def generate_content(self, *_args, **_kwargs):
            raise AssertionError("deterministic profile count answer should run")

    class Cache:
        async def get(self, tenant_id, payload):
            captured["cache_payload"] = payload
            return None

        async def set(self, *_args):
            return True

        async def get_preferences(self, *_args):
            return {}

        async def set_preferences(self, *_args):
            return True

    result = await EnterpriseChatService(
        Repository(), Embedding(), Client(), Cache()
    ).answer(
        tenant_identity(),
        "Summarize profile volume by customer, lead, partner, employee and anonymous visitor.",
        "en",
        "profiles",
        "CEO",
        [source_id],
        "profile-mix",
    )

    assert captured["source_ids"] == [str(source_id)]
    assert captured["analytics_entity"] == "customer_profile"
    assert captured["cache_payload"]["question_id"] == "profile-mix"
    assert captured["cache_payload"]["subject"] == "admin@example.test"
    assert "**Customers:** 3" in result.answer
    assert "**Total:** 10" in result.answer
    assert any(
        item.title.startswith("SQL analytics:")
        for item in result.evidence
    )


@pytest.mark.parametrize(
    ("question", "expected"),
    [
        ("Which project units are still available?", "projects_inventory"),
        ("Compare the land investment pipeline and scenarios.", "investment_deals"),
        ("Show parent legal entity ownership.", "legal_entities"),
        ("Compare KPI actual, target and prior trend.", "business_kpis"),
    ],
)
def test_enterprise_chat_classifies_specialist_agent(question, expected):
    assert EnterpriseChatService._resolve_agent_type(question, "auto") == expected


def test_enterprise_chat_detects_truncated_last_line():
    assert EnterpriseChatService._looks_incomplete("* DEMO-")
    assert EnterpriseChatService._looks_incomplete("- Item ends [E")
    assert not EnterpriseChatService._looks_incomplete(
        "- River Park: 12 units available [E4]."
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("role", "agent_type"),
    [
        ("Director", "legal_entities"),
        ("Sales", "investment_deals"),
        ("Sales", "legal_entities"),
    ],
)
async def test_enterprise_chat_rejects_questions_outside_role_scope(
    role, agent_type
):
    identity = TenantIdentity(
        tenant_id="enterprise",
        subject="admin@example.test",
        roles=["leo-admin", role],
    )
    service = object.__new__(EnterpriseChatService)

    with pytest.raises(
        TenantKnowledgeValidationError,
        match="cannot access this executive question",
    ):
        await service.answer(
            identity,
            "Show restricted executive data.",
            "en",
            agent_type,
            role,
        )


@pytest.mark.asyncio
async def test_enterprise_chat_cache_is_tenant_scoped_and_revisioned():
    class Redis:
        def __init__(self):
            self.values = {}

        def mget(self, *keys):
            return [self.values.get(key) for key in keys]

        def get(self, key):
            return self.values.get(key)

        def incr(self, key):
            value = int(self.values.get(key, "0")) + 1
            self.values[key] = str(value)
            return value

        def eval(self, _script, _num_keys, revision_key, response_key, revision, encoded, ttl):
            if self.values.get(revision_key, "0") != revision:
                return 0
            self.values[response_key] = encoded
            return 1

    redis = Redis()
    cache = EnterpriseChatCache(redis, ttl_seconds=30)
    payload = {"question": "inventory", "language": "en", "agent_type": "projects_inventory"}
    response = {
        "tenant_id": "enterprise-a",
        "answer": "Cached answer",
        "question": "inventory",
        "agent_type": "projects_inventory",
        "evidence": [],
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }

    assert await cache.set("enterprise-a", payload, response)
    assert (await cache.get("enterprise-a", payload))["answer"] == "Cached answer"
    assert await cache.get("enterprise-b", payload) is None
    await cache.invalidate_tenant("enterprise-a")
    assert await cache.get("enterprise-a", payload) is None


@pytest.mark.asyncio
async def test_dashboard_overview_cache_is_tenant_scoped_and_expires():
    now = [100.0]
    cache = DashboardOverviewCache(
        ttl_seconds=180,
        clock=lambda: now[0],
    )
    overview = {
        "tenant_id": "enterprise-a",
        "tenant_name": "Enterprise A",
        "counts": {},
    }

    await cache.set("enterprise-a", overview)

    assert await cache.get("enterprise-a") == overview
    assert await cache.get("enterprise-b") is None
    now[0] += 181
    assert await cache.get("enterprise-a") is None
    await cache.set("enterprise-a", overview)
    await cache.invalidate_tenant("enterprise-a")
    assert await cache.get("enterprise-a") is None


@pytest.mark.asyncio
async def test_enterprise_chat_returns_cached_response_before_database_or_model():
    cached = {
        "tenant_id": "enterprise",
        "question": "Show project inventory.",
        "agent_type": "projects_inventory",
        "answer": "River Park has 12 units available [E1].",
        "evidence": [],
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }

    class Cache:
        async def get(self, tenant_id, payload):
            assert tenant_id == "enterprise"
            return cached

    class UnusedRepository:
        def __getattr__(self, name):
            raise AssertionError(f"repository method {name} should not run")

    class UnusedEmbedding:
        def encode(self, *_args, **_kwargs):
            raise AssertionError("embedding should not run")

    class UnusedClient:
        def generate_content(self, *_args, **_kwargs):
            raise AssertionError("generation should not run")

    response = await EnterpriseChatService(
        UnusedRepository(), UnusedEmbedding(), UnusedClient(), Cache()
    ).answer(
        tenant_identity(),
        "Show project inventory.",
        "en",
        "auto",
    )

    assert response.agent_type == "projects_inventory"
    assert response.answer.startswith("River Park")


def test_enterprise_chat_api_uses_authenticated_identity(monkeypatch):
    source_id = uuid4()

    async def fake_answer(
        identity,
        question,
        language,
        agent_type,
        executive_role,
        source_ids,
        question_id,
    ):
        assert identity.tenant_id == "enterprise"
        assert identity.subject == "admin@example.test"
        assert question == "Summarize inventory risk."
        assert language == "en"
        assert agent_type == "projects_inventory"
        assert executive_role == "CEO / Executive"
        assert source_ids == [source_id]
        assert question_id is None
        return {
            "tenant_id": "enterprise",
            "question": question,
            "agent_type": "projects_inventory",
            "answer": "One project needs review [E1].",
            "evidence": [
                {
                    "reference": "E1",
                    "kind": "record",
                    "title": "River Park",
                    "resource": "projects",
                    "record_id": str(uuid4()),
                    "source_uri": None,
                    "snippet": '{"status":"selling"}',
                }
            ],
            "generated_at": datetime.now(timezone.utc),
        }

    monkeypatch.setattr(
        "leobot_router.leobot_tenant_knowledge_router.enterprise_chat_service.answer",
        fake_answer,
    )
    response = TestClient(make_app()).post(
        "/api/v1/tenant-knowledge/enterprise-chat",
        json={
            "question": "Summarize inventory risk.",
            "language": "en",
            "agent_type": "projects_inventory",
            "role": "CEO / Executive",
            "source_ids": [str(source_id)],
        },
    )

    assert response.status_code == 200
    assert response.json()["tenant_id"] == "enterprise"
    assert response.json()["agent_type"] == "projects_inventory"
    assert response.json()["evidence"][0]["reference"] == "E1"


def test_enterprise_chat_sources_merge_authorized_data_and_documents(monkeypatch):
    document_id = uuid4()

    async def fake_list(_identity, resource, **kwargs):
        assert resource == "knowledge-sources"
        assert kwargs["filters"] == {
            "status": "active",
            "approval_status": "approved",
        }
        return SimpleNamespace(items=[{
            "id": document_id,
            "name": "Approved annual plan",
            "source_type": "uploaded_document",
        }])

    monkeypatch.setattr(
        "leobot_router.leobot_tenant_knowledge_router.service.list_records",
        fake_list,
    )

    response = TestClient(make_app()).get(
        "/api/v1/tenant-knowledge/enterprise-chat/sources"
    )

    assert response.status_code == 200
    assert "no-store" in response.headers["cache-control"]
    payload = response.json()
    data_sources = [
        item for item in payload["items"] if item["kind"] == "data"
    ]
    documents = [
        item for item in payload["items"] if item["kind"] == "document"
    ]
    assert [item["name"] for item in data_sources] == [
        "Projects & Inventory",
        "Unit inventory",
        "Land & Investment Deals",
        "Business KPIs",
        "Customer Profile",
        "Surveys",
    ]
    assert documents[0]["id"] == str(document_id)


def test_public_knowledge_source_api_and_qr(monkeypatch):
    source = {
        "id": str(uuid4()),
        "name": "Public project guide",
        "summary": "Approved public content",
        "source_type": "project_brochure",
        "code_name": "DOCUMENT",
        "uri": None,
        "updated_at": datetime.now(timezone.utc),
        "data_quality": {
            "source_updated_at": datetime.now(timezone.utc),
        },
        "public_slug": "public-project-guide",
        "qr_enabled": True,
        "qr_label": "Scan project guide",
        "chunk_count": 1,
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "chunks": [{"content": "Approved content", "chunk_sequence": 0}],
    }
    monkeypatch.setattr(
        "leobot_router.leobot_tenant_knowledge_router.service.public_knowledge_source",
        AsyncMock(return_value=source),
    )
    app = FastAPI()
    app.include_router(public_knowledge_router)
    client = TestClient(app)

    response = client.get(
        "/api/v1/public/knowledge/public-project-guide",
        params={"tenant": "enterprise"},
    )
    qr = client.get(
        "/api/v1/public/knowledge/public-project-guide/qr.png",
        params={"tenant": "enterprise"},
    )

    assert response.status_code == 200
    assert "chunks" not in response.json()
    assert "no-store" in response.headers["cache-control"]
    assert qr.status_code == 200
    assert qr.content.startswith(b"\x89PNG\r\n\x1a\n")


def test_public_knowledge_qr_hides_when_disabled(monkeypatch):
    monkeypatch.setattr(
        "leobot_router.leobot_tenant_knowledge_router.service.public_knowledge_source",
        AsyncMock(return_value={"qr_enabled": False}),
    )
    app = FastAPI()
    app.include_router(public_knowledge_router)

    response = TestClient(app).get(
        "/api/v1/public/knowledge/private-qr/qr.png",
        params={"tenant": "enterprise"},
    )

    assert response.status_code == 404


def test_public_knowledge_chat_rate_limits(monkeypatch):
    monkeypatch.setattr(
        "leobot_router.leobot_tenant_knowledge_router.REDIS_CLIENT.eval",
        Mock(return_value=0),
    )
    app = FastAPI()
    app.include_router(public_knowledge_router)

    response = TestClient(app).post(
        "/api/v1/public/knowledge/public-project-guide/chat",
        params={"tenant": "enterprise"},
        json={"question": "What is this?", "language": "en"},
    )

    assert response.status_code == 429
    assert response.headers["retry-after"]


@pytest.mark.asyncio
async def test_public_knowledge_chat_is_scoped_to_public_source(monkeypatch):
    source = {
        "id": uuid4(),
        "name": "Public project guide",
        "public_slug": "public-project-guide",
        "chunks": [],
    }
    chunk = {
        "id": uuid4(),
        "source_id": source["id"],
        "content": "Approved payment schedule [evidence].",
        "source_name": source["name"],
        "source_type": "project_brochure",
        "code_name": "DOCUMENT",
        "uri": None,
    }
    repository = SimpleNamespace(
        get_public_knowledge_source=AsyncMock(return_value=source),
        retrieve_public_knowledge_chunks=AsyncMock(return_value=[chunk]),
    )
    client = SimpleNamespace(
        generate_content=Mock(return_value="The payment schedule is approved [E1].")
    )
    embedding = SimpleNamespace(
        dimensions=768,
        encode=Mock(return_value=[0.1] * 768),
    )
    service = EnterpriseChatService(
        repository=repository,
        embedding_model=embedding,
        ai_client=client,
    )

    response = await service.public_document_answer(
        "enterprise", "public-project-guide", "What is the payment schedule?", "en"
    )

    assert response.source_id == source["id"]
    assert "[E1]" in response.answer
    repository.retrieve_public_knowledge_chunks.assert_awaited_once()
    args = repository.retrieve_public_knowledge_chunks.await_args.args
    assert args[1] == source["id"]


def test_public_knowledge_mobile_css_keeps_only_messages_scrollable():
    css = (
        Path(__file__).parents[2] / "resources/css/public-knowledge.css"
    ).read_text()

    assert "--public-knowledge-viewport-height" in css
    assert ".public-knowledge-messages" in css
    assert "overflow: hidden" in css
    assert "-webkit-line-clamp: 2" in css
    assert "line-clamp: 2" in css
    assert ".public-knowledge-welcome-state" in css
    assert ".public-knowledge-composer-shell" in css
    assert ".public-knowledge-evidence" in css
    assert "public-knowledge-keyboard-open" in css
    assert "max-height: 620px" in css
    assert "font-size: 16px" in css
    assert "touch-action: pan-y" in css
    assert "-webkit-overflow-scrolling: touch" in css
    assert "overscroll-behavior-y: contain" in css
    assert "body.public-knowledge-keyboard-open {\n    position: fixed" not in css
    template = (
        Path(__file__).parents[2]
        / "resources/templates/public/knowledge.html"
    ).read_text()
    assert 'rows="1"' in template
    assert 'public-knowledge-welcome-state' in template
    assert 'public-knowledge-composer-shell' in template
    assert 'marked/lib/marked.umd.js' in template
    assert 'jquery@3.7.1/dist/jquery.min.js' in template
    assert 'public-knowledge.css?v=20261214-5w1h' in template
    assert 'public-knowledge.js?v=20261214-5w1h' in template
    assert 'public-knowledge-home' not in template
    assert 'Nội dung chính của tài liệu này là gì?' in template
    assert 'Liên quan ai?' in template
    assert 'Khi nào?' in template
    assert 'Ở đâu?' in template
    assert 'Tại sao?' in template
    assert 'Bằng cách nào?' in template
    assert 'id="public-knowledge-brand"' in template
    assert 'href=""' in template
    assert 'aria-label="Reload LEO knowledge page"' in template

    script = (
        Path(__file__).parents[2] / "resources/js/public-knowledge.js"
    ).read_text()
    assert 'window.jQuery' in script
    assert '$language.on("change",applyLanguage)' in script
    assert 'localStorage.setItem(storageKey, $language.val())' in script
    assert 'marked.parse' in script
    assert 'public-knowledge-evidence' in script
    assert 'whatQuestion' in script
    assert 'whoQuestion' in script
    assert 'whenQuestion' in script
    assert 'whereQuestion' in script
    assert 'whyQuestion' in script
    assert 'howQuestion' in script
    assert "public-knowledge-keyboard-open" in script
    assert "public-knowledge-conversation-active" in script
    assert 'window.addEventListener("orientationchange",fitMobileViewport)' in script


@pytest.mark.asyncio
async def test_executive_questions_cover_all_domains_in_role_order():
    class Cache:
        async def get_preferences(self, tenant, subject, role):
            return {
                "pinned_ids": ["kpi-scorecard"],
                "expanded_domains": ["business_kpis"],
                "history": [{"question_id": "kpi-scorecard", "use_count": 3}],
            }

    catalog = await EnterpriseChatService(cache=Cache()).question_catalog(
        tenant_identity(), "CEO / Executive"
    )

    assert len(catalog["domains"]) == 9
    assert catalog["domains"][0]["domain"] == "executive_overview"
    assert {
        group["domain"] for group in catalog["domains"]
    } == {
        "legal_entities",
        "projects_inventory",
        "unit_inventory",
        "investment_deals",
        "business_kpis",
        "profiles",
        "surveys",
        "sales_project_performance",
        "executive_overview",
    }
    kpi = next(
        group for group in catalog["domains"]
        if group["domain"] == "business_kpis"
    )
    assert kpi["questions"][0]["use_count"] == 3
    assert kpi["permission"] == {
        "view": "metrics",
        "granted": True,
        "scope": "tenant",
        "resources": ["metrics"],
    }


@pytest.mark.asyncio
async def test_executive_question_id_must_match_permitted_agent_domain():
    repository = SimpleNamespace()

    class Cache:
        async def get(self, *_args):
            return None

    service = EnterpriseChatService(repository=repository, cache=Cache())

    with pytest.raises(TenantKnowledgeValidationError, match="specialist agent"):
        await service.answer(
            tenant_identity(),
            "Show the KPI scorecard.",
            "en",
            "projects_inventory",
            "CEO",
            (),
            "kpi-scorecard",
        )

    with pytest.raises(TenantKnowledgeValidationError, match="not available"):
        await service.answer(
            tenant_identity(),
            "Show hidden question.",
            "en",
            "projects_inventory",
            "CEO",
            (),
            "unknown-question",
        )


@pytest.mark.asyncio
async def test_question_preferences_reject_domains_not_in_effective_permissions():
    identity = TenantIdentity(
        tenant_id="enterprise",
        subject="sales@example.test",
        roles=["Sales"],
        permissions=normalize_executive_permissions(
            "Sales",
            {"metrics": {"view": False, "manage": False}},
        ),
    )

    with pytest.raises(TenantKnowledgeValidationError, match="permissions"):
        await EnterpriseChatService().save_question_preferences(
            identity,
            "Sales",
            ExecutiveQuestionPreferences(
                pinned_ids=["kpi-scorecard"],
            ),
        )


@pytest.mark.asyncio
async def test_question_catalog_uses_custom_effective_permissions():
    class Cache:
        async def get_preferences(self, *_args):
            return {}

    identity = TenantIdentity(
        tenant_id="enterprise",
        subject="sales@example.test",
        roles=["Sales"],
        permissions=normalize_executive_permissions(
            "Sales",
            {
                "metrics": {"view": False, "manage": False},
                "surveys": {"view": True, "manage": False},
            },
        ),
    )

    catalog = await EnterpriseChatService(cache=Cache()).question_catalog(
        identity, "Sales"
    )
    domains = {group["domain"] for group in catalog["domains"]}

    assert "business_kpis" not in domains
    assert "surveys" in domains
    assert all(group["permission"]["granted"] for group in catalog["domains"])
    assert all(
        group["permission"]["scope"] == "scoped"
        for group in catalog["domains"]
    )


def test_executive_question_catalog_is_validated_json_package_data():
    raw = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    document = ExecutiveQuestionDocument.model_validate(raw)

    assert document.version >= 2
    assert len(document.groups) == 9
    assert load_executive_question_data() is load_executive_question_data()
    assert set(document.role_priorities) >= {
        "Super Admin",
        "CEO / Executive",
        "Sales",
        "Finance",
        "Legal & Compliance",
    }


def test_enterprise_chat_configuration_is_validated_json_package_data():
    document = load_enterprise_chat_data()

    assert ENTERPRISE_CHAT_DATA_PATH.name == "enterprise_chat.json"
    assert document.version >= 1
    assert document.system_instruction.strip()
    assert document.document_instruction.strip()
    assert "copy that value exactly" in document.document_instruction
    assert ENTERPRISE_CHAT_SYSTEM_INSTRUCTION == document.system_instruction
    assert len(ENTERPRISE_AGENT_CONFIG) == len(document.agents) == 9
    assert ENTERPRISE_AGENT_CONFIG["business_kpis"]["resources"] == ("metrics",)
    assert ENTERPRISE_AGENT_CONFIG["investment_deals"]["data_entities"] == (
        "investment_opportunities",
        "investment_scenarios",
    )
    assert "sales_leads" in ENTERPRISE_AGENT_CONFIG["profiles"]["data_entities"]
    assert ENTERPRISE_AGENT_CONFIG["surveys"]["view"] == "surveys"


def test_every_executive_question_has_runnable_safe_analytics_sql():
    document = load_executive_question_data()
    agent_config = ENTERPRISE_AGENT_CONFIG

    for group in document.groups:
        for question in group.questions:
            plans = EnterpriseDataQuery.compile(
                question.text,
                agent_config[group.domain]["data_entities"],
                question.analytics,
            )
            assert plans, question.id
            assert len(plans) == len(question.analytics), question.id
            for index, plan in enumerate(plans):
                sql = str(plan.statement).lower()
                assert ":tenant_id" in sql
                assert plan.data_entity in agent_config[group.domain]["data_entities"]
                assert not set(plan.safe_columns) & EnterpriseDataQuery.SENSITIVE_FIELDS
                assert "select" in sql
                assert plan.data_entity == EnterpriseDataQuery.QUERY_ENTITIES[
                    question.analytics[index]
                ]


def test_entity_sql_queries_are_validated_json_package_data():
    document = load_entity_sql_query_data()

    assert ENTITY_SQL_QUERY_DATA_PATH.name == "entity_sql_queries.json"
    assert document.version >= 1
    assert set(document.queries) == set(EnterpriseDataQuery.ENTITY_QUERIES)
    assert set(document.entity_defaults) == {
        query_entity
        for query_entity in EnterpriseDataQuery.QUERY_ENTITIES.values()
    }
    for query_name, definition in document.queries.items():
        assert document.query_entities[query_name] in document.entity_defaults
        assert ":tenant_id" in definition.sql
        assert not set(definition.safe_columns) & set(
            document.sensitive_fields
        )
    with pytest.raises(TypeError):
        EnterpriseDataQuery.ENTITY_QUERIES["test"] = object()


def test_entity_sql_query_configuration_rejects_unsafe_catalog_edits():
    raw = json.loads(ENTITY_SQL_QUERY_DATA_PATH.read_text(encoding="utf-8"))
    raw["queries"]["investment_scenarios"]["sql"] = (
        "DELETE FROM investment_scenarios WHERE tenant_id = :tenant_id"
    )

    with pytest.raises(ValidationError, match="must start with SELECT or WITH"):
        EntitySqlQueryDocument.model_validate(raw)


def test_enterprise_data_query_compiles_only_aggregate_allowlisted_sql():
    reports = EnterpriseDataQuery.compile(
        "Rank investment scenarios by margin",
        ("investment_opportunities", "investment_scenarios"),
    )

    assert reports[0].data_entity == "investment_scenarios"
    sql = " ".join(str(report.statement) for report in reports).lower()
    assert ":tenant_id" in sql
    assert "select" in sql and "count(" in sql
    assert "delete " not in sql and "drop " not in sql
    sanitized = EnterpriseDataQuery.sanitize_rows(
        reports[0],
        [{
            "segment": "approved",
            "detail": "financial-engine-v1",
            "record_count": 4,
            "average_margin_pct": 31.5,
            "created_by": "secret-user@example.test",
            "content": {"private": True},
        }],
    )
    assert sanitized == [{
        "segment": "approved",
        "detail": "financial-engine-v1",
        "record_count": 4,
        "average_margin_pct": 31.5,
    }]


def test_profile_mix_query_materializes_all_profile_kinds():
    [query] = EnterpriseDataQuery.compile(
        "Summarize profile volume",
        ("customer_profile",),
    )
    sql = str(query.statement)

    assert "WITH profile_kinds(segment) AS" in sql
    assert "'customer'" in sql and "'anonymous'" in sql
    assert "LEFT JOIN customer_profile" in sql


def test_deterministic_profile_count_answer_uses_sql_rows():
    answer = EnterpriseChatService._deterministic_analytics_answer(
        "profiles",
        "Tóm tắt số lượng hồ sơ theo khách hàng, lead, đối tác, nhân viên và khách ẩn danh.",
        "vi",
        [{
            "reference": "E3",
            "resource": "customer_profile",
            "content": {
                "rows": [
                    {"segment": "customer", "record_count": 350},
                    {"segment": "lead", "record_count": 650},
                    {"segment": "partner", "record_count": 0},
                    {"segment": "employee", "record_count": 0},
                    {"segment": "anonymous", "record_count": 0},
                ],
            },
        }],
    )

    assert answer is not None
    assert "**Khách hàng:** 350" in answer
    assert "**Lead:** 650" in answer
    assert "**Đối tác:** 0" in answer
    assert "**Tổng cộng:** 1,000" in answer


@pytest.mark.asyncio
async def test_sales_profile_mix_uses_tenant_wide_profile_analytics():
    captured: dict[str, Any] = {}

    class Embedding:
        dimensions = 768

        def encode(self, *_args, **_kwargs):
            return SimpleNamespace(tolist=lambda: [1.0] + [0.0] * 767)

    class Repository:
        async def effective_access_grants(
            self, tenant_id, subject, role_names=()
        ):
            captured["role_names"] = role_names
            return [{
                "id": uuid4(),
                "principal_subject": "role:Sales",
                "resource_type": "tenant",
                "resource_id": None,
                "resource_key": None,
                "legal_entity_code": None,
                "project_id": None,
                "role": "Sales",
                "permissions": ["view"],
                "valid_from": datetime.now(timezone.utc),
                "valid_until": None,
            }]

        async def retrieve_enterprise_chunks(
            self, tenant_id, embedding, query, *, source_ids=()
        ):
            return []

        async def overview(self, tenant_id):
            return SimpleNamespace(counts={})

        async def enterprise_analytics(self, tenant_id, query):
            captured["analytics_entity"] = query.data_entity
            return {
                "entity": query.data_entity,
                "title": query.title,
                "rows": [
                    {"segment": "customer", "record_count": 327},
                    {"segment": "lead", "record_count": 544},
                    {"segment": "partner", "record_count": 59},
                    {"segment": "employee", "record_count": 47},
                    {"segment": "anonymous", "record_count": 36},
                ],
            }

        async def search_enterprise_records(self, *_args, **_kwargs):
            return []

        async def customer_profiles(self, *_args, **_kwargs):
            return {
                "items": [],
                "total": 1013,
                "kind_counts": {},
                "status_counts": {},
                "has_next": False,
            }

    class Client:
        def generate_content(self, *_args, **_kwargs):
            raise AssertionError(
                "deterministic Sales profile count answer should run"
            )

    class Cache:
        async def get(self, tenant_id, payload):
            return None

        async def set(self, *_args):
            return True

        async def get_preferences(self, *_args):
            return {}

        async def set_preferences(self, *_args):
            return True

    identity = TenantIdentity(
        tenant_id="enterprise",
        subject="sales@example.test",
        roles=["CEO / Executive", "Sales"],
        permissions=normalize_executive_permissions("CEO / Executive", None),
    )
    result = await EnterpriseChatService(
        Repository(), Embedding(), Client(), Cache()
    ).answer(
        identity,
        "Tóm tắt số lượng hồ sơ theo khách hàng, lead, đối tác, nhân viên và khách ẩn danh.",
        "vi",
        "profiles",
        "Sales",
        (),
        "profile-mix",
    )

    assert captured["role_names"] == ("Sales",)
    assert captured["analytics_entity"] == "customer_profile"
    assert "**Khách hàng:** 327" in result.answer
    assert "**Lead:** 544" in result.answer
    assert "**Tổng cộng:** 1,013" in result.answer


@pytest.mark.asyncio
async def test_project_grant_does_not_unblock_tenant_profile_aggregates():
    class Repository:
        async def effective_access_grants(
            self, tenant_id, subject, role_names=()
        ):
            return [{
                "id": uuid4(),
                "principal_subject": "role:Sales",
                "resource_type": "project",
                "resource_id": None,
                "resource_key": None,
                "legal_entity_code": None,
                "project_id": uuid4(),
                "role": "Sales",
                "permissions": ["view"],
                "valid_from": datetime.now(timezone.utc),
                "valid_until": None,
            }]

    identity = TenantIdentity(
        tenant_id="enterprise",
        subject="sales@example.test",
        roles=["Sales"],
        permissions=normalize_executive_permissions("Sales", None),
    )

    service = EnterpriseChatService(repository=Repository())
    assert not await service._has_unrestricted_tenant_grant(identity)


@pytest.mark.asyncio
async def test_tenant_grant_keeps_hr_analytics_within_role_permissions():
    captured_entities: list[str] = []

    class Repository:
        async def effective_access_grants(
            self, tenant_id, subject, role_names=()
        ):
            return [{
                "id": uuid4(),
                "principal_subject": "role:HR",
                "resource_type": "tenant",
                "resource_id": None,
                "resource_key": None,
                "legal_entity_code": None,
                "project_id": None,
                "role": "HR",
                "permissions": ["view"],
                "valid_from": datetime.now(timezone.utc),
                "valid_until": None,
            }]

        async def overview(self, tenant_id):
            return SimpleNamespace(counts={
                "legal_entities": 5,
                "customer_profiles": 100,
                "surveys": 3,
            })

        async def enterprise_analytics(self, tenant_id, query):
            captured_entities.append(query.data_entity)
            return {
                "entity": query.data_entity,
                "title": query.title,
                "rows": [],
            }

        async def executive_brief(self, tenant_id):
            return None, []

        async def investment_pipeline(self, tenant_id):
            return []

        async def project_performance(self, tenant_id):
            return []

        async def enterprise_metric_values(self, tenant_id):
            return []

        async def customer_profiles(self, *args, **kwargs):
            return {
                "items": [],
                "total": 100,
                "kind_counts": {"lead": 100},
                "status_counts": {"active": 100},
                "has_next": False,
            }

        async def enterprise_survey_summary(self, tenant_id):
            return {
                "surveys": [{
                    "id": uuid4(),
                    "name": "Employee pulse",
                    "response_count": 10,
                    "submitted_count": 8,
                }],
                "survey_count": 1,
                "response_count": 10,
                "submitted_count": 8,
            }

        async def search_enterprise_records(self, *args, **kwargs):
            return []

    identity = TenantIdentity(
        tenant_id="enterprise",
        subject="hr@example.test",
        roles=["HR"],
        permissions=normalize_executive_permissions("HR", None),
    )
    loaded = await EnterpriseChatService(
        repository=Repository()
    )._load_agent_data(
        identity,
        "executive_overview",
        ["overview"],
    )

    assert captured_entities == ["customer_survey_responses"]
    assert loaded["overview"].counts == {"surveys": 3}
    assert loaded["analytics"][0]["entity"] == "customer_survey_responses"
    assert loaded["profiles"] is None


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("role", "resource", "method_name"),
    [
        ("Sales", "metrics", "metric_related_reports"),
        ("Legal & Compliance", "legal-entities", "legal_entity_relationships"),
    ],
)
async def test_related_record_services_require_scoped_record_access(
    role, resource, method_name
):
    record_id = uuid4()

    class Repository:
        async def get_record(self, tenant_id, requested_resource, requested_id):
            assert tenant_id == "enterprise"
            assert requested_resource == resource
            assert requested_id == record_id
            return {"id": record_id, "tenant_id": tenant_id}

        async def effective_access_grants(
            self, tenant_id, subject, role_names=()
        ):
            return []

    identity = TenantIdentity(
        tenant_id="enterprise",
        subject="user@example.test",
        roles=[role],
        permissions=normalize_executive_permissions(role, None),
    )
    service = TenantKnowledgeService(repository=Repository())

    with pytest.raises(TenantKnowledgePermissionError):
        await getattr(service, method_name)(identity, record_id)


@pytest.mark.asyncio
async def test_project_customer_profiles_require_profile_permission_before_query():
    queried = False

    class Repository:
        async def project_customer_profiles(self, *args, **kwargs):
            nonlocal queried
            queried = True
            return None

    identity = TenantIdentity(
        tenant_id="enterprise",
        subject="partner@example.test",
        roles=["Business Partner"],
        permissions=normalize_executive_permissions(
            "Business Partner", None
        ),
    )

    with pytest.raises(TenantKnowledgePermissionError):
        await TenantKnowledgeService(
            repository=Repository()
        ).project_customer_profiles(identity, uuid4())

    assert queried is False


def test_profile_prompt_summary_excludes_personal_sample_rows():
    summary = EnterpriseChatService._profile_prompt_summary({
        "items": [{
            "cdp_profile_id": "customer-secret-1",
            "full_name": "Nguyen Secret",
            "email": "secret@example.invalid",
            "phone": "0900000001",
            "profile_kind": "lead",
            "profile_status": "active",
            "project_name": "River Park",
            "last_activity_at": datetime(2026, 12, 12, tzinfo=timezone.utc),
            "metadata": {
                "budget": "private",
                "project_id": "private-project-id",
            },
        }],
        "total": 1,
        "kind_counts": {"lead": 1},
        "status_counts": {"active": 1},
        "data_scope": "tenant",
    })

    assert summary == {
        "total": 1,
        "authorized_record_count": 1,
        "kind_counts": {"lead": 1},
        "status_counts": {"active": 1},
        "sample_size": 1,
        "project_counts": {"River Park": 1},
        "latest_activity_at": datetime(
            2026, 12, 12, tzinfo=timezone.utc
        ),
        "counts_complete": True,
        "data_scope": "tenant",
    }
    serialized = json.dumps(summary, default=str)
    assert "Nguyen Secret" not in serialized
    assert "secret@example.invalid" not in serialized
    assert "customer-secret-1" not in serialized


@pytest.mark.asyncio
async def test_tenant_list_rejects_injected_identifiers_and_binds_search():
    builder = ResourceQueryBuilder()
    injected_search = "' OR 1=1; DROP TABLE legal_entities; --"
    query = builder.build_list_query(
        "legal-entities",
        "enterprise",
        page=1,
        page_size=25,
        search=injected_search,
        filters={},
    )
    compiled = query.count_statement.compile(dialect=postgresql.dialect())

    assert injected_search not in str(compiled)
    assert any(
        injected_search.replace("_", r"\_") in str(value)
        for value in compiled.params.values()
    )

    with pytest.raises(TenantKnowledgeValidationError, match="Unsupported filter"):
        builder.build_list_query(
            "legal-entities",
            "enterprise",
            page=1,
            page_size=25,
            search=None,
            filters={"status) = 'active' OR 1=1 --": "active"},
        )
    with pytest.raises(TenantKnowledgeValidationError, match="Unsupported value"):
        builder.build_list_query(
            "legal-entities",
            "enterprise",
            page=1,
            page_size=25,
            search=None,
            filters={"status": "active' OR 1=1 --"},
        )


def test_governance_chunk_retrievable_sync_is_persisted():
    repository_source = (
        Path(__file__).parents[2] / "leoai/enterprise/repository.py"
    ).read_text()
    assert (
        '.values(retrievable=(approval_status == "approved"))'
        in repository_source
    )


def test_knowledge_source_enum_filters_bind_as_postgres_enum_values():
    query = ResourceQueryBuilder().build_list_query(
        "knowledge-sources",
        "enterprise",
        page=1,
        page_size=25,
        search=None,
        filters={
            "status": "active",
            "source_type": "uploaded_document",
        },
    )

    compiled = str(query.count_statement.compile(dialect=PGDialect_asyncpg()))

    assert "knowledge_sources.status = $2::processing_status" in compiled
    assert (
        "knowledge_sources.source_type = "
        "$3::knowledge_source_type"
    ) in compiled


def test_knowledge_source_list_uses_one_chunk_count_column():
    definition = RESOURCE_CATALOG["knowledge-sources"]
    chunk_count_fields = [
        field for field in definition.selected_fields
        if field.key == "chunk_count"
    ]

    assert len(chunk_count_fields) == 1

    query = ResourceQueryBuilder().build_list_query(
        "knowledge-sources",
        "enterprise",
        page=1,
        page_size=20,
        search=None,
        filters=None,
    )
    selected = str(query.rows_statement)

    assert selected.count("knowledge_sources.chunk_count") == 1


@pytest.mark.asyncio
async def test_governance_transition_is_tenant_scoped_and_audited():
    source_id = uuid4()
    updated_at = datetime.now(timezone.utc)
    captured: dict[str, Any] = {"audits": []}

    class UnitOfWork:
        async def lock_source(self, requested_source_id):
            assert requested_source_id == source_id
            return {
                "id": source_id,
                "user_id": "document-owner",
                "name": "Source",
                "status": "active",
                "approval_status": "pending_review",
                "visibility_scope": "internal",
                "approved_by": None,
                "approved_at": None,
                "updated_at": updated_at,
            }

        async def update_source(self, requested_source_id, **values):
            assert requested_source_id == source_id
            return {
                "id": source_id,
                "approval_status": values["approval_status"],
                "visibility_scope": values["visibility_scope"],
                "status": "active",
                "approved_by": values["approved_by"],
                "approved_at": values["approved_at"],
                "updated_at": values["updated_at"],
            }

        async def source_ingestion_ready(self, requested_source_id):
            assert requested_source_id == source_id
            return True

        async def append_audit_event(self, **values):
            captured["audits"].append(values)

    class Repository(TenantKnowledgeRepository):
        def __init__(self):
            pass

        @asynccontextmanager
        async def transaction(self, tenant_id):
            captured["tenant_id"] = tenant_id
            yield UnitOfWork()

    service = TenantKnowledgeService(Repository())
    result = await service.transition_source(
        tenant_identity(),
        source_id,
        action=GovernanceAction.APPROVE,
        reason="Reviewed",
        visibility_scope=None,
        expected_updated_at=updated_at,
    )

    assert result["approval_status"] == "approved"
    assert len(captured["audits"]) == 1
    assert captured["audits"][0]["action"] == "knowledge_source.approve"
    assert captured["tenant_id"] == "enterprise"


def test_tenant_api_uses_authenticated_identity_and_live_service(monkeypatch):
    overview = {
        "tenant_id": "enterprise",
        "tenant_name": "Enterprise",
        "as_of": datetime.now(timezone.utc),
        "counts": {
            "legal_entities": 2,
            "projects": 3,
            "units": 4,
            "active_units": 2,
            "investment_opportunities": 1,
            "knowledge_sources": 5,
            "knowledge_chunks": 20,
            "customer_profiles": 24,
            "surveys": 3,
        },
        "governance": {
            "approval": {"approved": 2},
            "ingestion": {"active": 2},
            "visibility": {"internal": 2},
            "versioned": 1,
            "effective_dated": 1,
            "with_citations": 0,
            "with_audit": 1,
        },
        "recent_activity": [],
    }

    async def fake_overview(identity):
        assert identity.tenant_id == "enterprise"
        assert identity.subject == "admin@example.test"
        return overview

    monkeypatch.setattr(
        "leobot_router.leobot_tenant_knowledge_router.service.overview",
        fake_overview,
    )
    invalidated_tenants = []

    async def invalidate_overview(tenant_id):
        invalidated_tenants.append(tenant_id)

    monkeypatch.setattr(
        "leobot_router.leobot_tenant_knowledge_router.service.invalidate_overview_cache",
        invalidate_overview,
    )
    client = TestClient(make_app())
    response = client.get("/api/v1/tenant-knowledge/overview")
    refreshed = client.get("/api/v1/tenant-knowledge/overview?refresh=true")

    assert response.status_code == 200
    assert refreshed.status_code == 200
    assert invalidated_tenants == ["enterprise"]
    assert response.json()["counts"]["knowledge_chunks"] == 20
    assert response.json()["counts"]["customer_profiles"] == 24
    assert response.json()["counts"]["surveys"] == 3
    assert response.json()["tenant_id"] == "enterprise"


def test_dashboard_alias_renders_management_shell_in_development(monkeypatch):
    monkeypatch.setattr(admin_routes, "keycloak_openid", None)
    monkeypatch.setattr(admin_routes, "keycloak_enabled", False)
    monkeypatch.setattr(admin_routes, "LEOBOT_DEV_MODE", True)
    monkeypatch.setattr(
        admin_routes,
        "get_session_from_redis",
        lambda session_id: {
            "user": {
                "sub": "local:1",
                "preferred_username": "ceo",
                "name": "Demo CEO",
                "email": "ceo@example.test",
                "tenant_id": "enterprise_demo",
                "realm_access": {"roles": ["leo-admin", "CEO"]},
            },
            "token": {"auth_provider": "local"},
        } if session_id == "test-session" else None,
    )
    app = FastAPI()
    app.include_router(admin_routes.router)
    client = TestClient(app)

    login_response = client.get("/dashboard")
    assert login_response.status_code == 200
    assert 'id="login-form"' in login_response.text

    response = client.get("/dashboard?sid=test-session")

    assert response.status_code == 200
    assert 'action="/admin/logout"' in response.text
    assert 'action="/_leoai/sso/logout"' not in response.text
    registered_paths = set(app.openapi()["paths"])
    assert "/admin/logout" in registered_paths
    assert "/_leoai/sso/login" not in registered_paths
    assert "/_leoai/sso/me" not in registered_paths
    assert "/_leoai/sso/logout" not in registered_paths
    deleted_sessions = []
    monkeypatch.setattr(
        admin_routes.REDIS_CLIENT,
        "delete",
        deleted_sessions.append,
    )
    logout_response = client.post(
        "/admin/logout",
        data={"sid": "test-session"},
        follow_redirects=False,
    )
    assert logout_response.status_code == 303
    assert logout_response.headers["location"] == "/admin/login"
    assert deleted_sessions == ["test-session"]
    assert "Real Estate Data &amp; Knowledge" in response.text
    assert "Portfolio Data" in response.text
    assert "Knowledge Source Health" in response.text
    assert "Approved Sources" not in response.text
    assert "/resources/css/dashboard.css" in response.text
    assert "/resources/js/admin/dashboard/i18n.js" in response.text
    assert "/resources/js/admin/dashboard/app.utils.js" in response.text
    assert response.text.index(
        "/resources/js/admin/dashboard/app.utils.js"
    ) < response.text.index("/resources/js/admin/dashboard/app.js")
    assert "/resources/js/admin/dashboard/app.js" in response.text
    assert "<style" not in response.text
    assert "<script nonce=" not in response.text
    assert 'id="dashboard-language"' in response.text
    assert 'id="sidebar-collapse"' in response.text
    sidebar_html = response.text.split('<aside id="sidebar"', 1)[1].split(
        "</aside>", 1
    )[0]
    sidebar_controls = sidebar_html.count("<a ") + sidebar_html.count("<button ")
    assert sidebar_html.count('data-bs-toggle="tooltip"') == sidebar_controls
    assert sidebar_html.count('data-bs-placement="right"') == sidebar_controls
    assert sidebar_html.count('data-tooltip-i18n="') == sidebar_controls
    assert " title=" not in sidebar_html
    assert 'data-i18n="tenantKnowledgeManagement"' in response.text
    assert 'data-i18n-aria-label="language"' in response.text
    assert 'id="executive-view"' in response.text
    assert 'id="enterprise-chat-view"' in response.text
    assert 'id="customer-profiles-view"' in response.text
    assert 'id="customer-profile-modal"' in response.text
    assert 'id="customer-profiles-new"' in response.text
    assert 'id="customer-profiles-import"' in response.text
    assert 'data-view-link="role-permissions"' in response.text
    assert 'id="role-permissions-view"' in response.text
    assert 'id="role-groups-list"' in response.text
    assert 'id="identity-role-select"' in response.text
    assert 'id="identity-view-capabilities"' in response.text
    assert 'id="identity-manage-capabilities"' in response.text
    assert 'id="new-record"' in response.text
    assert 'id="import-records"' in response.text
    assert 'id="data-import-modal"' in response.text
    assert 'id="knowledge-source-upload-modal"' in response.text
    assert 'id="public-share-modal"' in response.text
    assert 'id="knowledge-source-upload-slug"' in response.text
    assert 'value="ebook"' in response.text
    assert 'value="image"' in response.text
    assert 'value="course_lecture"' in response.text
    assert 'value="presentation_slides"' in response.text
    assert 'value="property_listing"' in response.text
    assert 'value="project_brochure"' in response.text
    assert 'value="floor_plan"' in response.text
    assert 'value="property_valuation"' in response.text
    assert 'value="hotel_property_profile"' in response.text
    assert 'value="travel_itinerary"' in response.text
    assert 'value="homestay_guesthouse_profile"' in response.text
    assert 'value="restaurant_profile"' in response.text
    assert 'value="travel_agency_profile"' in response.text
    assert 'value="amusement_park_profile"' in response.text
    assert 'value="course_syllabus"' in response.text
    assert 'value="lecture_notes"' in response.text
    assert 'data-i18n-label="realEstateKnowledgeTypeGroup"' in response.text
    assert 'data-i18n-label="lodgingKnowledgeTypeGroup"' in response.text
    assert 'data-i18n-label="foodBeverageKnowledgeTypeGroup"' in response.text
    assert 'data-i18n-label="toursTransportKnowledgeTypeGroup"' in response.text
    assert 'data-i18n-label="entertainmentEventsKnowledgeTypeGroup"' in response.text
    assert 'data-i18n-label="educationKnowledgeTypeGroup"' in response.text
    assert 'id="knowledge-source-workspace"' in response.text
    assert 'id="knowledge-upload-progress-panel"' in response.text
    assert 'id="knowledge-source-upload-body"' in response.text
    assert 'knowledgeUploadLockedHint' in response.text
    progress_panel = response.text[response.text.index('id="knowledge-upload-progress-panel"'):response.text.index('id="knowledge-upload-dropzone"')]
    assert 'id="knowledge-source-upload-result"' in progress_panel
    assert 'data-upload-step="upload"' in response.text
    assert 'data-upload-step="extract"' in response.text
    assert 'data-upload-step="embed"' in response.text
    assert 'data-upload-step="index"' in response.text
    assert 'id="knowledge-upload-dropzone"' in response.text
    for role in (
        "Super Admin",
        "CEO / Executive",
        "Business Director",
        "Sales",
        "PR, Branding & Marketing",
        "HR",
        "IT & Security",
        "Finance",
        "Accounting",
        "Legal & Compliance",
        "Office Administration",
        "Business Partner",
    ):
        assert f'value="{role}"' in response.text
    assert 'data-role-permissions=' in response.text
    assert (
        'id="enterprise-chat-input" class="form-control" rows="1"'
        in response.text
    )
    assert 'id="enterprise-chat-composer-hint"' in response.text
    assert 'aria-describedby="enterprise-chat-composer-hint"' in response.text
    assert 'enterkeyhint="send"' in response.text
    assert 'data-i18n-aria-label="sendQuestion"' in response.text
    assert 'id="record-delete-modal"' in response.text
    assert 'id="project-profiles-modal"' in response.text
    assert 'id="access-restricted-view"' in response.text
    assert 'id="enterprise-chat-form"' in response.text
    assert 'id="enterprise-source-picker"' in response.text
    assert 'id="enterprise-source-search"' in response.text
    assert 'id="enterprise-knowledge-summary-panel"' in response.text
    assert "enterprise-knowledge-summary-compact" in response.text
    assert "enterprise-open-sources" in response.text
    assert 'data-view-link="enterprise-chat"' in response.text
    platform_position = response.text.index('data-i18n="platform"')
    workspace_position = response.text.index('data-i18n="ceoWorkspace"')
    assert platform_position < workspace_position
    assert 'id="enterprise-question-groups"' in response.text
    assert 'id="enterprise-question-search"' in response.text
    dashboard_js = (
        Path(__file__).parents[2] / "resources/js/admin/dashboard/app.js"
    ).read_text()
    dashboard_templates = (
        Path(__file__).parents[2]
        / "resources/templates/admin/views/dashboard-templates.html"
    ).read_text()
    assert "dashboard-template-enterprise-question-groups" in dashboard_templates
    assert "dashboard-template-enterprise-chat-message" in dashboard_templates
    assert "dashboard-template-enterprise-chat-loading" in dashboard_templates
    assert "dashboard-template-enterprise-chat-evidence" in dashboard_templates
    enterprise_chat_js = (
        Path(__file__).parents[2]
        / "resources/js/admin/dashboard/enterprise-chat.js"
    ).read_text()
    assert 'api(`${apiBase}/enterprise-chat`, {' not in dashboard_js
    assert '${this.apiBase}/enterprise-chat' in enterprise_chat_js
    assert '"enterprise-chat"' in dashboard_js
    assert "performance-summary-strip" in dashboard_templates
    assert "performanceActionAvailability" in dashboard_js
    assert 'wrapper.className = "enterprise-chat-table-wrap"' in enterprise_chat_js
    assert 'table.classList.add("enterprise-chat-table")' in enterprise_chat_js
    assert "pre > code.language-mermaid" in enterprise_chat_js
    assert "window.mermaid.run" in enterprise_chat_js
    assert "enterprise-response-" in enterprise_chat_js
    assert "<li" not in enterprise_chat_js
    app_utils_js = Path(__file__).parents[2].joinpath(
        "resources/js/admin/dashboard/app.utils.js"
    ).read_text(encoding="utf-8")
    assert "finiteNumber(value)" in app_utils_js
    assert 'formatMetricValue(metric, "target_value")' in dashboard_js
    assert "Number(metric.value) - Number(metric.target_value)" not in dashboard_js
    assert "knowledgeSourceAnalytics" in dashboard_js
    assert "overview-module-card {{variantClass}}" in dashboard_templates
    assert "performance-project-select" in dashboard_js
    assert "chart-utils.js" in response.text
    assert "chartjs-chart-funnel@4.2.5" in response.text
    assert "renderSalesFunnel" in dashboard_js
    assert "data-sales-funnel-chart" in dashboard_templates
    assert dashboard_templates.index("data-sales-funnel-chart") < (
        dashboard_templates.index("performance-metric-grid")
    )
    assert dashboard_templates.count("data-sales-funnel-chart") == 1
    chart_utils_js = (
        Path(__file__).parents[2]
        / "resources/js/admin/dashboard/chart-utils.js"
    ).read_text()
    assert 'type: "funnel"' in chart_utils_js
    assert "ChartDataLabels" in chart_utils_js
    assert "performanceProjectId" in dashboard_js
    assert ".slice(0, 10)" in dashboard_js
    assert 'data-performance-action="{{action}}"' in dashboard_templates
    assert 'aria-label="{{buttonLabel}}: {{text}}"' in dashboard_templates
    assert "showView(action, {quickFilters})" in dashboard_js
    assert "performanceActionContracted" in dashboard_js
    assert "performanceActionOpportunities" in dashboard_js
    assert "metricName" in dashboard_js
    assert '"X-Dashboard-Role": state.role' in dashboard_js
    sidebar_js = (
        Path(__file__).parents[2]
        / "resources/js/admin/dashboard/sidebar.js"
    ).read_text()
    assert "initializeTooltips()" in sidebar_js
    assert "LeoDashboardSidebar" in sidebar_js
    assert "const on = (selector, eventName, handler)" in dashboard_js
    assert "const resizeEnterpriseChatInput" in dashboard_js
    assert 'on("#enterprise-chat-input", "input", resizeEnterpriseChatInput)' in dashboard_js
    assert "window.LeoDashboardUtils.create" in dashboard_js
    assert 'placement: "right"' in sidebar_js
    assert 'trigger: "hover focus"' in sidebar_js
    assert "show: 300" in sidebar_js
    assert "hide: 100" in sidebar_js
    assert 'offset: [0, 10]' in sidebar_js
    assert 'container: "body"' in sidebar_js
    assert 'customClass: "sidebar-tooltip"' in sidebar_js
    assert 'fallbackPlacements: ["right", "bottom", "top"]' in sidebar_js
    assert "bootstrap.Tooltip.getInstance(element)" in sidebar_js
    assert "new MutationObserver(" in dashboard_js
    assert "sidebarController.refreshTooltipElements()" in dashboard_js
    dashboard_css = (
        Path(__file__).parents[2] / "resources/css/dashboard.css"
    ).read_text()
    assert "performance-action-list" in dashboard_css
    assert "align-items: stretch;" in dashboard_css
    assert "body.enterprise-chat-active .hero {\n  display: none;" in dashboard_css
    assert "height: calc(100dvh - 100px);" in dashboard_css
    assert "min-height: calc(100dvh - 68px);" in dashboard_css
    assert "position: sticky;" in dashboard_css
    assert "max-height: 144px;" in dashboard_css
    assert "env(safe-area-inset-bottom)" in dashboard_css
    assert "overscroll-behavior: contain;" in dashboard_css
    assert "--bs-tooltip-bg: #202938" in dashboard_css
    assert "--bs-tooltip-color: #ffffff" in dashboard_css
    assert "--bs-tooltip-padding-x: 12px" in dashboard_css
    assert "--bs-tooltip-padding-y: 7px" in dashboard_css
    assert "--bs-tooltip-font-size: 12px" in dashboard_css
    assert "--bs-tooltip-border-radius: 6px" in dashboard_css
    assert "--bs-tooltip-max-width: 240px" in dashboard_css
    assert "font-weight: 500" in dashboard_css
    assert ".enterprise-chat-table-wrap" in dashboard_css
    assert ".enterprise-message-body td.is-numeric" in dashboard_css
    assert "width: min(94%, 920px)" in dashboard_css
    assert ".enterprise-response-list" in dashboard_css
    assert ".enterprise-mermaid-card" in dashboard_css
    assert "canAccessView" in dashboard_js
    assert "openRecordEditor" in dashboard_js
    assert "openDataImport" in dashboard_js
    assert "openKnowledgeSourceUpload" in dashboard_js
    assert "uploadKnowledgeSource" in dashboard_js
    assert '"CEO / Executive"' in dashboard_js
    assert '"Business Director"' in dashboard_js
    assert '"Legal & Compliance"' in dashboard_js
    assert "knowledge-source-summary-grid" in dashboard_templates
    assert "dashboard-template-metric-related-reports" in dashboard_templates
    assert "dashboard-template-aggregation-rule-builder" in dashboard_templates
    assert "data-aggregation-grain" in dashboard_templates
    assert "data-record-action" not in dashboard_templates
    assert "renderMetricDetail" in dashboard_js
    assert "bindMetricAggregationBuilder" in dashboard_js
    assert '["owner_unit","ownerUnit",this.roleOrder]' in dashboard_js or (
        '["owner_unit","ownerUnit",this.roleOrder]' in
        Path(__file__).parents[2].joinpath(
            "resources/js/admin/dashboard/config.js"
        ).read_text(encoding="utf-8")
    )
    assert '["owner_unit","ownerUnit"]' in Path(__file__).parents[2].joinpath(
        "resources/js/admin/dashboard/config.js"
    ).read_text(encoding="utf-8")
    assert '["metrics"].includes(view)' not in dashboard_js
    assert '["units", "metrics"].includes(view)' in dashboard_js
    assert "dashboard-template-opportunity-map" in dashboard_templates
    assert 'data-opportunity-map-iframe' in dashboard_templates
    assert "https://www.google.com/maps?q=" in dashboard_js
    assert 'renderOpportunityMap(record, true)' in dashboard_js
    assert 'const opportunity = source && typeof source === "object" ? source : {};' in dashboard_js
    assert 'map: renderOpportunityMap(opportunity)' in dashboard_js
    assert 'id="opportunity-analysis-map"' in dashboard_templates
    assert "frame-src 'self' https://www.google.com https://maps.google.com" in response.headers[
        "content-security-policy"
    ]
    assert "style-src 'self' 'unsafe-inline'" in response.headers[
        "content-security-policy"
    ]
    assert "worker-src 'self' blob:" in response.headers[
        "content-security-policy"
    ]
    assert "font-src 'self' data:" in response.headers[
        "content-security-policy"
    ]
    style_csp = next(
        part
        for part in response.headers["content-security-policy"].split(";")
        if part.strip().startswith("style-src ")
    )
    assert "nonce-" not in style_csp
    assert "const appendAction = " in dashboard_js
    assert "knowledge-source-footer-actions" in dashboard_js
    assert "window.LeoDashboardApplication = DashboardApplication" in dashboard_js
    dom_helper_declaration = dashboard_js.index(
        "const $ = window.LeoAdminDom.byId.bind(window.LeoAdminDom)"
    )
    logout_csrf_use = dashboard_js.index('$("admin-logout-csrf")')
    assert dom_helper_declaration >= 0
    assert dom_helper_declaration < logout_csrf_use
    assert "Handlebars.templates" in dashboard_js
    assert "Handlebars.compile" not in dashboard_js
    assert "/resources/js/admin/templates.precompiled.js" in response.text
    assert "/resources/js/admin/dashboard/ownership.js" in response.text
    assert "/resources/js/admin/dashboard/sidebar.js" in response.text
    assert "/resources/js/admin/dashboard/management-actions.js" in response.text
    assert '["owner_subject", "owner", "user-select", true]' in (
        Path(__file__).parents[2]
        / "resources/js/admin/dashboard/config.js"
    ).read_text()
    ownership_js = (
        Path(__file__).parents[2]
        / "resources/js/admin/dashboard/ownership.js"
    ).read_text()
    assert '"/api/v1/dashboard-user-options"' in ownership_js
    assert "populateSelect(select" in ownership_js
    assert 'await ownership.ensureUsers();' in dashboard_js
    assert 'class="form-select owner-user-select"' in (
        Path(__file__).parents[2]
        / "resources/templates/admin/views/modals/management-action.html"
    ).read_text()
    assert 'render("overview-stats"' in dashboard_js
    assert "|| valueTexts[state.language]?.[key]" in dashboard_js
    i18n_js = (
        Path(__file__).parents[2]
        / "resources/js/admin/dashboard/i18n.js"
    ).read_text()
    assert "|| this.valueTexts[language]?.[key]" in i18n_js
    i18n_vi = (
        Path(__file__).parents[2]
        / "resources/js/admin/dashboard/i18n-texts-vi.js"
    ).read_text()
    assert '"units": "căn"' in i18n_vi
    assert re.search(r"`\s*<", dashboard_js) is None
    assert re.search(r"""["']\s*<\s*[A-Za-z!]""", dashboard_js) is None
    assert "{% raw %}" in dashboard_templates
    assert 'id="dashboard-template-overview-stats"' in dashboard_templates
    assert 'id="dashboard-template-project-performance"' in dashboard_templates
    assert 'id="dashboard-template-knowledge-content-summary"' in dashboard_templates
    assert 'id="dashboard-template-opportunity-detail"' in dashboard_templates
    assert "opportunity-analysis-summary" in dashboard_templates
    assert "opportunity-scenario-columns" in dashboard_templates
    assert "investment-opportunity-name-button" in dashboard_templates
    assert "investment-opportunity-row-icon" in dashboard_templates
    assert "investment-pipeline-counts" in dashboard_templates
    assert "opportunity-scenario-card-{{tone}}" in dashboard_templates
    assert 'id="dashboard-template-executive-actions"' in dashboard_templates
    assert "data-create-management-action" in dashboard_templates
    assert "data-management-action-status" in dashboard_templates
    assert "executive-action-toolbar" in dashboard_templates
    assert "executive-action-filter" in dashboard_templates
    sidebar_template = (
        Path(__file__).parents[2]
        / "resources/templates/admin/views/sidebar.html"
    ).read_text()
    assert 'data-i18n="portfolioSales"' in sidebar_template
    assert 'data-i18n="customerKnowledge"' in sidebar_template
    assert 'data-i18n="insightsOperations"' in sidebar_template
    assert sidebar_template.index("view=projects") < sidebar_template.index("view=units")
    assert sidebar_template.index("view=units") < sidebar_template.index("view=opportunities")
    assert sidebar_template.index("view=customer-profiles") < sidebar_template.index("view=surveys")
    assert sidebar_template.index("view=knowledge-sources") < sidebar_template.index('id="administration-nav-toggle"')
    assert "[data-sidebar-nav-group]" in dashboard_js
    assert "management-action-modal" in (
        Path(__file__).parents[2]
        / "resources/templates/admin/views/modals/management-action.html"
    ).read_text()
    management_actions_js = (
        Path(__file__).parents[2]
        / "resources/js/admin/dashboard/management-actions.js"
    ).read_text()
    assert "async open(mode" in management_actions_js
    assert "async submit(event)" in management_actions_js
    assert "async changeStatus(actionId, status)" in management_actions_js
    assert 'action?.status === "resolved"' in management_actions_js
    assert "resolution: action.resolution || null" in management_actions_js
    assert "responsible-team-select" in dashboard_js
    assert "responsibleTeamLabel" in dashboard_js
    assert "responsible-team-display" in dashboard_css
    assert "this.teamChoices" in management_actions_js
    assert ".responsible-team-detail-select" in dashboard_css
    dashboard_css = (
        Path(__file__).parents[2]
        / "resources/css/dashboard.css"
    ).read_text()
    assert "#record-modal.opportunity-analysis-modal .modal-dialog" in dashboard_css
    assert "width: min(1320px, calc(100vw - 3rem))" in dashboard_css
    assert "#record-modal.opportunity-analysis-modal .opportunity-scenario-columns" in dashboard_css
    assert "/resources/js/admin/mathjax-config.js" in response.text
    assert "https://cdn.jsdelivr.net/npm/mathjax@4/tex-svg.js" in response.text
    enterprise_service_py = (
        Path(__file__).parents[2]
        / "leoai/enterprise/service.py"
    ).read_text()
    assert "MathJax-compatible LaTeX" in enterprise_service_py
    assert "window.MathJax" in (
        Path(__file__).parents[2]
        / "resources/js/admin/mathjax-config.js"
    ).read_text()
    assert "versionWarnings: false" in (
        Path(__file__).parents[2]
        / "resources/js/admin/mathjax-config.js"
    ).read_text()
    assert "enterprise-response-entity-detail" in enterprise_chat_js
    assert "entityMatchConfidence" in enterprise_chat_js
    assert '"$"' in (
        Path(__file__).parents[2]
        / "resources/js/admin/mathjax-config.js"
    ).read_text()
    assert "typesetPromise" in enterprise_chat_js
    assert "mathRenderQueue" in enterprise_chat_js
    assert "linkEvidenceCitations" in enterprise_chat_js
    assert 'link.href = `#${messageId}-evidence-${reference}`' in enterprise_chat_js
    assert "details.open = true" in enterprise_chat_js
    assert 'target.classList.add("is-highlighted")' in enterprise_chat_js
    assert "targetId" in dashboard_templates
    precompiled_templates = (
        Path(__file__).parents[2]
        / "resources/js/admin/templates.precompiled.js"
    ).read_text()
    assert 'n["dashboard-template-knowledge-content-summary"]' in precompiled_templates
    assert "dashboard-template-opportunity-detail" in precompiled_templates
    assert "opportunity-scenario-columns" in precompiled_templates
    assert "investment-opportunity-name-button" in precompiled_templates
    assert "dashboard-template-executive-action-toolbar" in precompiled_templates
    assert "dashboard-template-executive-actions" in precompiled_templates
    assert response.text.index("handlebars@latest/dist/handlebars.runtime.min.js") < response.text.index(
        "/resources/js/admin/dashboard/app.js"
    )
    assert 'id="dashboard-template-overview-stats"' in response.text
    assert "document.querySelector" not in dashboard_js
    assert "/resources/js/admin/core/dom.js" in response.text
    assert "/resources/js/admin/dashboard/config.js" in response.text
    assert "/resources/js/admin/dashboard/enterprise-chat.js" in response.text
    assert "/resources/js/admin/dashboard/knowledge-sources.js" in response.text
    assert "/resources/js/admin/dashboard/enterprise-chat.js" in response.text
    assert "source_ids: this.state.enterpriseKnowledge.documentScoped" in enterprise_chat_js
    assert "knowledge.documentScoped = false" in (
        Path(__file__).parents[2]
        / "resources/js/admin/dashboard/knowledge-sources.js"
    ).read_text()
    assert "knowledge.documentScoped = true" in (
        Path(__file__).parents[2]
        / "resources/js/admin/dashboard/knowledge-sources.js"
    ).read_text()
    assert "XMLHttpRequest" in dashboard_js
    assert "updateKnowledgeUploadProgress" in dashboard_js
    assert "knowledgeUploadMaxProgress" in dashboard_js
    assert "if (requestedPercent < knowledgeUploadMaxProgress)" in dashboard_js
    assert "progress: compactNumber(displayedPercent)" in dashboard_js
    assert "await enterpriseSources.refresh()" in dashboard_js
    assert "knowledge-public-qr" in (
        Path(__file__).parents[2]
        / "resources/templates/admin/views/dashboard-templates.html"
    ).read_text()
    assert "/api/v1/public/knowledge/${encodeURIComponent(record.public_slug)}/qr.png" in dashboard_js
    assert "freezeKnowledgeUploadForm" in dashboard_js
    assert "restoreKnowledgeUploadForm" in dashboard_js
    assert 'form.getAttribute("aria-busy") === "true"' in dashboard_js
    assert 'hide.bs.modal' in dashboard_js
    assert "extractingKnowledgeSource" in dashboard_js
    assert "Math.round(Math.min(percent, 100) * 0.25)" in dashboard_js
    knowledge_sources_js = (
        Path(__file__).parents[2]
        / "resources/js/admin/dashboard/knowledge-sources.js"
    ).read_text()
    assert "async load({force = false, preserveSelection = true} = {})" in knowledge_sources_js
    assert "async refresh()" in knowledge_sources_js
    dashboard_config_js = (
        Path(__file__).parents[2]
        / "resources/js/admin/dashboard/config.js"
    ).read_text()
    assert '"knowledge-sources": {' in dashboard_config_js
    assert 'label: t("summary")' in dashboard_js
    assert "record.summary" in dashboard_js

    assert "openRecordDeleteModal" in dashboard_js
    assert "editRecordAction" in dashboard_js
    assert 'data-view-link="executive-brief"' in response.text
    assert 'data-view-link="investment-pipeline"' in response.text
    assert 'data-view-link="project-performance"' in response.text
    assert response.text.count('data-view-link="customer-profiles"') == 1
    assert 'data-i18n="navLeads"' not in response.text
    assert 'data-i18n="navCustomers"' not in response.text
    assert "font-awesome" not in response.text.casefold()
    assert "nonce-" in response.headers["content-security-policy"]
    csp_parts = response.headers["content-security-policy"].split(";")
    script_csp = next(part for part in csp_parts if part.strip().startswith("script-src "))
    assert "unsafe-inline" not in script_csp
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"


def test_survey_management_is_wired_to_dashboard_i18n():
    templates_dir = (
        Path(__file__).parents[2] / "resources/templates/admin/views"
    )
    surveys_html = (templates_dir / "surveys.html").read_text()
    survey_modal_html = (
        templates_dir / "modals/survey-response.html"
    ).read_text()
    dashboard_js = (
        Path(__file__).parents[2]
        / "resources/js/admin/dashboard/app.js"
    ).read_text()
    survey_js = (
        Path(__file__).parents[2]
        / "resources/js/admin/survey/management.js"
    ).read_text()
    dashboard_html = (
        Path(__file__).parents[2]
        / "resources/templates/admin/dashboard.html"
    ).read_text()
    survey_templates = (
        templates_dir / "survey-templates.html"
    ).read_text()
    vietnamese_texts = (
        Path(__file__).parents[2]
        / "resources/js/admin/dashboard/i18n-texts-vi.js"
    ).read_text()

    assert 'data-i18n="surveyManagement"' in surveys_html
    assert 'data-i18n="surveyCompletionRate"' in surveys_html
    assert 'data-i18n-placeholder="searchSurveysPlaceholder"' in surveys_html
    assert 'data-i18n="surveyResponseDetails"' in survey_modal_html
    assert "language: state.language" in dashboard_js
    assert 'window.LeoDashboardI18n?.text(state.language' in survey_js
    assert 't("surveyListRange"' in survey_js
    assert 't("surveyPublishedToast")' in survey_js
    assert "handlebars@latest/dist/handlebars.runtime.min.js" in dashboard_html
    assert "/resources/js/admin/templates.precompiled.js" in dashboard_html
    assert 'id="survey-template-rows"' in survey_templates
    assert 'id="survey-template-response-detail"' in survey_templates
    assert 'id="survey-template-question-analytics"' in survey_templates
    assert "`<" not in survey_js
    assert '"surveyManagement": "Quản lý khảo sát"' in vietnamese_texts


@pytest.mark.parametrize(
    ("role", "path"),
    [
        ("Director", "/api/v1/tenant-knowledge/resources/legal-entities"),
        ("Sales", "/api/v1/tenant-knowledge/resources/opportunities"),
        (
            "Sales",
            "/api/v1/tenant-knowledge/executive/investment-pipeline",
        ),
        ("Sales", "/api/v1/tenant-knowledge/resources/audit-events"),
    ],
)
def test_restricted_roles_cannot_open_dashboard_data(role, path):
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[require_authenticated_admin] = lambda: {
        "session_id": "test-session",
        "subject": f"local:{role.lower()}",
        "tenant_id": "enterprise",
        "roles": ["leo-admin", role],
        "development": True,
    }

    response = TestClient(app).get(path)

    assert response.status_code == 403
    assert role in response.json()["detail"]


def test_active_dashboard_role_is_used_for_authorization():
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[require_authenticated_admin] = lambda: {
        "session_id": "test-session",
        "subject": "keycloak:user",
        "tenant_id": "enterprise",
        "roles": ["leo-admin", "CEO", "Sales"],
    }

    response = TestClient(app).get(
        "/api/v1/tenant-knowledge/resources/legal-entities",
        headers={"X-Dashboard-Role": "Sales"},
    )

    assert response.status_code == 403
    assert "Sales" in response.json()["detail"]


def test_ceo_permissions_cannot_be_reduced_by_stale_custom_data():
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[require_authenticated_admin] = lambda: {
        "session_id": "test-session",
        "subject": "local:1",
        "tenant_id": "enterprise",
        "roles": ["leo-admin", "CEO"],
        "permissions": {
            "legal-entities": {"view": False, "manage": False},
        },
        "development": True,
    }

    response = TestClient(app).get(
        "/api/v1/tenant-knowledge/resources/legal-entities"
    )

    assert response.status_code == 200


@pytest.mark.parametrize("role", ["Super Admin", "CEO / Executive"])
def test_executive_privileged_roles_always_manage_every_entity(role):
    permissions = normalize_executive_permissions(
        role,
        {
            entity: {"view": False, "manage": False}
            for entity in default_executive_permissions(role)
        },
    )

    assert len(permissions) == 16
    assert all(actions == {"view": True, "manage": True}
               for actions in permissions.values())


@pytest.mark.parametrize("role", ["Super Admin", "CEO / Executive"])
def test_real_estate_seed_grants_full_privileged_permissions(role):
    script = (
        Path(__file__).parents[2]
        / "data_seeding"
        / "real_estate_seed_all_tables.sql"
    ).read_text(encoding="utf-8")
    username = "superadmin" if role == "Super Admin" else "ceo"
    user_row = next(
        line for line in script.splitlines()
        if f"'local:{username}'" in line
    )

    assert user_row.count('"view": true') == 16
    assert user_row.count('"manage": true') == 16


def test_manage_permission_is_required_for_knowledge_governance():
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[require_authenticated_admin] = lambda: {
        "session_id": "test-session",
        "subject": "local:2",
        "tenant_id": "enterprise",
        "roles": ["leo-admin", "Director"],
        "permissions": {
            "knowledge-sources": {"view": True, "manage": False},
        },
        "development": True,
    }

    response = TestClient(app).post(
        f"/api/v1/tenant-knowledge/knowledge-sources/{uuid4()}/governance",
        json={"action": "approve"},
    )

    assert response.status_code == 403


def test_development_identity_precedes_keycloak(monkeypatch):
    monkeypatch.setattr(admin_routes, "LEOBOT_DEV_MODE", True)
    monkeypatch.setattr(admin_routes, "keycloak_openid", object())
    monkeypatch.setenv("LEO_DEFAULT_TENANT_ID", "enterprise_demo")
    monkeypatch.setattr(
        admin_routes,
        "get_session_from_redis",
        lambda session_id: {
            "user": {
                "sub": "local:1",
                "preferred_username": "ceo",
                "tenant_id": "enterprise_demo",
                "realm_access": {"roles": ["leo-admin", "CEO"]},
            },
        } if session_id == "development-session" else None,
    )

    principal = admin_routes.require_authenticated_admin(
        sid="development-session",
        authorization=None,
    )

    assert principal["tenant_id"] == "enterprise_demo"
    assert principal["session_id"] == "development-session"
    assert principal["development"] is True


def test_tenant_api_serializes_html_payload_as_json(monkeypatch):
    malicious = "<img src=x onerror=globalThis.injected=true>"

    async def fake_list(identity, resource, **_kwargs):
        assert identity.tenant_id == "enterprise"
        return {
            "items": [{
                "id": uuid4(),
                "name": malicious,
                "summary": "A concise source summary.",
            }],
            "total": 1,
            "page": 1,
            "page_size": 25,
            "has_next": False,
            "filters": {},
        }

    monkeypatch.setattr(
        "leobot_router.leobot_tenant_knowledge_router.service.list_records",
        fake_list,
    )
    response = TestClient(make_app()).get(
        "/api/v1/tenant-knowledge/resources/knowledge-sources"
    )

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/json")
    assert response.json()["items"][0]["name"] == malicious
    assert response.json()["items"][0]["summary"] == "A concise source summary."
    assert "onerror=" in response.text
    assert "text/html" not in response.headers["content-type"]


def test_tenant_resource_list_ignores_session_query_parameter(monkeypatch):
    captured = {}

    async def fake_list(identity, resource, **kwargs):
        captured["filters"] = kwargs["filters"]
        return {
            "items": [],
            "total": 0,
            "page": 1,
            "page_size": 25,
            "has_next": False,
            "filters": {},
        }

    monkeypatch.setattr(
        "leobot_router.leobot_tenant_knowledge_router.service.list_records",
        fake_list,
    )
    response = TestClient(make_app()).get(
        "/api/v1/tenant-knowledge/resources/metrics"
        "?sid=test-session&page=1&page_size=25"
    )

    assert response.status_code == 200
    assert captured["filters"] == {}


def test_metric_query_supports_all_dashboard_filters():
    query = ResourceQueryBuilder().build_list_query(
        "metrics",
        "enterprise",
        page=1,
        page_size=25,
        search=None,
        filters={
            "category": "sales",
            "direction": "higher",
            "owner_unit": "Sales",
            "status": "active",
        },
    )

    assert query.filters == {
        "category": "sales",
        "direction": "higher",
        "owner_unit": "Sales",
        "status": "active",
    }


@pytest.mark.parametrize(
    ("path", "method_name", "payload"),
    [
        (
            "/api/v1/tenant-knowledge/executive/brief",
            "executive_brief",
            {
                "tenant_id": "enterprise",
                "as_of": datetime.now(timezone.utc),
                "brief": {
                    "id": uuid4(),
                    "title": "Enterprise brief",
                    "status": "published",
                    "content": {"headline": "Portfolio stable"},
                },
                "actions": [],
            },
        ),
        (
            "/api/v1/tenant-knowledge/executive/investment-pipeline",
            "investment_pipeline",
            {
                "tenant_id": "enterprise",
                "as_of": datetime.now(timezone.utc),
                "opportunities": [{"id": uuid4(), "name": "Land deal"}],
            },
        ),
        (
            "/api/v1/tenant-knowledge/executive/project-performance",
            "project_performance",
            {
                "tenant_id": "enterprise",
                "as_of": datetime.now(timezone.utc),
                "projects": [{"id": uuid4(), "name": "River Park"}],
            },
        ),
    ],
)
def test_executive_workspace_api_uses_authenticated_tenant(
    monkeypatch, path, method_name, payload
):
    async def fake_workspace(identity):
        assert identity.tenant_id == "enterprise"
        assert identity.subject == "admin@example.test"
        return payload

    monkeypatch.setattr(
        "leobot_router.leobot_tenant_knowledge_router.service",
        type("Service", (), {method_name: staticmethod(fake_workspace)})(),
    )

    response = TestClient(make_app()).get(path)

    assert response.status_code == 200
    assert response.json()["tenant_id"] == "enterprise"


def test_opportunity_detail_api_returns_persisted_analysis(monkeypatch):
    opportunity_id = uuid4()

    async def fake_detail(identity, requested_id):
        assert identity.tenant_id == "enterprise"
        assert requested_id == opportunity_id
        return {
            "opportunity": {"id": opportunity_id, "name": "Land deal"},
            "scenarios": [{"scenario_code": "base", "version": 1}],
            "reports": [{"version": 1, "status": "ready_for_review"}],
        }

    monkeypatch.setattr(
        "leobot_router.leobot_tenant_knowledge_router.service.investment_opportunity_detail",
        fake_detail,
    )

    response = TestClient(make_app()).get(
        f"/api/v1/tenant-knowledge/executive/investment-pipeline/{opportunity_id}"
    )

    assert response.status_code == 200
    assert len(response.json()["scenarios"]) == 1
    assert response.json()["reports"][0]["status"] == "ready_for_review"


def test_project_customer_profiles_api_returns_paginated_project_data(monkeypatch):
    project_id = uuid4()

    async def fake_profiles(
        identity, requested_id, *, page, page_size, search, profile_kind
    ):
        assert identity.tenant_id == "enterprise"
        assert requested_id == project_id
        assert (page, page_size, search, profile_kind) == (
            2, 20, "nguyen", "lead"
        )
        return {
            "project_id": project_id,
            "project_name": "ENTERPRISE River Park",
            "items": [{
                "cdp_profile_id": "real-estate-profile-0001",
                "profile_kind": "lead",
                "profile_status": "active",
                "full_name": "Nguyen Minh An",
                "metadata": {"project_id": str(project_id)},
            }],
            "total": 31,
            "page": 2,
            "page_size": 20,
            "has_next": False,
            "lead_count": 31,
            "customer_count": 22,
        }

    monkeypatch.setattr(
        "leobot_router.leobot_tenant_knowledge_router.service.project_customer_profiles",
        fake_profiles,
    )
    response = TestClient(make_app()).get(
        f"/api/v1/tenant-knowledge/executive/project-performance/{project_id}/profiles",
        params={
            "page": 2,
            "page_size": 20,
            "search": "nguyen",
            "profile_kind": "lead",
        },
    )

    assert response.status_code == 200
    assert response.json()["project_name"] == "ENTERPRISE River Park"
    assert response.json()["items"][0]["metadata"]["project_id"] == str(project_id)


def test_customer_profiles_api_returns_all_profile_kinds_and_filters(monkeypatch):
    async def fake_profiles(
        identity, *, page, page_size, search, profile_kind, profile_status
    ):
        assert identity.tenant_id == "enterprise"
        assert (page, page_size, search, profile_kind, profile_status) == (
            3,
            20,
            "river",
            "partner",
            "active",
        )
        return {
            "items": [{
                "cdp_profile_id": "partner-001",
                "profile_kind": "partner",
                "profile_status": "active",
                "full_name": "River Park Partner",
                "survey_count": 2,
                "question_count": 4,
            }],
            "total": 1,
            "page": 3,
            "page_size": 20,
            "has_next": False,
            "kind_counts": {"customer": 18, "lead": 7, "partner": 3},
            "status_counts": {"active": 25, "inactive": 3},
        }

    monkeypatch.setattr(
        "leobot_router.leobot_tenant_knowledge_router.service.customer_profiles",
        fake_profiles,
    )
    response = TestClient(make_app()).get(
        "/api/v1/tenant-knowledge/customer-profiles",
        params={
            "page": 3,
            "page_size": 20,
            "search": "river",
            "profile_kind": "partner",
            "profile_status": "active",
        },
    )

    assert response.status_code == 200
    assert response.json()["items"][0]["profile_kind"] == "partner"
    assert response.json()["kind_counts"]["customer"] == 18


def test_customer_profile_detail_api_returns_recent_activity(monkeypatch):
    async def fake_detail(identity, cdp_profile_id):
        assert identity.tenant_id == "enterprise"
        assert cdp_profile_id == "customer-001"
        return {
            "profile": {
                "cdp_profile_id": cdp_profile_id,
                "profile_kind": "customer",
                "profile_status": "active",
                "full_name": "Nguyen Van An",
            },
            "recent_activity": [
                {
                    "event_type": "survey",
                    "title": "Home buyer survey",
                    "description": "R-1001",
                    "occurred_at": "2026-12-08T08:00:00+07:00",
                    "metadata": {"survey_type": "customer"},
                },
                {
                    "event_type": "document_query",
                    "title": "What is the payment schedule?",
                    "description": "webchat",
                    "occurred_at": "2026-12-07T18:00:00+07:00",
                    "metadata": {"touchpoint_id": "document_agent"},
                },
            ],
        }

    monkeypatch.setattr(
        "leobot_router.leobot_tenant_knowledge_router.service.customer_profile_detail",
        fake_detail,
    )
    response = TestClient(make_app()).get(
        "/api/v1/tenant-knowledge/customer-profiles/customer-001"
    )

    assert response.status_code == 200
    assert response.json()["profile"]["profile_status"] == "active"
    assert [
        item["event_type"] for item in response.json()["recent_activity"]
    ] == ["survey", "document_query"]


def test_customer_profile_api_updates_basic_information(monkeypatch):
    async def fake_update(identity, cdp_profile_id, updates):
        assert identity.tenant_id == "enterprise"
        assert cdp_profile_id == "customer-001"
        assert updates == {
            "full_name": "Nguyen Van Binh",
            "email": None,
            "phone": "0909000111",
            "country": "VN",
            "age": 36,
            "gender": "female",
            "preferred_language": "vi",
            "profile_kind": "customer",
            "profile_status": "active",
        }
        return {
            "cdp_profile_id": cdp_profile_id,
            **updates,
        }

    monkeypatch.setattr(
        "leobot_router.leobot_tenant_knowledge_router.service.update_customer_profile",
        fake_update,
    )
    response = TestClient(make_app()).patch(
        "/api/v1/tenant-knowledge/customer-profiles/customer-001",
        json={
            "full_name": "Nguyen Van Binh",
            "email": None,
            "phone": "0909000111",
            "country": "VN",
            "age": 36,
            "gender": "female",
            "preferred_language": "vi",
            "profile_kind": "customer",
            "profile_status": "active",
        },
    )

    assert response.status_code == 200
    assert response.json()["full_name"] == "Nguyen Van Binh"
    assert response.json()["email"] is None


def test_customer_profile_api_rejects_empty_update():
    response = TestClient(make_app()).patch(
        "/api/v1/tenant-knowledge/customer-profiles/customer-001",
        json={},
    )

    assert response.status_code == 422


def test_customer_profile_delete_requires_manage_permission(monkeypatch):
    async def unexpected_delete(*_args, **_kwargs):
        raise AssertionError("A view-only user must not reach profile deletion.")

    monkeypatch.setattr(
        "leobot_router.leobot_tenant_knowledge_router.service.delete_customer_profile",
        unexpected_delete,
    )
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[require_authenticated_admin] = lambda: {
        "session_id": "test-session",
        "subject": "viewer@example.test",
        "tenant_id": "enterprise",
        "roles": ["leo-admin", "Director"],
        "development": True,
        "permissions": {
            "customer-profiles": {"view": True, "manage": False},
        },
    }

    response = TestClient(app).request(
        "DELETE",
        "/api/v1/tenant-knowledge/customer-profiles/customer-001",
        json={"confirmation": "delete"},
    )

    assert response.status_code == 403


def test_customer_profile_delete_requires_exact_confirmation(monkeypatch):
    async def unexpected_delete(*_args, **_kwargs):
        raise AssertionError("Invalid confirmation must not reach deletion.")

    monkeypatch.setattr(
        "leobot_router.leobot_tenant_knowledge_router.service.delete_customer_profile",
        unexpected_delete,
    )
    response = TestClient(make_app()).request(
        "DELETE",
        "/api/v1/tenant-knowledge/customer-profiles/customer-001",
        json={"confirmation": "yes"},
    )

    assert response.status_code == 422


def test_customer_profile_delete_removes_requested_profile(monkeypatch):
    async def fake_delete(identity, cdp_profile_id):
        assert identity.tenant_id == "enterprise"
        assert cdp_profile_id == "customer-001"

    monkeypatch.setattr(
        "leobot_router.leobot_tenant_knowledge_router.service.delete_customer_profile",
        fake_delete,
    )
    response = TestClient(make_app()).request(
        "DELETE",
        "/api/v1/tenant-knowledge/customer-profiles/customer-001",
        json={"confirmation": "delete"},
    )

    assert response.status_code == 204
    assert response.content == b""


def test_default_executive_permissions_enable_operational_management():
    ceo = default_executive_permissions("CEO / Executive")
    director = default_executive_permissions("Business Director")
    sales = default_executive_permissions("Sales")
    marketing = default_executive_permissions("PR, Branding & Marketing")
    finance = default_executive_permissions("Finance")
    legal = default_executive_permissions("Legal & Compliance")
    super_admin = default_executive_permissions("Super Admin")

    for resource in (
        "legal-entities",
        "projects",
        "units",
        "opportunities",
        "customer-profiles",
    ):
        assert ceo[resource] == {"view": True, "manage": True}
    assert director["legal-entities"]["manage"] is False
    assert director["projects"]["manage"] is True
    assert director["units"]["manage"] is True
    assert director["opportunities"]["manage"] is True
    assert director["customer-profiles"]["manage"] is True
    assert sales["projects"]["manage"] is True
    assert sales["units"]["manage"] is True
    assert sales["opportunities"]["manage"] is False
    assert sales["customer-profiles"]["manage"] is True
    assert marketing["knowledge-sources"]["manage"] is False
    assert marketing["surveys"]["manage"] is False
    assert finance["metrics"] == {"view": True, "manage": True}
    assert not any(
        value["manage"]
        for entity, value in finance.items()
        if entity != "metrics"
    )
    assert legal["legal-entities"]["manage"] is True
    assert legal["knowledge-sources"]["manage"] is True
    assert all(actions == {"view": True, "manage": True}
               for actions in super_admin.values())
    assert all(actions == {"view": True, "manage": True}
               for actions in ceo.values())


def test_metric_crud_models_validate_versions_and_sources():
    created = MetricCreateRequest(
        metric_code="gross_margin",
        name="Gross margin",
        category="finance",
        unit="percent",
        direction="higher",
        aggregation_rule={"aggregation": "weighted_average"},
        freshness_sla_minutes=60,
        owner_unit="Finance",
        source_systems=["warehouse", "warehouse", "accounting"],
    )
    assert created.source_systems == ["warehouse", "accounting"]
    assert created.owner_unit == "Finance"

    updated = MetricUpdateRequest(
        version=created.version,
        aggregation_rule={"aggregation": "latest"},
        source_systems=["warehouse"],
    )
    assert updated.expected_version == 1

    with pytest.raises(ValueError, match="At least one metric field"):
        MetricUpdateRequest(version=1)


def test_metric_aggregation_rule_rejects_non_business_shape():
    with pytest.raises(ValueError, match="grain"):
        MetricCreateRequest(
            metric_code="margin",
            name="Margin",
            owner_unit="Sales",
            aggregation_rule={"grain": "project"},
        )


def test_responsible_team_normalizes_legacy_labels_and_rejects_unknown():
    metric = MetricCreateRequest(
        metric_code="legacy_margin",
        name="Legacy margin",
        owner_unit="Khối Tài chính",
    )
    assert metric.owner_unit == "Finance"

    with pytest.raises(ValueError, match="user role"):
        MetricCreateRequest(
            metric_code="unknown_team",
            name="Unknown team",
            owner_unit="Other department",
        )
    with pytest.raises(ValueError, match="boolean"):
        MetricUpdateRequest(
            version=1,
            aggregation_rule={"missing_is_zero": "yes"},
        )
    with pytest.raises(ValueError, match="at least one"):
        MetricCreateRequest(
            metric_code="margin",
            name="Margin",
            owner_unit="Sales",
            aggregation_rule={"grain": []},
        )


def test_sales_role_cannot_manage_metrics():
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[require_authenticated_admin] = lambda: {
        "session_id": "test-session",
        "subject": "sales@example.test",
        "tenant_id": "enterprise",
        "roles": ["leo-admin", "Sales"],
        "development": True,
    }

    response = TestClient(app).post(
        "/api/v1/tenant-knowledge/resources/metrics",
        json={
            "metric_code": "gross_margin",
            "name": "Gross margin",
            "aggregation_rule": {"aggregation": "latest"},
        },
    )

    assert response.status_code == 403


def test_metric_crud_routes_use_manage_permission(monkeypatch):
    metric_id = uuid4()
    calls = []

    async def create_record(identity, resource, payload):
        calls.append(("create", resource, payload["metric_code"]))
        return {"id": str(metric_id), **payload}

    async def update_record(identity, resource, record_id, payload):
        calls.append(("update", resource, record_id, payload["name"]))
        return {"id": str(record_id), **payload}

    async def delete_record(identity, resource, record_id):
        calls.append(("delete", resource, record_id))

    async def no_cache_invalidation(identity):
        return None

    monkeypatch.setattr(
        "leobot_router.leobot_tenant_knowledge_router.service.create_record",
        create_record,
    )
    monkeypatch.setattr(
        "leobot_router.leobot_tenant_knowledge_router.service.update_record",
        update_record,
    )
    monkeypatch.setattr(
        "leobot_router.leobot_tenant_knowledge_router.service.delete_record",
        delete_record,
    )
    monkeypatch.setattr(
        "leobot_router.leobot_tenant_knowledge_router._invalidate_mutation_caches",
        no_cache_invalidation,
    )
    client = TestClient(make_app())

    created = client.post(
        "/api/v1/tenant-knowledge/resources/metrics",
        json={
            "metric_code": "gross_margin",
            "name": "Gross margin",
            "aggregation_rule": {"aggregation": "latest"},
        },
    )
    updated = client.patch(
        f"/api/v1/tenant-knowledge/resources/metrics/{metric_id}",
        json={"version": 1, "name": "Gross margin KPI"},
    )
    deleted = client.delete(
        f"/api/v1/tenant-knowledge/resources/metrics/{metric_id}"
    )

    assert created.status_code == 201
    assert updated.status_code == 200
    assert deleted.status_code == 204
    assert [call[0] for call in calls] == ["create", "update", "delete"]


def test_metric_related_reports_route_is_tenant_scoped(monkeypatch):
    metric_id = uuid4()

    async def related_reports(identity, requested_id):
        assert identity.tenant_id == "enterprise"
        assert requested_id == metric_id
        return [{
            "id": str(uuid4()),
            "period_start": "2026-12-01",
            "period_end": "2026-12-31",
            "value": "125",
            "target_value": "100",
            "previous_value": "90",
            "unit": "count",
            "currency": "VND",
            "data_status": "final",
            "quality_status": "fresh",
            "as_of": "2026-12-10T00:00:00+00:00",
            "source_system": "data_warehouse",
            "source_record_id": "report-1",
            "snapshot_version": 1,
        }]

    monkeypatch.setattr(
        "leobot_router.leobot_tenant_knowledge_router.service.metric_related_reports",
        related_reports,
    )
    response = TestClient(make_app()).get(
        f"/api/v1/tenant-knowledge/resources/metrics/{metric_id}/related-reports"
    )

    assert response.status_code == 200
    assert response.json()[0]["source_system"] == "data_warehouse"


@pytest.mark.parametrize(
    "role",
    [
        "Super Admin",
        "CEO / Executive",
        "Business Director",
        "Sales",
        "PR, Branding & Marketing",
        "HR",
        "IT & Security",
        "Finance",
        "Accounting",
        "Legal & Compliance",
        "Office Administration",
        "Business Partner",
    ],
)
def test_every_role_has_a_complete_safe_permission_matrix(role):
    permissions = default_executive_permissions(role)

    assert len(permissions) == 16
    assert all(not actions["manage"] or actions["view"] for actions in permissions.values())


def test_legacy_permissions_receive_new_operational_management_defaults():
    legacy = {
        "legal-entities": {"view": True, "manage": False},
        "projects": {"view": True, "manage": False},
        "units": {"view": True, "manage": False},
        "opportunities": {"view": True, "manage": False},
        "knowledge-sources": {"view": True, "manage": True},
    }

    permissions = normalize_executive_permissions("CEO", legacy)

    for resource in (
        "legal-entities",
        "projects",
        "units",
        "opportunities",
        "customer-profiles",
    ):
        assert permissions[resource]["manage"] is True


def test_privileged_roles_override_explicit_management_denials():
    configured = {
        "legal-entities": {"view": True, "manage": False},
        "projects": {"view": True, "manage": False},
        "units": {"view": True, "manage": False},
        "opportunities": {"view": True, "manage": False},
        "customer-profiles": {"view": True, "manage": False},
    }

    permissions = normalize_executive_permissions("CEO", configured)

    assert all(actions == {"view": True, "manage": True}
               for actions in permissions.values())


def test_unit_update_accepts_frontend_version_alias():
    payload = UnitUpdateRequest.model_validate(
        {"version": 4, "inventory_status": "available"}
    )

    assert payload.expected_version == 4
    assert payload.model_dump(exclude_unset=True)["expected_version"] == 4


def test_unit_editor_places_type_beside_name_and_hides_standalone_layout():
    app_js = (
        Path(__file__).parents[2] / "resources/js/admin/dashboard/app.js"
    ).read_text()
    template_html = (
        Path(__file__).parents[2]
        / "resources/templates/admin/views/dashboard-templates.html"
    ).read_text()

    assert '["unit_code", "unit_type", "project_id", "block_code", "floor_number"]' in app_js
    assert 'const standaloneTypes = new Set([' in app_js
    assert '"house"' in app_js
    assert 'const residentialTypes = new Set([' in app_js
    assert 'const hospitalityTypes = new Set(["hotel_room"])' in app_js
    assert 'setFieldActive("bedroom_count", !hasType || residential)' in app_js
    assert 'setFieldActive("orientation", !hasType || !land)' in app_js
    assert 'control.dataset.unitTypeInactive = active ? "false" : "true"' in app_js
    assert 'payload[key] = null' in app_js
    assert 'data-record-field-name="{{name}}"' in template_html


def test_real_estate_editors_use_consistent_tab_cards():
    app_js = (
        Path(__file__).parents[2] / "resources/js/admin/dashboard/app.js"
    ).read_text()
    template_html = (
        Path(__file__).parents[2]
        / "resources/templates/admin/views/dashboard-templates.html"
    ).read_text()
    dashboard_css = (
        Path(__file__).parents[2] / "resources/css/dashboard.css"
    ).read_text()

    assert 'function realEstateEditorTab' in app_js
    assert '"unitBasicsIntro"' in app_js
    assert '"locationMapIntro"' in app_js
    assert 'dashboard-template-record-editor-tab-card' in template_html
    assert '.record-editor-tab-card {' in dashboard_css
    assert '.record-editor-tab-card-heading {' in dashboard_css


def test_administration_navigation_uses_requested_order():
    sidebar = (
        Path(__file__).parents[2]
        / "resources/templates/admin/views/sidebar.html"
    ).read_text()
    content_header = (
        Path(__file__).parents[2]
        / "resources/templates/admin/views/content-header.html"
    ).read_text()
    administration = sidebar.split(
        'id="administration-nav-children"',
        1,
    )[1].split("</div>", 1)[0]
    business = sidebar.split(
        'id="tenant-nav-children"',
        1,
    )[1].split("</div>", 1)[0]

    expected = [
        "knowledge-sources",
        "work-runs",
        "audit-events",
        "role-permissions",
        "user-management",
    ]
    positions = [administration.index(f'data-view-link="{view}"') for view in expected]
    assert positions == sorted(positions)
    assert 'data-view-link="knowledge-sources"' not in business
    assert 'data-view-link="overview"' not in business
    assert 'data-view-link="overview" data-nav-exclude="true"' not in sidebar
    assert 'data-view="overview"' not in content_header


def test_management_tables_default_to_last_updated_desc():
    for resource in (
        "legal-entities",
        "projects",
        "units",
        "opportunities",
        "metrics",
        "knowledge-sources",
    ):
        definition = RESOURCE_CATALOG[resource]
        assert any("updated_at DESC" in str(order)
                   for order in definition.order_by)

    config_js = (
        Path(__file__).parents[2]
        / "resources/js/admin/dashboard/config.js"
    ).read_text()
    assert '["unit_code","unit"]' in config_js
    assert '["updated_at","updated"]' in config_js

    survey_repository = (
        Path(__file__).parents[2]
        / "leoai/surveys/repository.py"
    ).read_text()
    customer_repository = (
        Path(__file__).parents[2]
        / "leoai/enterprise/repository.py"
    ).read_text()
    assert "customer_surveys.c.updated_at.desc()" in survey_repository
    assert "ORDER BY last_activity_at DESC" in customer_repository


def test_unit_editor_includes_global_real_estate_categories():
    app_js = (
        Path(__file__).parents[2] / "resources/js/admin/dashboard/app.js"
    ).read_text()
    config_js = (
        Path(__file__).parents[2]
        / "resources/js/admin/dashboard/config.js"
    ).read_text()

    for unit_type in (
        "single_family_home",
        "condominium",
        "loft",
        "co_living",
        "bungalow",
        "mixed_use_building",
        "coworking_space",
        "medical_office",
        "resort_villa",
        "logistics_center",
        "data_center",
        "agricultural_land",
        "development_site",
        "parking_space",
    ):
        assert f'"{unit_type}"' in config_js
        assert f'"{unit_type}"' in app_js

    assert '["hospitalityUnits"' in app_js
    assert '["industrialUnits"' in app_js
    assert "standaloneTypes.has(unitType.value) || land" in app_js


def test_unit_supports_house_address_and_coordinates():
    payload = UnitCreateRequest.model_validate({
        "project_id": str(uuid4()),
        "unit_code": "HOUSE-01",
        "unit_type": "house",
        "address": "123 Nguyen Hue, District 1",
        "city": "Ho Chi Minh City",
        "latitude": "10.776900",
        "longitude": "106.700900",
    })

    assert payload.unit_type == "house"
    assert payload.address == "123 Nguyen Hue, District 1"
    assert str(payload.latitude) == "10.776900"
    assert str(payload.longitude) == "106.700900"


def test_unit_rejects_partial_coordinates():
    with pytest.raises(
        ValidationError,
        match="latitude and longitude must be provided together",
    ):
        UnitCreateRequest.model_validate({
            "project_id": str(uuid4()),
            "unit_code": "HOUSE-02",
            "latitude": "10.776900",
        })

    with pytest.raises(
        ValidationError,
        match="latitude and longitude must be updated together",
    ):
        UnitUpdateRequest.model_validate({
            "version": 1,
            "longitude": "106.700900",
        })


def test_customer_profile_patch_ignores_identifier_and_rejects_tenant():
    from leoai.enterprise.models import CustomerProfileUpdateRequest

    payload = CustomerProfileUpdateRequest.model_validate(
        {
            "cdp_profile_id": "replacement-id",
            "full_name": "Nguyen An",
        }
    )
    assert payload.model_dump(exclude_unset=True) == {
        "full_name": "Nguyen An"
    }

    with pytest.raises(ValueError, match="tenant_id"):
        CustomerProfileCreateRequest.model_validate(
            {
                "tenant_id": "other-tenant",
                "cdp_profile_id": "customer-001",
            }
        )


def test_resource_catalog_returns_all_dashboard_edit_fields():
    selected = {
        resource: {column.name for column in definition.selected_fields}
        for resource, definition in RESOURCE_CATALOG.items()
    }

    assert "metadata" in selected["legal-entities"]
    assert {
        "description",
        "latitude",
        "longitude",
        "attributes",
        "source_record_id",
    } <= selected["projects"]
    assert {
        "attributes",
        "source_system",
        "source_record_id",
    } <= selected["units"]
    assert {"latitude", "longitude"} <= selected["opportunities"]
    assert {"source_name", "source_file_name"} <= selected["work-runs"]


@pytest.mark.asyncio
async def test_data_import_validates_csv_and_batches_repository_call():
    captured = {}

    class Repository:
        async def import_records(
            self, tenant_id, resource, values, subject
        ):
            captured.update(
                tenant_id=tenant_id,
                resource=resource,
                values=values,
                subject=subject,
            )
            return [
                {"id": uuid4(), **row}
                for row in values
            ]

    result = await TenantKnowledgeService(Repository()).import_records(
        tenant_identity(),
        "projects",
        "projects.csv",
        (
            "project_code,name,status,sales_approval_status\r\n"
            "P-100,River Park,selling,approved\r\n"
        ).encode(),
    )

    assert result.imported == 1
    assert captured["tenant_id"] == "enterprise"
    assert captured["subject"] == "admin@example.test"
    assert captured["values"][0]["project_code"] == "P-100"
    assert captured["values"][0]["status"] == "selling"


@pytest.mark.asyncio
async def test_data_import_accepts_xlsx_for_customer_profiles():
    workbook = Workbook()
    sheet = workbook.active
    sheet.append([
        "cdp_profile_id",
        "full_name",
        "profile_kind",
        "profile_status",
    ])
    sheet.append(["customer-100", "Tran Binh", "customer", "active"])
    content = BytesIO()
    workbook.save(content)
    captured = {}

    class Repository:
        async def import_customer_profiles(
            self, tenant_id, values, subject
        ):
            captured["values"] = values
            return values

    result = await TenantKnowledgeService(
        Repository()
    ).import_customer_profiles(
        tenant_identity(),
        "customers.xlsx",
        content.getvalue(),
    )

    assert result.imported == 1
    assert captured["values"][0]["cdp_profile_id"] == "customer-100"


@pytest.mark.asyncio
async def test_customer_profile_creation_preserves_tenant_and_fields():
    captured = {}

    class Repository:
        async def create_customer_profile(
            self, tenant_id, values, subject
        ):
            captured.update(
                tenant_id=tenant_id,
                values=values,
                subject=subject,
            )
            return values

    payload = CustomerProfileCreateRequest(
        cdp_profile_id="lead-001",
        full_name="Nguyen An",
        email="an@example.test",
        profile_kind="lead",
    )
    result = await TenantKnowledgeService(Repository()).create_customer_profile(
        tenant_identity(), payload.model_dump()
    )

    assert result["cdp_profile_id"] == "lead-001"
    assert captured["tenant_id"] == "enterprise"
    assert captured["subject"] == "admin@example.test"
    assert captured["values"]["profile_status"] == "active"


def test_resource_mutations_require_manage_not_view(monkeypatch):
    async def unexpected_create(*_args, **_kwargs):
        raise AssertionError("A view-only user must not reach resource create.")

    monkeypatch.setattr(
        "leobot_router.leobot_tenant_knowledge_router.service.create_record",
        unexpected_create,
    )
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[require_authenticated_admin] = lambda: {
        "subject": "viewer@example.test",
        "tenant_id": "enterprise",
        "roles": ["leo-admin", "Sales"],
        "permissions": {"projects": {"view": True, "manage": False}},
    }

    response = TestClient(app).post(
        "/api/v1/tenant-knowledge/resources/projects",
        json={"project_code": "P-1", "name": "Project One"},
    )

    assert response.status_code == 403


def test_customer_profile_create_api_accepts_full_management_payload(monkeypatch):
    captured = {}

    async def fake_create(identity, values):
        captured.update(values)
        return values

    monkeypatch.setattr(
        "leobot_router.leobot_tenant_knowledge_router.service.create_customer_profile",
        fake_create,
    )
    payload = {
        "cdp_profile_id": "customer-777",
        "full_name": "Nguyen An",
        "email": "an@example.test",
        "phone": "0909000111",
        "country": "VN",
        "age": 34,
        "gender": "female",
        "preferred_language": "vi",
        "profile_kind": "customer",
        "profile_status": "active",
        "data_classification": "confidential",
        "last_contact_at": "2026-12-08T08:00:00+07:00",
        "metadata": {"project_id": str(uuid4())},
    }

    response = TestClient(make_app()).post(
        "/api/v1/tenant-knowledge/customer-profiles",
        json=payload,
    )

    assert response.status_code == 201
    assert captured["cdp_profile_id"] == "customer-777"
    assert captured["data_classification"] == "confidential"
    assert captured["metadata"] == payload["metadata"]


def test_customer_profile_import_api_uses_file_form_field(monkeypatch):
    captured = {}

    async def fake_import(identity, filename, content):
        captured.update(filename=filename, content=content)
        return {
            "resource": "customer-profiles",
            "imported": 1,
            "items": [],
        }

    monkeypatch.setattr(
        "leobot_router.leobot_tenant_knowledge_router.service.import_customer_profiles",
        fake_import,
    )
    response = TestClient(make_app()).post(
        "/api/v1/tenant-knowledge/customer-profiles/import",
        files={
            "file": (
                "profiles.csv",
                b"cdp_profile_id,full_name\ncustomer-1,An\n",
                "text/csv",
            )
        },
    )

    assert response.status_code == 200
    assert captured["filename"] == "profiles.csv"
    assert b"customer-1" in captured["content"]


def test_legal_entity_relationships_api(monkeypatch):
    entity_id = uuid4()

    async def fake_relationships(identity, requested_id):
        assert identity.tenant_id == "enterprise"
        assert requested_id == entity_id
        return {
            "entity": {"id": entity_id, "legal_entity_code": "ENT-001"},
            "parent": None,
            "subsidiaries": [],
            "projects": [{
                "id": uuid4(),
                "name": "River Park",
                "unit_count": 10,
                "available_units": 4,
            }],
            "opportunities": [{"id": uuid4(), "name": "River land"}],
            "metrics": {
                "subsidiary_count": 0,
                "project_count": 1,
                "unit_count": 10,
                "available_units": 4,
                "sold_units": 2,
                "opportunity_count": 1,
                "opportunity_value": 720_000_000_000,
            },
        }

    monkeypatch.setattr(
        "leobot_router.leobot_tenant_knowledge_router.service.legal_entity_relationships",
        fake_relationships,
    )
    response = TestClient(make_app()).get(
        f"/api/v1/tenant-knowledge/legal-entities/{entity_id}/relationships"
    )

    assert response.status_code == 200
    assert response.json()["metrics"]["project_count"] == 1


def test_admin_routes_fail_closed_outside_development(monkeypatch):
    monkeypatch.setattr(admin_routes, "keycloak_openid", None)
    monkeypatch.setattr(admin_routes, "LEOBOT_DEV_MODE", False)
    app = FastAPI()
    app.include_router(admin_routes.router)
    response = TestClient(app).get("/dashboard")
    assert response.status_code == 503
