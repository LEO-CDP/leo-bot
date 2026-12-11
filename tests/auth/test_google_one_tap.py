import json
from fastapi import FastAPI
from fastapi.testclient import TestClient
from fastapi.templating import Jinja2Templates
from unittest.mock import AsyncMock


class FakeRedis:
    def __init__(self):
        self.hashes = {}
        self.values = {}

    def hset(self, key, mapping):
        self.hashes.setdefault(key, {}).update(mapping)

    def hgetall(self, key):
        return self.hashes.get(key, {})

    def hdel(self, key, *fields):
        for field in fields:
            self.hashes.setdefault(key, {}).pop(field, None)

    def get(self, key):
        return self.values.get(key)

    def setex(self, key, seconds, value):
        self.values[key] = value

    def getdel(self, key):
        return self.values.pop(key, None)


def make_client():
    from leobot_router import leobot_main_router as routes

    app = FastAPI()
    app.state.templates = Jinja2Templates(directory="resources/templates")
    app.include_router(routes.router)
    return TestClient(app), routes


def test_google_one_tap_persists_verified_profile(monkeypatch):
    client, routes = make_client()
    redis = FakeRedis()
    monkeypatch.setattr(routes, "GOOGLE_CLIENT_ID", "web-client-id")
    monkeypatch.setattr(routes, "REDIS_CLIENT", redis)
    invalidate_visitor = AsyncMock()
    monkeypatch.setattr(
        routes.chat_response_cache,
        "invalidate_visitor",
        invalidate_visitor,
    )
    monkeypatch.setattr(
        routes,
        "_verify_google_one_tap_credential",
        lambda credential: {
            "sub": "google-subject",
            "name": "Ada Lovelace",
            "email": "ada@example.com",
            "email_verified": True,
        },
    )

    response = client.post(
        "/_leoai/auth/google",
        json={"credential": "signed-token", "visitor_id": "visitor-123"},
    )

    assert response.status_code == 200
    assert response.json() == {
        "ok": True,
        "name": "Ada Lovelace",
        "email": "ada@example.com",
        "profile_id": "google:google-subject",
        "provider": "google",
    }
    assert redis.hashes["visitor-123"] == {
        "profile_id": "google:google-subject",
        "google_sub": "google-subject",
        "auth_provider": "google",
        "name": "Ada Lovelace",
        "email": "ada@example.com",
    }
    assert ("visitor-123",) in [
        awaited.args for awaited in invalidate_visitor.await_args_list
    ]


def test_google_signout_clears_verified_profile(monkeypatch):
    client, routes = make_client()
    redis = FakeRedis()
    redis.hashes["visitor-123"] = {
        "profile_id": "google:google-subject",
        "google_sub": "google-subject",
        "auth_provider": "google",
        "name": "Ada Lovelace",
        "email": "ada@example.com",
    }
    monkeypatch.setattr(routes, "REDIS_CLIENT", redis)
    invalidate_visitor = AsyncMock()
    monkeypatch.setattr(
        routes.chat_response_cache,
        "invalidate_visitor",
        invalidate_visitor,
    )

    response = client.post(
        "/_leoai/auth/google/signout",
        json={"visitor_id": "visitor-123"},
    )

    assert response.status_code == 200
    assert response.json() == {
        "ok": True,
        "provider": "google",
        "signed_out": True,
    }
    assert redis.hashes["visitor-123"] == {}
    assert ("visitor-123",) in [
        awaited.args for awaited in invalidate_visitor.await_args_list
    ]


def test_visitor_info_returns_google_profile_for_ui_restore(monkeypatch):
    client, routes = make_client()
    redis = FakeRedis()
    redis.hashes["visitor-123"] = {
        "profile_id": "google:google-subject",
        "auth_provider": "google",
        "name": "Ada Lovelace",
        "email": "ada@example.com",
    }
    monkeypatch.setattr(routes, "REDIS_CLIENT", redis)

    response = client.get(
        "/_leoai/visitor-info",
        params={"visitor_id": "visitor-123"},
    )

    assert response.status_code == 200
    assert response.json()["name"] == "Ada Lovelace"
    assert response.json()["profile_id"] == "google:google-subject"
    assert response.json()["auth_provider"] == "google"
    assert response.json()["email"] == "ada@example.com"


