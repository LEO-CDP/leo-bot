from contextlib import asynccontextmanager
from types import SimpleNamespace
from unittest.mock import AsyncMock

from fastapi import FastAPI
from fastapi.testclient import TestClient

from leobot_router import leobot_main_router as routes


class HttpResponse:
    status_code = 200


class HttpClient:
    async def __aenter__(self):
        return self

    async def __aexit__(self, *_args):
        return None

    async def get(self, _url):
        return HttpResponse()


def _client(monkeypatch, *, postgres=True, redis=True, dagster=True):
    @asynccontextmanager
    async def database(_tenant_id):
        if not postgres:
            raise RuntimeError("database unavailable")
        yield SimpleNamespace(fetchval=AsyncMock(return_value=1))

    redis_client = SimpleNamespace(
        ping=lambda: True if redis else (_ for _ in ()).throw(
            RuntimeError("redis unavailable")
        )
    )
    monkeypatch.setattr(routes, "get_async_pg_conn", database)
    monkeypatch.setattr(routes, "REDIS_CLIENT", redis_client)
    monkeypatch.setattr(
        routes.httpx,
        "AsyncClient",
        (
            (lambda **_kwargs: HttpClient())
            if dagster
            else (lambda **_kwargs: (_ for _ in ()).throw(
                RuntimeError("dagster unavailable")
            ))
        ),
    )
    monkeypatch.setattr(routes, "is_ai_model_ready", lambda: True)
    app = FastAPI()
    app.include_router(routes.router)
    return TestClient(app)


def test_readiness_checks_all_dependencies(monkeypatch):
    response = _client(monkeypatch).get("/_leoai/ready")

    assert response.status_code == 200
    assert response.json()["ok"] is True
    assert set(response.json()["checks"]) == {
        "postgres", "redis", "dagster", "ai_provider",
    }


def test_readiness_fails_without_database(monkeypatch):
    response = _client(monkeypatch, postgres=False).get("/_leoai/ready")

    assert response.status_code == 503
    assert response.json()["checks"]["postgres"]["ok"] is False
