from types import SimpleNamespace
from uuid import uuid4

import pytest

from leoai.enterprise_entity_resolver import (
    EnterpriseEntityResolver,
    EntityResolutionCache,
    EntityResolutionResult,
    STORE_SCRIPT,
)
from leoai.tenant_knowledge_service import EnterpriseChatService
from tests.knowledge.test_tenant_knowledge import tenant_identity


@pytest.mark.asyncio
async def test_resolver_prefers_named_opportunity_and_linked_knowledge():
    exact_id = str(uuid4())
    generic_id = str(uuid4())
    source_id = str(uuid4())

    class Repository:
        async def search_enterprise_records(
            self, tenant_id, resource, terms, *, limit
        ):
            assert tenant_id == "enterprise"
            assert resource == "opportunities"
            assert "Bình Chánh cửa ngõ" in terms
            return [
                {
                    "id": generic_id,
                    "opportunity_code": "LAND-DEMO-03",
                    "name": "Quỹ đất khảo sát Bình Chánh – demo 03",
                    "address": "Bình Chánh, TP. Hồ Chí Minh",
                },
                {
                    "id": exact_id,
                    "opportunity_code": "LAND-BC-2026-001",
                    "name": "Cơ hội quỹ đất Bình Chánh – cửa ngõ phía Nam",
                    "address": "Xã Bình Hưng, huyện Bình Chánh, TP. Hồ Chí Minh",
                },
            ]

        async def find_related_enterprise_sources(
            self, tenant_id, *, entities, search_phrases, limit
        ):
            assert entities[0]["record_id"] == exact_id
            return [{
                "id": source_id,
                "name": "Tóm tắt hồ sơ quy hoạch cơ hội Bình Chánh",
                "code_name": "DOC-LAND-PLANNING-2026-01",
                "source_type": "report_analytics",
                "uri": "demo://planning",
            }]

    result = await EnterpriseEntityResolver(Repository()).resolve(
        "enterprise",
        "Cơ hội quỹ đất Bình Chánh - cửa ngõ phía Nam",
        ["opportunities"],
        {"opportunities"},
        include_knowledge_sources=True,
    )

    assert result.primary_entity.code == "LAND-BC-2026-001"
    assert result.primary_entity.record_id == exact_id
    assert result.primary_entity.confidence > 0.6
    assert not result.ambiguous
    assert result.entities[0].code == "LAND-BC-2026-001"
    assert result.knowledge_source_ids == [source_id]
    assert result.record_groups["opportunities"][0]["id"] == exact_id
    assert "LAND-BC-2026-001" in result.optimized_question


@pytest.mark.asyncio
async def test_resolver_does_not_disclose_linked_sources_without_permission():
    class Repository:
        async def search_enterprise_records(
            self, tenant_id, resource, terms, *, limit
        ):
            return [{
                "id": str(uuid4()),
                "opportunity_code": "LAND-BC-2026-001",
                "name": "Cơ hội quỹ đất Bình Chánh – cửa ngõ phía Nam",
                "address": "Bình Chánh",
            }]

        async def find_related_enterprise_sources(self, *args, **kwargs):
            raise AssertionError("knowledge lookup must remain permission-gated")

    result = await EnterpriseEntityResolver(Repository()).resolve(
        "enterprise",
        "LAND-BC-2026-001",
        ["opportunities"],
        {"opportunities"},
        include_knowledge_sources=False,
    )

    assert result.primary_entity.code == "LAND-BC-2026-001"
    assert result.knowledge_sources == []