def test_google_popup_redirects_to_google_and_stores_state(monkeypatch):
    client, routes = make_client()
    redis = FakeRedis()
    tokens = iter(["login-state-value", "login-nonce-value"])
    monkeypatch.setattr(routes, "GOOGLE_CLIENT_ID", "web-client-id")
    monkeypatch.setattr(
        routes,
        "GOOGLE_REDIRECT_URI",
        "https://leobot.example.com/_leoai/auth/google/callback",
    )
    monkeypatch.setattr(routes, "REDIS_CLIENT", redis)
    monkeypatch.setattr(routes.secrets, "token_urlsafe", lambda size: next(tokens))

    response = client.get(
        "/_leoai/auth/google/popup",
        params={"visitor_id": "visitor-123"},
        follow_redirects=False,
    )

    assert response.status_code in {302, 307}
    assert response.headers["location"].startswith(
        "https://accounts.google.com/o/oauth2/v2/auth?"
    )
    assert "state=login-state-value" in response.headers["location"]
    assert "nonce=login-nonce-value" in response.headers["location"]
    assert (
        "redirect_uri=https%3A%2F%2Fleobot.example.com%2F_leoai%2Fauth%2Fgoogle%2Fcallback"
        in response.headers["location"]
    )
    assert json.loads(redis.values["google-auth-state:login-state-value"]) == {
        "visitor_id": "visitor-123",
        "nonce": "login-nonce-value",
    }


def test_google_popup_callback_verifies_nonce(monkeypatch):
    client, routes = make_client()
    redis = FakeRedis()
    redis.values["google-auth-state:login-state-value"] = json.dumps(
        {"visitor_id": "visitor-123", "nonce": "login-nonce-value"}
    )
    monkeypatch.setattr(routes, "GOOGLE_CLIENT_ID", "web-client-id")
    monkeypatch.setattr(routes, "REDIS_CLIENT", redis)
    monkeypatch.setattr(
        routes,
        "_verify_google_one_tap_credential",
        lambda credential: {
            "sub": "google-subject",
            "name": "Ada Lovelace",
            "email": "ada@example.com",
            "email_verified": True,
            "nonce": "login-nonce-value",
        },
    )
    invalidate_visitor = AsyncMock()
    monkeypatch.setattr(
        routes.chat_response_cache,
        "invalidate_visitor",
        invalidate_visitor,
    )

    response = client.post(
        "/_leoai/auth/google/callback",
        json={"credential": "signed-token", "state": "login-state-value"},
    )

    assert response.status_code == 200
    assert response.json()["profile_id"] == "google:google-subject"
    assert redis.hashes["visitor-123"]["google_sub"] == "google-subject"
    invalidate_visitor.assert_awaited_once_with("visitor-123")


def test_google_callback_is_not_cacheable(monkeypatch):
    client, routes = make_client()
    monkeypatch.setattr(
        routes,
        "GOOGLE_REDIRECT_URI",
        "https://leobot.example.com/_leoai/auth/google/callback",
    )

    response = client.get("/_leoai/auth/google/callback")

    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store, no-cache, must-revalidate"


def test_google_popup_rejects_malformed_redis_state(monkeypatch):
    client, routes = make_client()
    redis = FakeRedis()
    state_key = "google-auth-state:malformed-state-value"
    redis.values[state_key] = json.dumps(
        {"visitor_id": 123, "nonce": "valid-nonce"}
    )
    monkeypatch.setattr(routes, "REDIS_CLIENT", redis)

    response = client.post(
        "/_leoai/auth/google/callback",
        json={"credential": "signed-token", "state": "malformed-state-value"},
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid Google sign-in state."
    assert state_key in redis.values


def test_invalid_google_popup_credential_keeps_state_for_retry(monkeypatch):
    client, routes = make_client()
    redis = FakeRedis()
    state_key = "google-auth-state:retry-state-value"
    redis.values[state_key] = json.dumps(
        {"visitor_id": "visitor-123", "nonce": "retry-nonce"}
    )
    monkeypatch.setattr(routes, "REDIS_CLIENT", redis)

    def reject_credential(credential):
        raise ValueError("invalid token")

    monkeypatch.setattr(routes, "_verify_google_one_tap_credential", reject_credential)

    response = client.post(
        "/_leoai/auth/google/callback",
        json={"credential": "invalid-token", "state": "retry-state-value"},
    )

    assert response.status_code == 401
    assert state_key in redis.values


def test_google_one_tap_rejects_invalid_credential(monkeypatch):
    client, routes = make_client()
    redis = FakeRedis()
    monkeypatch.setattr(routes, "GOOGLE_CLIENT_ID", "web-client-id")
    monkeypatch.setattr(routes, "REDIS_CLIENT", redis)

    def reject_credential(credential):
        raise ValueError("invalid token")

    monkeypatch.setattr(routes, "_verify_google_one_tap_credential", reject_credential)

    response = client.post(
        "/auth/google/one-tap",
        json={"credential": "invalid-token", "visitor_id": "visitor-123"},
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid Google sign-in credential."
    assert redis.hashes == {}


def test_google_one_tap_is_disabled_without_client_configuration(monkeypatch):
    client, routes = make_client()
    monkeypatch.setattr(routes, "GOOGLE_CLIENT_ID", "")

    response = client.post(
        "/auth/google/one-tap",
        json={"credential": "signed-token", "visitor_id": "visitor-123"},
    )

    assert response.status_code == 503
    assert response.json()["detail"] == "Google One Tap is not configured."
