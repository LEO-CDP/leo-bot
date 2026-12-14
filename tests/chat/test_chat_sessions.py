import asyncio
from contextlib import asynccontextmanager
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from leoai.chat import storage as rag_db_manager
from leoai.chat.storage import (
    ChatDBManager,
    run_chat_history_retention_loop,
)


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
    conn = SimpleNamespace(
        fetch=AsyncMock(),
        fetchrow=AsyncMock(),
        fetchval=AsyncMock(),
        transaction=lambda: contextmanager_stub(),
    )

    @asynccontextmanager
    async def connect(_tenant_id=None):
        yield conn

    monkeypatch.setattr(rag_db_manager, "get_async_pg_conn", connect)
    return conn


@asynccontextmanager
async def contextmanager_stub():
    yield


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
    assert "INTERVAL '1 day'" in conn.fetch.await_args.args[0]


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


def test_chat_session_transcripts_apply_retention_cutoff(monkeypatch):
    conn = _mock_connection(monkeypatch)
    conn.fetch.return_value = []

    asyncio.run(ChatDBManager(None).get_chat_session_messages(
        "visitor-1", "chat_1"
    ))

    query, tenant_id, visitor_id, session_id, limit, retention_days = (
        conn.fetch.await_args.args
    )
    assert "created_at >= NOW()" in query
    assert tenant_id == "default"
    assert visitor_id == "visitor-1"
    assert session_id == "chat_1"
    assert limit == 200
    assert retention_days == 30


def test_purge_expired_chat_history_deletes_all_related_data(monkeypatch):
    conn = _mock_connection(monkeypatch)
    conn.fetchval.side_effect = [True, 4, 12, 3, 2]

    result = asyncio.run(ChatDBManager(None).purge_expired_chat_history(
        tenant_id="default",
        retention_days=30,
    ))

    assert result == {
        "messages": 12,
        "contexts": 3,
        "sessions": 2,
        "sales_leads_unlinked": 4,
        "skipped": 0,
    }
    statements = [call.args[0] for call in conn.fetchval.await_args_list]
    assert "pg_try_advisory_xact_lock" in statements[0]
    assert "UPDATE sales_leads" in statements[1]
    assert "DELETE FROM chat_messages" in statements[2]
    assert "DELETE FROM conversational_context" in statements[3]
    assert "DELETE FROM chat_sessions" in statements[4]
    assert all(
        call.args[1:] == ("default", 30)
        for call in conn.fetchval.await_args_list[1:]
    )


def test_purge_expired_chat_history_skips_concurrent_cleanup(monkeypatch):
    conn = _mock_connection(monkeypatch)
    conn.fetchval.return_value = False

    result = asyncio.run(ChatDBManager(None).purge_expired_chat_history(
        tenant_id="default",
        retention_days=30,
    ))

    assert result["skipped"] == 1
    assert conn.fetchval.await_count == 1


def test_purge_expired_chat_history_rejects_invalid_config(monkeypatch):
    _mock_connection(monkeypatch)
    with pytest.raises(ValueError, match="greater than zero"):
        asyncio.run(ChatDBManager(None).purge_expired_chat_history(
            retention_days=0
        ))
    with pytest.raises(ValueError, match="must not be empty"):
        asyncio.run(ChatDBManager(None).purge_expired_chat_history(
            tenant_id=" "
        ))


@pytest.mark.asyncio
async def test_retention_loop_retries_after_cleanup_failure(monkeypatch):
    purge = AsyncMock(side_effect=[
        RuntimeError("database unavailable"),
        asyncio.CancelledError(),
    ])
    monkeypatch.setattr(ChatDBManager, "purge_expired_chat_history", purge)
    sleep = AsyncMock(return_value=None)
    monkeypatch.setattr(rag_db_manager.asyncio, "sleep", sleep)

    with pytest.raises(asyncio.CancelledError):
        await run_chat_history_retention_loop(
            tenant_id="default",
            retention_days=30,
            interval_hours=24,
        )

    assert purge.await_count == 2
    sleep.assert_awaited_once_with(24 * 60 * 60)
