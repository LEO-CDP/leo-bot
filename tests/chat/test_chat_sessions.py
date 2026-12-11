import asyncio
from contextlib import asynccontextmanager
from types import SimpleNamespace
from unittest.mock import AsyncMock

from fastapi import FastAPI
from fastapi.testclient import TestClient

from leoai.chat import storage as rag_db_manager
from leoai.chat.storage import ChatDBManager


def _route_client(monkeypatch):
    from leobot_router import leobot_main_router as routes

    db = SimpleNamespace(
        update_chat_session=AsyncMock(return_value={
            "id": "chat_1",
            "title": "Campaign ideas",
            "pinned": True,
            "group": "Marketing",
            "renamed": True,
            "created_at": "2026-01-01T00:00:00+00:00",
            "updated_at": "2026-01-01T00:00:00+00:00",
            "touchpoint_id": None,
        }),
        archive_chat_session=AsyncMock(return_value=True),
    )
    monkeypatch.setattr(routes, "rag_agent", SimpleNamespace(db=db))
    app = FastAPI()
    app.include_router(routes.router)
    return TestClient(app), db


def _mock_connection(monkeypatch):
    conn = SimpleNamespace(fetch=AsyncMock(), fetchrow=AsyncMock())

    @asynccontextmanager
    async def connect(_tenant_id=None):
        yield conn

    monkeypatch.setattr(rag_db_manager, "get_async_pg_conn", connect)
    return conn


def test_chat_session_update_validates_and_persists_changes(monkeypatch):
    client, db = _route_client(monkeypatch)

    response = client.patch(
        "/_leoai/chat-sessions/chat_1",
        json={
            "visitor_id": "visitor-1",
            "title": "  Campaign ideas  ",
            "pinned": True,
            "group": " Marketing ",
        },
    )

    assert response.status_code == 200
    db.update_chat_session.assert_awaited_once_with(
        "visitor-1",
        "chat_1",
        title="Campaign ideas",
        pinned=True,
        group="Marketing",
        clear_group=False,
    )


def test_chat_session_update_rejects_empty_payload(monkeypatch):
    client, db = _route_client(monkeypatch)

    response = client.patch(
        "/_leoai/chat-sessions/chat_1",
        json={"visitor_id": "visitor-1"},
    )

    assert response.status_code == 400
    db.update_chat_session.assert_not_awaited()


def test_chat_session_delete_archives_visitor_owned_session(monkeypatch):
    client, db = _route_client(monkeypatch)

    response = client.delete(
        "/_leoai/chat-sessions/chat_1",
        params={"visitor_id": "visitor-1"},
    )

    assert response.status_code == 200
    assert response.json()["archived"] is True
    db.archive_chat_session.assert_awaited_once_with("visitor-1", "chat_1")


def test_chat_session_list_exposes_presentation_metadata(monkeypatch):
    conn = _mock_connection(monkeypatch)
    conn.fetch.return_value = [{
        "chat_session_id": "chat_1",
        "touchpoint_id": None,
        "title": "Campaign ideas",
        "metadata": {"pinned": True, "group": "Marketing", "renamed": True},
        "created_at": __import__("datetime").datetime.fromisoformat(
            "2026-01-01T00:00:00+00:00"
        ),
        "updated_at": __import__("datetime").datetime.fromisoformat(
            "2026-01-02T00:00:00+00:00"
        ),
    }]

    sessions = asyncio.run(ChatDBManager(None).get_recent_chat_sessions("visitor-1"))

    assert sessions[0]["pinned"] is True
    assert sessions[0]["group"] == "Marketing"
    assert sessions[0]["renamed"] is True
    assert "metadata ->> 'pinned'" in conn.fetch.await_args.args[0]


def test_chat_session_update_stores_custom_title_and_clears_group(monkeypatch):
    conn = _mock_connection(monkeypatch)
    conn.fetchrow.return_value = {
        "chat_session_id": "chat_1",
        "touchpoint_id": None,
        "title": "Renamed chat",
        "metadata": {"renamed": True, "pinned": False},
        "created_at": __import__("datetime").datetime.fromisoformat(
            "2026-01-01T00:00:00+00:00"
        ),
        "updated_at": __import__("datetime").datetime.fromisoformat(
            "2026-01-02T00:00:00+00:00"
        ),
    }

    updated = asyncio.run(ChatDBManager(None).update_chat_session(
        "visitor-1",
        "chat_1",
        title="Renamed chat",
        clear_group=True,
    ))

    assert updated["renamed"] is True
    assert updated["group"] is None
    args = conn.fetchrow.await_args.args
    assert '"renamed": true' in args[5]
    assert args[6] is True
