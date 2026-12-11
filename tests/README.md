
# Test suite layout

Python tests are grouped by feature domain:

- `ai/`: AI providers, intent, RAG, document chat, and context
- `auth/`: authentication and request authorization
- `chat/`: chat sessions and response caching
- `data/`: data generation and identifier helpers
- `infrastructure/`: startup and database readiness
- `knowledge/`: knowledge ingestion and tenant knowledge
- `pipelines/`: Dagster and background pipeline tests
- `places/`: geolocation, place discovery, enrichment, and recommendation
- `surveys/`: survey parsing and routes
- `webhooks/`: channel webhook processing
- `browser/`: Node browser/mobile tests
- `load/`: k6 load-test scripts and reports
- `poc/`: Manual proof-of-concept scripts for external integrations.
  These scripts are intentionally excluded from pytest collection and must not
  be removed or merged into the maintained suite without an explicit feature
  change and a stable regression contract.

# Dagster pipeline definitions and dependency graph:
env/bin/python -m pytest -q tests/pipelines/test_dagster_pipelines.py

## Hybrid place lookup and early discovery readiness

Offline regressions:

```bash
env/bin/python -m pytest -q tests/places/test_hybrid_places.py tests/places/test_geo_place_events.py tests/places/test_nearby_places.py tests/places/test_geo_places_enrichment.py
node --test tests/browser/leocdp.chatbot.test.cjs
```

Opt-in integration checks:

```bash
RUN_NEARBY_DB_TESTS=1 env/bin/python -m pytest -q tests/places/test_hybrid_places.py
RUN_REDIS_EVENT_TESTS=1 env/bin/python -m pytest -q tests/places/test_geo_place_events.py
```

The hybrid SQL test uses fake vectors in a rollback-only schema, checking
distance, tenant isolation, relevance rejection, and chunk deduplication.
It also verifies the three miến-named examples, excludes metadata-only matches,
and keeps vector recommendations outside the name-match list. API/browser tests
verify `places` and `similar_places` remain independent and that recommendations
do not suppress discovery.
Redis checks use unique test run IDs and remove only their own retained keys.
Readiness tests verify publishing after commit, late-subscriber replay, cleanup,
and notification delivery without waiting for a slow Dagster status call.

## Chat response caching

```bash
env/bin/python -m pytest -q tests/chat/test_chat_response_cache.py
RUN_REDIS_EVENT_TESTS=1 env/bin/python -m pytest -q tests/chat/test_chat_response_cache.py tests/places/test_geo_place_events.py
```

Tests cover the exact five-minute expiry, identical-response cache hits, both API
aliases, rate limits on hits, visitor/request/context isolation, failed responses,
Redis failure logging, stale in-flight writes, and discovery invalidation before
the browser refresh. Real Redis checks execute the atomic Lua scripts using
isolated revision keys and clean up only their own test keys. Other route tests
stub the response cache so they remain offline and independent.