import asyncio
import json
import logging
import os
import secrets
import time
from collections.abc import Mapping
from html import escape
from typing import Any
import unicodedata
from urllib.parse import urlencode, urlsplit, urlunsplit

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import (
    HTMLResponse, JSONResponse, PlainTextResponse, RedirectResponse,
    StreamingResponse,
)
from dagster_graphql import DagsterGraphQLClientError
from google.auth.exceptions import GoogleAuthError, TransportError
from google.auth.transport import requests as google_requests
from google.oauth2 import id_token
from redis.exceptions import RedisError
import httpx
from leoai.places.events import wait_for_geo_places_ready
from leoai.infrastructure.cache.chat import ChatResponseCache
from leoai.ai.intent import IntentDetector, IntentType, RequestContext
from leoai.chat.models import (
    ChatSessionUpdateRequest,
    GeolocationTouchpointRequest,
    GooglePopupCallbackRequest,
    GoogleSignOutRequest,
    GoogleOneTapRequest,
    Message,
    ResetTouchpointRequest,
    WebQrTouchpointRequest,
)
from leoai.knowledge.retrieval import KnowledgeFetchError, KnowledgeInputError
from leoai.places.personalization import _build_recommended_actions
from leoai.chat.agent import (
    DOCUMENT_CHAT_TOUCHPOINT_ID, RAGAgent,
    nearby_result_limit,
)
from leoai.chat.storage import ChatDBManager
from leoai.places.utils import (
    get_geo_places_enrichment_status,
    nearby_radius_meters,
    format_nearby_places_answer,
)
from leoai.ai.client import is_ai_model_ready
from leoai.infrastructure.database import get_async_pg_conn

from leobot_apps.main_config import (
    CDP_TRACKING,
    GOOGLE_CLIENT_ID,
    GOOGLE_REDIRECT_URI,
    HOSTNAME,
    LEOBOT_DEV_MODE,
    REDIS_CLIENT,
)
from leobot_router.leobot_request_filter import (
    RequestFilterUnavailable,
    chat_request_filter,
    is_safe_to_answer,
)

# Router and logger initialization
logger = logging.getLogger("leobot-router")
router = APIRouter()
rag_agent = RAGAgent()
intent_detector = IntentDetector()
chat_response_cache = ChatResponseCache()
ENRICHMENT_STATUS_POLL_SECONDS = 2
TERMINAL_DAGSTER_STATUSES = {"SUCCESS", "FAILURE", "CANCELED"}
GOOGLE_CALLBACK_PATH = "/_leoai/auth/google/callback"
GOOGLE_AUTH_STATE_TTL_SECONDS = 600


def _redis_text(value: Any) -> str:
    if isinstance(value, bytes):
        return value.decode("utf-8")
    return value if isinstance(value, str) else ""


def _validate_visitor_id(visitor_id: str) -> str:
    if not isinstance(visitor_id, str):
        raise ValueError("Invalid visitor_id.")
    visitor_id = visitor_id.strip()
    if (
        not visitor_id
        or len(visitor_id) > 255
        or any(
            character in "\x00\r\n" or unicodedata.category(character) == "Cf"
            for character in visitor_id
        )
    ):
        raise ValueError("Invalid visitor_id.")
    return visitor_id


def _validate_chat_session_id(chat_session_id: str) -> str:
    if (
        not chat_session_id
        or len(chat_session_id) > 64
        or not all(
            character.isalnum() or character in "-_"
            for character in chat_session_id
        )
    ):
        raise ValueError("Invalid chat session.")
    return chat_session_id


def _google_redirect_details() -> tuple[str, str]:
    """Return the configured callback and its same-origin home URL."""
    parsed = urlsplit(GOOGLE_REDIRECT_URI)
    if (
        parsed.scheme not in {"https", "http"}
        or not parsed.netloc
        or parsed.query
        or parsed.fragment
        or parsed.path != GOOGLE_CALLBACK_PATH
        or (
            parsed.scheme != "https"
            and parsed.hostname not in {"localhost", "127.0.0.1", "::1"}
        )
    ):
        raise ValueError(
            "GOOGLE_REDIRECT_URI must be an HTTPS callback ending in "
            f"{GOOGLE_CALLBACK_PATH}; HTTP is allowed only for localhost."
        )
    home_url = urlunsplit((parsed.scheme, parsed.netloc, "/", "", ""))
    return GOOGLE_REDIRECT_URI, home_url


# === Core UI Routes ===
@router.get("/", response_class=HTMLResponse)
@router.get("/_leoai", response_class=HTMLResponse)
async def index(request: Request):
    """
    Root index page for the chatbot demo.
    Loads from Jinja2 template (index.html).
    """
    ts = int(time.time())
    data = {"request": request, "HOSTNAME": HOSTNAME,
            "LEOBOT_DEV_MODE": LEOBOT_DEV_MODE, "CDP_TRACKING": CDP_TRACKING,
            "GOOGLE_CLIENT_ID": GOOGLE_CLIENT_ID, "timestamp": ts}
    templates = request.app.state.templates
    return templates.TemplateResponse(request, "index.html", data)