@pytest.mark.asyncio
async def test_enterprise_chat_limits_pipeline_and_knowledge_to_resolved_entity():
    opportunity_id = str(uuid4())
    other_id = str(uuid4())
    source_id = str(uuid4())
    captured = {}

    class Repository:
        async def search_enterprise_records(
            self, tenant_id, resource, terms, *, limit
        ):
            return [{
                "id": opportunity_id,
                "opportunity_code": "LAND-BC-2026-001",
                "name": "Cơ hội quỹ đất Bình Chánh – cửa ngõ phía Nam",
                "address": "Xã Bình Hưng, huyện Bình Chánh, TP. Hồ Chí Minh",
            }]

        async def find_related_enterprise_sources(
            self, tenant_id, *, entities, search_phrases, limit
        ):
            return [{
                "id": source_id,
                "name": "Tóm tắt hồ sơ quy hoạch cơ hội Bình Chánh",
                "code_name": "DOC-LAND-PLANNING-2026-01",
                "source_type": "report_analytics",
                "uri": "demo://planning",
            }]

        async def retrieve_enterprise_chunks(
            self, tenant_id, embedding, query, *, source_ids=()
        ):
            captured["retrieval_query"] = query
            captured["source_ids"] = list(source_ids)
            return [{
                "id": str(uuid4()),
                "source_id": source_id,
                "content": "Chưa xác nhận chỉ giới đường đỏ và hồ sơ pháp lý.",
                "source_name": "Tóm tắt hồ sơ quy hoạch cơ hội Bình Chánh",
                "code_name": "DOC-LAND-PLANNING-2026-01",
                "source_type": "report_analytics",
                "uri": "demo://planning",
            }]

        async def overview(self, tenant_id):
            return SimpleNamespace(counts={"investment_opportunities": 12})

        async def executive_brief(self, tenant_id):
            return None, []

        async def investment_pipeline(self, tenant_id):
            return [
                {
                    "id": opportunity_id,
                    "opportunity_code": "LAND-BC-2026-001",
                    "name": "Cơ hội quỹ đất Bình Chánh – cửa ngõ phía Nam",
                    "asking_price": 720_000_000_000,
                    "status": "ready_for_review",
                },
                {
                    "id": other_id,
                    "opportunity_code": "LAND-DEMO-03",
                    "name": "Quỹ đất khảo sát Bình Chánh – demo 03",
                    "asking_price": 340_000_000_000,
                    "status": "needs_input",
                },
            ]

    class Embedding:
        dimensions = 768

        def encode(self, query, *, normalize_embeddings):
            captured["embedding_query"] = query
            return SimpleNamespace(tolist=lambda: [1.0] + [0.0] * 767)

    class Client:
        def generate_content(self, prompt, **kwargs):
            captured["prompt"] = prompt
            return "Cơ hội LAND-BC-2026-001 đang sẵn sàng thẩm định [E2]."

    class Cache:
        async def get(self, tenant_id, payload):
            return None

        async def set(self, tenant_id, payload, response):
            captured["response"] = response
            return True

    response = await EnterpriseChatService(
        Repository(), Embedding(), Client(), Cache()
    ).answer(
        tenant_identity(),
        "Cơ hội quỹ đất Bình Chánh - cửa ngõ phía Nam",
        "vi",
        "investment_deals",
    )

    assert (
        response.entity_resolution.primary_entity["code"]
        == "LAND-BC-2026-001"
    )
    assert response.entity_resolution.knowledge_sources[0]["id"] == source_id
    assert captured["source_ids"] == [source_id]
    assert "LAND-BC-2026-001" in captured["embedding_query"]
    assert "LAND-DEMO-03" not in captured["prompt"]
    assert "LAND-BC-2026-001" in captured["prompt"]
    assert "Entity resolution" in captured["prompt"]


@pytest.mark.asyncio
async def test_resolver_cache_hit_avoids_repository_search():
    cached_result = EntityResolutionResult(
        original_question="LAND-BC-2026-001",
        optimized_question="LAND-BC-2026-001 [resolved]",
    )

    class Cache:
        def __init__(self):
            self.read_payload = None
            self.write_calls = 0

        async def get(self, tenant_id, payload):
            assert tenant_id == "enterprise"
            self.read_payload = payload
            return cached_result

        async def set(self, tenant_id, payload, result):
            self.write_calls += 1
            return True

    class Repository:
        async def search_enterprise_records(self, *args, **kwargs):
            raise AssertionError("cache hits must not search the repository")

    cache = Cache()
    result = await EnterpriseEntityResolver(
        Repository(),
        cache=cache,
    ).resolve(
        "enterprise",
        "LAND-BC-2026-001",
        ["opportunities"],
        {"opportunities"},
    )

    assert result is cached_result
    assert cache.read_payload["resources"] == ["opportunities"]
    assert cache.write_calls == 0


def test_entity_resolution_cache_uses_tenant_digest_and_query_fingerprint():
    first = EntityResolutionCache._response_key(
        "tenant-a",
        {
            "question": "land-bc-2026-001",
            "resources": ["opportunities"],
            "include_knowledge_sources": False,
        },
    )
    second = EntityResolutionCache._response_key(
        "tenant-b",
        {
            "question": "land-bc-2026-001",
            "resources": ["opportunities"],
            "include_knowledge_sources": False,
        },
    )
    changed = EntityResolutionCache._response_key(
        "tenant-a",
        {
            "question": "land-bc-2026-002",
            "resources": ["opportunities"],
            "include_knowledge_sources": False,
        },
    )

    assert first != second
    assert first != changed
    assert first.startswith("enterprise-entity-resolution:v1:")


@pytest.mark.asyncio
async def test_entity_resolution_cache_stores_and_rejects_stale_revision():
    stored = {}

    class Redis:
        def __init__(self):
            self.revision = "2"

        def mget(self, revision_key, response_key):
            return self.revision, stored.get(response_key)

        def get(self, key):
            return self.revision

        def eval(
            self,
            script,
            key_count,
            revision_key,
            response_key,
            revision,
            encoded,
            ttl,
        ):
            assert script == STORE_SCRIPT
            if self.revision != revision:
                return 0
            stored[response_key] = encoded
            return 1

    cache = EntityResolutionCache(client=Redis(), ttl_seconds=60)
    payload = {
        "question": "land-bc-2026-001",
        "resources": ["opportunities"],
        "include_knowledge_sources": True,
    }
    result = EntityResolutionResult(
        original_question="LAND-BC-2026-001",
        optimized_question="LAND-BC-2026-001 [resolved]",
    )

    assert await cache.set("enterprise", payload, result)
    cached = await cache.get("enterprise", payload)
    assert cached == result

    cache.client.revision = "3"
    assert await cache.get("enterprise", payload) is None