# === Google One Tap Authentication ===
def _verify_google_one_tap_credential(credential: str) -> Mapping[str, Any]:
    """Verify a Google ID token and return only claims from the verified token."""
    claims = id_token.verify_oauth2_token(
        credential,
        google_requests.Request(),
        audience=GOOGLE_CLIENT_ID,
    )
    subject = claims.get("sub")
    if not isinstance(subject, str) or not subject:
        raise ValueError("Google credential did not contain a subject.")
    return claims


async def _persist_google_profile(
    visitor_id: str, claims: Mapping[str, Any]
) -> dict[str, Any]:
    """Persist a verified Google profile and return its public response."""
    subject = claims.get("sub")
    if not isinstance(subject, str) or not subject:
        raise ValueError("Google credential did not contain a subject.")
    display_name = claims.get("name")
    if not isinstance(display_name, str) or not display_name.strip():
        display_name = "friend"
    else:
        display_name = display_name.strip()
    email = claims.get("email")
    if not isinstance(email, str) or claims.get("email_verified") is not True:
        email = ""

    profile_id = f"google:{subject}"
    await asyncio.to_thread(
        REDIS_CLIENT.hset,
        visitor_id,
        mapping={
            "profile_id": profile_id,
            "google_sub": subject,
            "auth_provider": "google",
            "name": display_name,
            "email": email,
        },
    )
    try:
        await chat_response_cache.invalidate_visitor(visitor_id)
    except RedisError:
        logger.exception("Chat cache invalidation failed after Google sign-in.")

    return {
        "ok": True,
        "name": display_name,
        "email": email,
        "profile_id": profile_id,
        "provider": "google",
    }


@router.post("/_leoai/auth/google/one-tap", response_class=JSONResponse)
@router.post("/auth/google/one-tap", response_class=JSONResponse)
@router.post("/_leoai/auth/google", response_class=JSONResponse)
@router.post("/auth/google", response_class=JSONResponse)
async def authenticate_google_one_tap(payload: GoogleOneTapRequest):
    """Verify a Google Identity Services credential and attach its profile to the visitor."""
    if not GOOGLE_CLIENT_ID:
        return JSONResponse(
            status_code=503,
            content={"error": True, "detail": "Google One Tap is not configured."},
        )

    try:
        visitor_id = _validate_visitor_id(payload.visitor_id)
    except ValueError:
        return JSONResponse(
            status_code=400,
            content={"error": True, "detail": "visitor_id contains invalid characters."},
        )

    try:
        claims = await asyncio.to_thread(
            _verify_google_one_tap_credential, payload.credential
        )
    except TransportError:
        logger.exception("Google One Tap credential verification network failure")
        return JSONResponse(
            status_code=503,
            content={"error": True, "detail": "Google sign-in is temporarily unavailable."},
        )
    except (GoogleAuthError, ValueError):
        logger.info("Rejected invalid Google One Tap credential")
        return JSONResponse(
            status_code=401,
            content={"error": True, "detail": "Invalid Google sign-in credential."},
        )

    try:
        response = await _persist_google_profile(visitor_id, claims)
    except ValueError:
        logger.info("Rejected Google credential without a valid subject.")
        return JSONResponse(
            status_code=401,
            content={"error": True, "detail": "Invalid Google sign-in credential."},
        )
    except RedisError:
        logger.exception("Unable to persist Google One Tap profile for visitor %s", visitor_id)
        return JSONResponse(
            status_code=503,
            content={"error": True, "detail": "Unable to save Google sign-in."},
        )
    return response


@router.post("/_leoai/auth/google/signout", response_class=JSONResponse)
@router.post("/auth/google/signout", response_class=JSONResponse)
async def sign_out_google(payload: GoogleSignOutRequest):
    """Clear the verified Google profile associated with a LeoBot visitor."""
    try:
        visitor_id = _validate_visitor_id(payload.visitor_id)
    except ValueError:
        return JSONResponse(
            status_code=400,
            content={"error": True, "detail": "visitor_id contains invalid characters."},
        )

    try:
        await asyncio.to_thread(
            REDIS_CLIENT.hdel,
            visitor_id,
            "profile_id",
            "google_sub",
            "auth_provider",
            "name",
            "email",
        )
        await chat_response_cache.invalidate_visitor(visitor_id)
    except RedisError:
        logger.exception("Unable to clear Google profile for visitor %s", visitor_id)
        return JSONResponse(
            status_code=503,
            content={"error": True, "detail": "Unable to sign out."},
        )

    return {"ok": True, "provider": "google", "signed_out": True}


@router.get("/_leoai/auth/google/popup")
async def start_google_popup(visitor_id: str = Query(...)):
    """Open Google's hosted account chooser and bind it to this visitor."""
    if not GOOGLE_CLIENT_ID:
        return JSONResponse(
            status_code=503,
            content={"error": True, "detail": "Google sign-in is not configured."},
        )

    try:
        visitor_id = _validate_visitor_id(visitor_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid visitor_id.")
    try:
        callback_url, _ = _google_redirect_details()
    except ValueError as exc:
        logger.error("Google popup configuration is invalid: %s", exc)
        raise HTTPException(status_code=503, detail="Google sign-in is not configured.")

    state = secrets.token_urlsafe(24)
    nonce = secrets.token_urlsafe(24)
    state_key = f"google-auth-state:{state}"
    try:
        await asyncio.to_thread(
            REDIS_CLIENT.setex,
            state_key,
            GOOGLE_AUTH_STATE_TTL_SECONDS,
            json.dumps({"visitor_id": visitor_id, "nonce": nonce}),
        )
    except RedisError:
        logger.exception("Unable to store Google popup state.")
        return JSONResponse(
            status_code=503,
            content={"error": True, "detail": "Google sign-in is temporarily unavailable."},
        )

    parameters = urlencode(
        {
            "client_id": GOOGLE_CLIENT_ID,
            "redirect_uri": callback_url,
            "response_type": "id_token",
            "response_mode": "fragment",
            "scope": "openid email profile",
            "state": state,
            "nonce": nonce,
            "prompt": "select_account",
        }
    )
    response = RedirectResponse(
        f"https://accounts.google.com/o/oauth2/v2/auth?{parameters}"
    )
    response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate"
    response.headers["Pragma"] = "no-cache"
    response.headers["Vary"] = "*"
    return response


@router.get("/_leoai/chat-sessions")
async def list_chat_sessions(
    visitor_id: str = Query(..., min_length=1, max_length=255),
    limit: int = Query(20, ge=1, le=20),
):
    """List at most 20 recent server-persisted chats for one visitor."""
    try:
        visitor_id = _validate_visitor_id(visitor_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid visitor_id.")
    return {
        "visitor_id": visitor_id,
        "sessions": await rag_agent.db.get_recent_chat_sessions(
            visitor_id, limit=limit
        ),
    }


@router.get("/_leoai/chat-sessions/{chat_session_id}")
async def get_chat_session(
    chat_session_id: str,
    visitor_id: str = Query(..., min_length=1, max_length=255),
):
    """Return one transcript after constraining it to the requested visitor."""
    try:
        visitor_id = _validate_visitor_id(visitor_id)
        chat_session_id = _validate_chat_session_id(chat_session_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid chat session.")
    messages = await rag_agent.db.get_chat_session_messages(
        visitor_id, chat_session_id
    )
    if not messages:
        raise HTTPException(status_code=404, detail="Chat session not found.")
    return {
        "visitor_id": visitor_id,
        "id": chat_session_id,
        "messages": messages,
    }


@router.patch("/_leoai/chat-sessions/{chat_session_id}")
async def update_chat_session(
    chat_session_id: str,
    payload: ChatSessionUpdateRequest,
):
    """Rename, pin, or group a chat session owned by the requested visitor."""
    try:
        visitor_id = _validate_visitor_id(payload.visitor_id)
        chat_session_id = _validate_chat_session_id(chat_session_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    fields = set(payload.model_fields_set)
    if not fields.intersection({"title", "pinned", "group"}):
        raise HTTPException(status_code=400, detail="No chat session update supplied.")

    title = payload.title.strip() if payload.title is not None else None
    if "title" in fields and not title:
        raise HTTPException(status_code=400, detail="Chat title cannot be empty.")
    if "pinned" in fields and payload.pinned is None:
        raise HTTPException(status_code=400, detail="Pinned must be a boolean.")

    group = payload.group.strip() if payload.group is not None else None
    clear_group = "group" in fields and not group
    updated = await rag_agent.db.update_chat_session(
        visitor_id,
        chat_session_id,
        title=title,
        pinned=payload.pinned if "pinned" in fields else None,
        group=group if not clear_group else None,
        clear_group=clear_group,
    )
    if updated is None:
        raise HTTPException(status_code=404, detail="Chat session not found.")
    return {"visitor_id": visitor_id, "session": updated}


@router.delete("/_leoai/chat-sessions/{chat_session_id}")
async def archive_chat_session(
    chat_session_id: str,
    visitor_id: str = Query(..., min_length=1, max_length=255),
):
    """Archive a visitor's chat session so it disappears from recent history."""
    try:
        visitor_id = _validate_visitor_id(visitor_id)
        chat_session_id = _validate_chat_session_id(chat_session_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    archived = await rag_agent.db.archive_chat_session(
        visitor_id, chat_session_id
    )
    if not archived:
        raise HTTPException(status_code=404, detail="Chat session not found.")
    return {"visitor_id": visitor_id, "id": chat_session_id, "archived": True}


@router.get(
    "/_leoai/auth/google/callback",
    response_class=HTMLResponse,
    name="google_popup_callback",
)
async def google_popup_callback(request: Request):
    """Bridge Google's fragment response back to the same-origin API."""
    try:
        callback_api, home_url = _google_redirect_details()
    except ValueError as exc:
        logger.error("Google callback configuration is invalid: %s", exc)
        raise HTTPException(status_code=503, detail="Google sign-in is not configured.")
    templates = request.app.state.templates
    response = templates.TemplateResponse(
        request,
        "auth/google-auth-callback.html",
        {"callback_api": callback_api, "home_url": home_url},
    )
    response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate"
    response.headers["Pragma"] = "no-cache"
    return response


@router.post(
    "/_leoai/auth/google/callback",
    response_class=JSONResponse,
    name="complete_google_popup",
)
async def complete_google_popup(payload: GooglePopupCallbackRequest):
    """Verify a popup credential and consume its short-lived login state."""
    state_key = f"google-auth-state:{payload.state}"
    try:
        raw_state = await asyncio.to_thread(REDIS_CLIENT.get, state_key)
    except RedisError:
        logger.exception("Unable to read Google popup state.")
        raise HTTPException(
            status_code=503, detail="Google sign-in is temporarily unavailable."
        )
    if raw_state is None:
        raise HTTPException(status_code=401, detail="Google sign-in expired.")
    try:
        stored = json.loads(raw_state)
        visitor_id = _validate_visitor_id(stored["visitor_id"])
        nonce = stored["nonce"]
        if not isinstance(nonce, str) or not nonce:
            raise ValueError("Invalid Google sign-in nonce.")
    except (json.JSONDecodeError, KeyError, TypeError, ValueError):
        raise HTTPException(status_code=401, detail="Invalid Google sign-in state.")

    try:
        claims = await asyncio.to_thread(
            _verify_google_one_tap_credential, payload.credential
        )
    except (GoogleAuthError, TransportError, ValueError):
        logger.warning("Rejected invalid Google popup credential.")
        raise HTTPException(status_code=401, detail="Invalid Google sign-in credential.")
    if claims.get("nonce") != nonce:
        raise HTTPException(status_code=401, detail="Invalid Google sign-in nonce.")

    try:
        consumed_state = await asyncio.to_thread(REDIS_CLIENT.getdel, state_key)
        if consumed_state != raw_state:
            raise HTTPException(status_code=401, detail="Google sign-in expired.")
        return await _persist_google_profile(visitor_id, claims)
    except ValueError:
        logger.info("Rejected Google popup credential without a valid subject.")
        raise HTTPException(status_code=401, detail="Invalid Google sign-in credential.")
    except RedisError:
        logger.exception("Unable to persist Google popup profile for visitor %s", visitor_id)
        raise HTTPException(status_code=503, detail="Unable to save Google sign-in.")


# === Main Chat API ===
class ChatRequestHandler:
    """Coordinate the web-widget chat use case independently of FastAPI routing.

    Infrastructure collaborators are injected so the orchestration can be tested
    with fakes and reused without coupling its business flow to route registration.
    """

    def __init__(
        self,
        *,
        rag_agent: RAGAgent,
        intent_detector: IntentDetector,
        response_cache: ChatResponseCache,
        request_filter: Any,
        redis_client: Any,
        rate_limit_check: Any,
    ) -> None:
        self.rag_agent = rag_agent
        self.intent_detector = intent_detector
        self.response_cache = response_cache
        self.request_filter = request_filter
        self.redis_client = redis_client
        self.rate_limit_check = rate_limit_check

    async def handle(self, msg: Message) -> Any:
        """Validate, classify, enrich, and answer one web-widget chat request."""
        # 1. Validate input and rate-limit before any model calls.
        try:
            filtered_request = self.request_filter.filter(
                msg.visitor_id,
                msg.question,
                consume_limit=False,
            )
        except HTTPException as exc:
            error_code = 510 if exc.status_code == 413 else exc.status_code
            return {"error": True, "error_code": error_code, "answer": exc.detail}

        # Keep using the normalized visitor ID for state and rate limiting.
        visitor_id = filtered_request.visitor_id
        chat_session_id = (
            ChatDBManager.normalize_chat_session_id(msg.chat_session_id)
            if msg.chat_session_id
            else ChatDBManager.derive_chat_session_id(
                "default",
                visitor_id,
                channel="web_widget",
                touchpoint_id=(
                    msg.touchpoint_id
                    or None
                ),
            )
        )
        try:
            if not await asyncio.to_thread(self.rate_limit_check, visitor_id):
                return {"error": True, "error_code": 429, "answer": "Too many messages"}
        except RequestFilterUnavailable:
            logger.exception("Unable to enforce chat rate limit")
            raise HTTPException(status_code=503, detail="Chat service temporarily unavailable")

        profile_id = await asyncio.to_thread(
            self.redis_client.hget, visitor_id, "profile_id"
        ) or None
        document_context = (
            msg.context == "agent" and msg.persona_id == "personal_assistant"
        )
        active_touchpoint_id = msg.touchpoint_id
        if not active_touchpoint_id and not document_context:
            active_touchpoint_id = await asyncio.to_thread(
                self.redis_client.hget, visitor_id, "touchpoint_id"
            )
        if isinstance(profile_id, bytes):
            profile_id = profile_id.decode("utf-8")
        if isinstance(active_touchpoint_id, bytes):
            active_touchpoint_id = active_touchpoint_id.decode("utf-8")
        active_touchpoint_type = msg.touchpoint_type
        if active_touchpoint_id:
            cached_touchpoint_type = await asyncio.to_thread(
                self.redis_client.hget, visitor_id, "touchpoint_type"
            )
            if isinstance(cached_touchpoint_type, bytes):
                cached_touchpoint_type = cached_touchpoint_type.decode("utf-8")
            if isinstance(cached_touchpoint_type, str) and cached_touchpoint_type:
                active_touchpoint_type = cached_touchpoint_type
        is_web_qr_touchpoint = (
            active_touchpoint_type or ""
        ).strip().casefold() == "web_qr"
        cache_request = None
        try:
            cache_request, cached_response = await self.response_cache.lookup(
                visitor_id,
                {
                    **msg.model_dump(mode="json"),
                    "visitor_id": visitor_id,
                    "chat_session_id": chat_session_id,
                    "active_touchpoint_id": active_touchpoint_id,
                    "profile_id": profile_id,
                },
            )
        except (RedisError, ValueError):
            logger.exception("Chat response cache lookup failed; processing the request.")
        else:
            if cached_response is not None:
                return cached_response

        # 2. Classify once, keeping channel metadata separate from the user's intent.
        intent_result = await self.intent_detector.detect_async(
            msg.question,
            RequestContext(
                channel="web_widget",
                visitor_id=visitor_id,
                context=msg.context,
                persona_id=msg.persona_id,
            ),
        )
        if (
            is_web_qr_touchpoint
            and intent_result.primary_intent is IntentType.DOCUMENT_CHAT
        ):
            intent_result = intent_result.model_copy(
                update={"primary_intent": IntentType.TOUCHPOINT_CHAT}
            )
        intent_is_clear = not intent_result.needs_clarification
        document_chat = False
        nearby_search = False

        match intent_result.primary_intent:
            case IntentType.DOCUMENT_CHAT:
                document_chat = intent_is_clear and not is_web_qr_touchpoint
            case IntentType.LOCATION_CHAT:
                nearby_search = intent_is_clear
            case IntentType.GENERAL_CHAT:
                pass
            case _:
                # TODO: Add dedicated handlers for intents beyond document/location/general.
                if intent_is_clear:
                    logger.debug(
                        "No specialized handler for intent '%s'; using general chat",
                        intent_result.primary_intent.value,
                    )

        # 3. Validate location parameters only for a clear location/chat request.
        result_limit = msg.result_limit
        radius_meters = None
        if nearby_search:
            try:
                result_limit = nearby_result_limit(
                    msg.question,
                    msg.result_limit,
                    intent_limit=intent_result.entities.get("result_limit"),
                )
                radius_meters = nearby_radius_meters(
                    msg.question,
                    intent_result.entities.get("radius_meters"),
                )
            except ValueError as exc:
                logger.warning("Invalid nearby-place parameters: %s", exc)
                raise HTTPException(status_code=400, detail=str(exc)) from exc
        if (
            intent_is_clear
            and not document_chat
            and (msg.latitude is None) != (msg.longitude is None)
        ):
            raise HTTPException(status_code=400, detail="latitude and longitude must be provided together")

        # 5. Select the isolated document touchpoint or the visitor's active one.
        if document_chat:
            touchpoint_id = DOCUMENT_CHAT_TOUCHPOINT_ID
        else:
            touchpoint_id = active_touchpoint_id
            if not touchpoint_id and document_context:
                touchpoint_id = await asyncio.to_thread(
                    self.redis_client.hget, visitor_id, "touchpoint_id"
                )
                if isinstance(touchpoint_id, bytes):
                    touchpoint_id = touchpoint_id.decode("utf-8")
                cache_request = None

        if (
            touchpoint_id is None
            and msg.latitude is not None
            and msg.longitude is not None
            and not nearby_search
            and not document_chat
            and intent_is_clear
        ):
            touchpoint = await self.rag_agent.create_geolocation_touchpoint(
                visitor_id, msg.latitude, msg.longitude
            )
            touchpoint_id = touchpoint["touchpoint_id"]

        # 6. Pass the same result into RAG and format its response.
        chat_result = await self.rag_agent.process_chat_message_with_metadata(
            user_id=visitor_id,
            user_message=msg.question,
            persona_id=msg.persona_id,
            cdp_profile_id=profile_id,
            touchpoint_id=touchpoint_id,
            target_language=msg.answer_in_language or "English",
            answer_in_format=msg.answer_in_format,
            latitude=None if document_chat else msg.latitude,
            longitude=None if document_chat else msg.longitude,
            touchpoint_name=msg.touchpoint_name,
            touchpoint_description=msg.touchpoint_description,
            touchpoint_type=active_touchpoint_type,
            touchpoint_keywords=msg.touchpoint_keywords,
            result_limit=result_limit,
            radius_meters=radius_meters,
            context=msg.context,
            temperature_score=msg.temperature_score,
            channel="web_widget",
            intent_result=intent_result,
            chat_session_id=chat_session_id,
        )
        response = {
            "question": msg.question,
            "answer": chat_result["response"],
            "visitor_id": visitor_id,
            "chat_session_id": chat_session_id,
            "touchpoint_id": touchpoint_id,
            "error_code": 500 if chat_result.get("error") else 0,
        }
        if chat_result.get("error"):
            response["error"] = True
        run_id = chat_result["enrichment_run_id"]
        if nearby_search:
            response["places"] = chat_result.get("places", [])
            similar_places = chat_result.get("similar_places", [])
            if similar_places and not run_id:
                response["similar_places"] = similar_places
                response["similar_places_notice"] = (
                    "Gợi ý tương tự, không phải kết quả khớp tên bạn tìm."
                    if (msg.answer_in_language or "").lower().startswith(("vi", "vietnam"))
                    else "Similar suggestions, not name matches for your search."
                )
                notice = response["similar_places_notice"]
                response["similar_places_answer"] = (
                    f"<p><strong>{escape(notice)}</strong></p>"
                    if msg.answer_in_format == "html"
                    else f"{notice}\n\n"
                ) + format_nearby_places_answer(
                    similar_places,
                    msg.answer_in_language or "English",
                    [],
                    msg.answer_in_format,
                )
        if run_id:
            response["enrichment_run_id"] = run_id
            response["enrichment_status_url"] = str(
                router.url_path_for("geo_places_enrichment_events", run_id=run_id)
            )
        if cache_request is not None and not response.get("error"):
            try:
                await self.response_cache.store(cache_request, response)
            except (RedisError, ValueError):
                logger.exception("Chat response cache write failed; returning fresh results.")
        return response


@router.post("/_leoai/ask", response_class=JSONResponse)
@router.post("/ask", response_class=JSONResponse)
async def handle_chat(msg: Message):
    """FastAPI adapter; the service owns the chat orchestration."""
    handler = ChatRequestHandler(
        rag_agent=rag_agent,
        intent_detector=intent_detector,
        response_cache=chat_response_cache,
        request_filter=chat_request_filter,
        redis_client=REDIS_CLIENT,
        rate_limit_check=is_safe_to_answer,
    )
    return await handler.handle(msg)


@router.get(
    "/_leoai/geo-places/enrichment/{run_id}/events",
    name="geo_places_enrichment_events",
)
async def geo_places_enrichment_events(run_id: str):
    """Stream committed discovery readiness before slower Dagster enrichment finishes."""

    async def status_events():
        last_status = None
        yield "retry: 5000\n\n"
        ready_task = asyncio.create_task(wait_for_geo_places_ready(run_id))
        status_task = None
        try:
            while True:
                if status_task is None:
                    status_task = asyncio.create_task(
                        asyncio.to_thread(get_geo_places_enrichment_status, run_id)
                    )
                watched_tasks: set[asyncio.Task[object]] = {status_task}
                if ready_task is not None:
                    watched_tasks.add(ready_task)
                await asyncio.wait(watched_tasks, return_when=asyncio.FIRST_COMPLETED)
                if ready_task is not None and ready_task.done():
                    try:
                        event = ready_task.result()
                    except (RedisError, ValueError):
                        logger.exception(
                            "Redis discovery notification unavailable for run %s; "
                            "falling back to Dagster status.",
                            run_id,
                        )
                        ready_task = None
                    else:
                        yield f"data: {json.dumps(event, separators=(',', ':'))}\n\n"
                        return

                try:
                    if not status_task.done():
                        continue
                    status = status_task.result()
                except DagsterGraphQLClientError:
                    logger.exception(
                        "Unable to stream Dagster status for enrichment run %s", run_id
                    )
                    yield "event: status_error\ndata: {}\n\n"
                    return
                status_task = None

                if status != last_status:
                    event = json.dumps(
                        {"run_id": run_id, "status": status},
                        separators=(",", ":"),
                    )
                    yield f"data: {event}\n\n"
                    last_status = status

                if status in TERMINAL_DAGSTER_STATUSES:
                    try:
                        await chat_response_cache.invalidate_places()
                    except RedisError:
                        logger.exception("Failed to invalidate chat cache for run %s", run_id)
                    return

                if ready_task is not None:
                    await asyncio.wait(
                        {ready_task}, timeout=ENRICHMENT_STATUS_POLL_SECONDS
                    )
                else:
                    await asyncio.sleep(ENRICHMENT_STATUS_POLL_SECONDS)
                yield ": keep-alive\n\n"
        finally:
            tasks: list[asyncio.Task[object]] = [
                task for task in (ready_task, status_task) if task is not None
            ]
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)

    return StreamingResponse(
        status_events(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )



# === demo-chatbot-ishop ===
@router.get("/_leoai/demo-chatbot-ishop", response_class=HTMLResponse)
async def demo_chat_in_ishop(request: Request):
    """
    Demo chatbot page for iShop UI.
    """
    ts = int(time.time())
    data = {"request": request, "HOSTNAME": HOSTNAME,
            "LEOBOT_DEV_MODE": LEOBOT_DEV_MODE, "timestamp": ts}
    templates = request.app.state.templates
    return templates.TemplateResponse(request, "demo-chatbot-ishop.html", data)

# === chat-with-docss ===
@router.get("/chat-with-docs", response_class=HTMLResponse)
@router.get("/_leoai/chat-with-docs", response_class=HTMLResponse)
async def chat_with_docs(request: Request):
    """
    Demo chatbot chat-with-docs
    """
    ts = int(time.time())
    data = {"request": request, "HOSTNAME": HOSTNAME,
            "LEOBOT_DEV_MODE": LEOBOT_DEV_MODE, "timestamp": ts}
    templates = request.app.state.templates
    return templates.TemplateResponse(request, "chat-with-docs.html", data)


# === Health Check Routes ===

@router.get("/ping", response_class=PlainTextResponse)
@router.get("/_leoai/ping", response_class=PlainTextResponse)
async def ping():
    """Simple service heartbeat check."""
    return "PONG"


@router.get("/_leoai/is-ready", response_class=JSONResponse)
@router.post("/_leoai/is-ready", response_class=JSONResponse)
async def is_ready():
    """Check whether the configured hosted AI provider has credentials."""
    return {"ok": is_ai_model_ready()}


@router.get("/ready", response_class=JSONResponse)
@router.get("/_leoai/ready", response_class=JSONResponse)
async def readiness():
    """Report dependency readiness for production probes and recovery checks."""
    checks: dict[str, dict[str, Any]] = {}
    try:
        async with get_async_pg_conn(
            os.getenv("LEO_DEFAULT_TENANT_ID", "default")
        ) as conn:
            await conn.fetchval("SELECT 1")
        checks["postgres"] = {"ok": True}
    except Exception as exc:
        checks["postgres"] = {"ok": False, "error": type(exc).__name__}

    try:
        pong = await asyncio.to_thread(REDIS_CLIENT.ping)
        checks["redis"] = {"ok": bool(pong)}
    except Exception as exc:
        checks["redis"] = {"ok": False, "error": type(exc).__name__}

    dagster_host = os.getenv("DAGSTER_HOST", "localhost")
    dagster_port = os.getenv("DAGSTER_WEB_PORT", "3000")
    try:
        async with httpx.AsyncClient(timeout=3) as client:
            response = await client.get(
                f"http://{dagster_host}:{dagster_port}/server_info"
            )
        checks["dagster"] = {
            "ok": response.status_code == 200,
            "status_code": response.status_code,
        }
    except Exception as exc:
        checks["dagster"] = {"ok": False, "error": type(exc).__name__}

    checks["ai_provider"] = {"ok": is_ai_model_ready()}
    ready = all(check["ok"] for check in checks.values())
    return JSONResponse(
        status_code=200 if ready else 503,
        content={"ok": ready, "checks": checks},
    )


# === Visitor Info Endpoint ===
@router.get("/_leoai/visitor-info", response_class=JSONResponse)
@router.get("/visitor-info", response_class=JSONResponse)
async def get_visitor_info(
    visitor_id: str = Query(...),
    name: str | None = None,
    touchpoint_id: str | None = None,
    touchpoint_name: str | None = None,
    touchpoint_description: str | None = None,
    touchpoint_type: str | None = None,
    touchpoint_full_url: str | None = None,
):
    """
    Fetch or update visitor info stored in Redis.
    Used to persist visitor names and touchpoints across sessions.
    """
    try:
        visitor_id = _validate_visitor_id(visitor_id)
    except ValueError:
        return JSONResponse(
            status_code=400,
            content={"error": "visitor_id contains invalid characters"},
        )
    if touchpoint_id is not None:
        touchpoint_id = touchpoint_id.strip()
        if not touchpoint_id:
            touchpoint_id = None
        elif len(touchpoint_id) > 64:
            return JSONResponse(
                status_code=400,
                content={"error": "touchpoint_id is too long"},
            )

    try:
        redis_data = await asyncio.to_thread(REDIS_CLIENT.hgetall, visitor_id)
    except RedisError:
        logger.exception("Unable to read visitor info for visitor %s", visitor_id)
        return JSONResponse(
            status_code=503,
            content={"error": "Visitor service temporarily unavailable"},
        )
    cached_name = _redis_text(redis_data.get("name", ""))
    cached_touchpoint = _redis_text(redis_data.get("touchpoint_id", ""))
    cached_touchpoint_name = _redis_text(
        redis_data.get("touchpoint_name", "")
    )
    cached_touchpoint_description = _redis_text(
        redis_data.get("touchpoint_description", "")
    )
    cached_touchpoint_type = _redis_text(
        redis_data.get("touchpoint_type", "")
    )
    cached_touchpoint_full_url = _redis_text(
        redis_data.get("touchpoint_full_url", "")
    )
    active_touchpoint_id = touchpoint_id or cached_touchpoint
    active_touchpoint_name = touchpoint_name or _redis_text(
        cached_touchpoint_name
    )
    active_touchpoint_description = (
        touchpoint_description
        if touchpoint_description is not None
        else cached_touchpoint_description
    )
    active_touchpoint_type = touchpoint_type or _redis_text(
        cached_touchpoint_type
    )
    active_touchpoint_full_url = (
        touchpoint_full_url
        if touchpoint_full_url is not None
        else cached_touchpoint_full_url
    )

    # Update cache only if new values differ
    updates = {}
    if name and name != cached_name:
        updates["name"] = name
    if touchpoint_id and touchpoint_id != cached_touchpoint:
        updates["touchpoint_id"] = touchpoint_id
    if active_touchpoint_id and (
        not active_touchpoint_name
        or not active_touchpoint_type
        or (
            active_touchpoint_type == "web_qr"
            and not active_touchpoint_full_url
        )
    ):
        touchpoint_context = await rag_agent.db.get_touchpoint_context(
            active_touchpoint_id,
            user_id=visitor_id,
            tenant_id="default",
        )
        if touchpoint_context:
            active_touchpoint_name = (
                touchpoint_context.get("name") or active_touchpoint_name
            )
            active_touchpoint_description = (
                touchpoint_context.get("description")
                or active_touchpoint_description
            )
            active_touchpoint_type = (
                touchpoint_context.get("type") or active_touchpoint_type
            )
            active_touchpoint_full_url = (
                touchpoint_context.get("full_url")
                or touchpoint_context.get("url")
                or active_touchpoint_full_url
            )
    if active_touchpoint_name and active_touchpoint_name != cached_touchpoint_name:
        updates["touchpoint_name"] = active_touchpoint_name
    if active_touchpoint_id and (
        active_touchpoint_description != cached_touchpoint_description
        or (active_touchpoint_type or "web") != cached_touchpoint_type
        or active_touchpoint_full_url != cached_touchpoint_full_url
    ):
        updates["touchpoint_description"] = active_touchpoint_description
        updates["touchpoint_type"] = active_touchpoint_type or "web"
        updates["touchpoint_full_url"] = active_touchpoint_full_url
    if updates:
        try:
            await asyncio.to_thread(
                REDIS_CLIENT.hset,
                visitor_id,
                mapping=updates,
            )
            await chat_response_cache.invalidate_visitor(visitor_id)
        except RedisError:
            logger.exception("Chat cache invalidation failed for updated visitor context.")

    response = {
        "visitor_id": visitor_id,
        "name": name or cached_name or "",
        "email": _redis_text(redis_data.get("email", "")),
        "profile_id": _redis_text(redis_data.get("profile_id", "")),
        "auth_provider": _redis_text(redis_data.get("auth_provider", "")),
        "google_sub": _redis_text(redis_data.get("google_sub", "")),
        "init_touchpoint_id": active_touchpoint_id or "",
        "cached": bool(redis_data),
        "error_code": 0
    }
    if active_touchpoint_id:
        response["touchpoint"] = {
            "touchpoint_id": active_touchpoint_id,
            "name": active_touchpoint_name,
            "description": active_touchpoint_description,
            "type": active_touchpoint_type or "web",
            "full_url": active_touchpoint_full_url,
        }
    return response


@router.post("/_leoai/touchpoint/geolocation", response_class=JSONResponse)
@router.post("/touchpoint/geolocation", response_class=JSONResponse)
async def create_geolocation_touchpoint(
    payload: GeolocationTouchpointRequest,
):
    """Create/update a geolocation touchpoint and return nearby places."""
    try:
        visitor_id = _validate_visitor_id(payload.visitor_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid visitor_id.")
    try:
        result = await rag_agent.create_geolocation_touchpoint(
            visitor_id,
            payload.latitude,
            payload.longitude,
            payload.touchpoint_id,
            payload.name,
            payload.description,
            payload.type,
            payload.keywords,
        )
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    try:
        await asyncio.to_thread(
            REDIS_CLIENT.hset,
            visitor_id,
            mapping={
                "touchpoint_id": result["touchpoint_id"],
                "touchpoint_name": result.get("name") or payload.name,
                "touchpoint_description": (
                    result.get("description") or payload.description
                ),
                "touchpoint_type": result.get("type") or payload.type,
                "touchpoint_full_url": "",
            },
        )
    except RedisError:
        logger.exception("Unable to persist geolocation touchpoint for visitor %s", visitor_id)
        raise HTTPException(
            status_code=503,
            detail="Unable to save touchpoint.",
        )
    try:
        await chat_response_cache.invalidate_visitor(visitor_id)
    except RedisError:
        logger.exception("Chat cache invalidation failed after geolocation update.")
    result["recommended_actions"] = _build_recommended_actions(
        result.get("nearby_places", [])
    )
    return result


@router.post("/_leoai/touchpoint/web-qr", response_class=JSONResponse)
@router.post("/touchpoint/web-qr", response_class=JSONResponse)
async def create_web_qr_touchpoint(
    payload: WebQrTouchpointRequest,
):
    """Fetch a QR URL and persist its page context as a web QR touchpoint."""
    try:
        visitor_id = _validate_visitor_id(payload.visitor_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid visitor_id.")
    try:
        result = await rag_agent.create_web_qr_touchpoint(
            visitor_id,
            str(payload.full_url),
            payload.touchpoint_id,
        )
    except KnowledgeInputError as exc:
        logger.warning("QR touchpoint URL rejected: %s", exc)
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except KnowledgeFetchError as exc:
        logger.warning("QR touchpoint URL could not be fetched: %s", exc)
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except ValueError as exc:
        logger.warning("QR touchpoint could not be saved: %s", exc)
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    try:
        await asyncio.to_thread(
            REDIS_CLIENT.hset,
            visitor_id,
            mapping={
                "touchpoint_id": result["touchpoint_id"],
                "touchpoint_name": result.get("name") or "QR touchpoint",
                "touchpoint_description": result.get("description") or "",
                "touchpoint_type": result.get("type") or "web_qr",
                "touchpoint_full_url": (
                    result.get("full_url") or result.get("url") or str(payload.full_url)
                ),
            },
        )
    except RedisError:
        logger.exception("Unable to persist QR touchpoint for visitor %s", visitor_id)
        raise HTTPException(
            status_code=503,
            detail="Unable to save touchpoint.",
        )
    try:
        await chat_response_cache.invalidate_visitor(visitor_id)
    except RedisError:
        logger.exception("Chat cache invalidation failed after QR touchpoint update.")
    return result


@router.post("/_leoai/touchpoint/reset", response_class=JSONResponse)
@router.post("/touchpoint/reset", response_class=JSONResponse)
async def reset_touchpoint(payload: ResetTouchpointRequest):
    """Clear the active touchpoint context for a visitor."""
    try:
        visitor_id = _validate_visitor_id(payload.visitor_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid visitor_id.")

    try:
        await asyncio.to_thread(
            REDIS_CLIENT.hdel,
            visitor_id,
            "touchpoint_id",
            "touchpoint_name",
            "touchpoint_description",
            "touchpoint_type",
            "touchpoint_full_url",
        )
        await chat_response_cache.invalidate_visitor(visitor_id)
    except RedisError:
        logger.exception("Unable to reset touchpoint for visitor %s", visitor_id)
        raise HTTPException(
            status_code=503,
            detail="Unable to reset touchpoint.",
        )
    return {"error_code": 0, "visitor_id": visitor_id}
