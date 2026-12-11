import logging

import httpx
from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, PlainTextResponse

from leoai.chat.agent import RAGAgent
from leobot_router.common.webhook_processor import (
    WebhookChannel,
    WebhookMessageProcessor,
)
from leobot_router.leobot_request_filter import RequestFilterUnavailable
from leobot_apps.main_config import (
    BASE_URL_FB_MSG,
    FB_PAGE_ACCESS_TOKEN,
    FB_VERIFY_TOKEN,
)

logger = logging.getLogger("leobot-facebook")
router = APIRouter()
rag_agent = RAGAgent()


async def send_message_to_facebook(recipient_id: str, message_text: str) -> None:
    """Send a text reply through the Facebook Messenger API."""
    url = f"{BASE_URL_FB_MSG}?access_token={FB_PAGE_ACCESS_TOKEN}"
    payload = {"recipient": {"id": recipient_id}, "message": {"text": message_text}}
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.post(url, json=payload)
            response.raise_for_status()
            logger.info("Sent message to Facebook user %s", recipient_id)
    except httpx.HTTPError:
        logger.exception("Failed to send message to Facebook user %s", recipient_id)


message_processor = WebhookMessageProcessor(
    rag_agent=rag_agent,
    channel=WebhookChannel(
        persona_id="fb_user",
        touchpoint_id="facebook",
        channel="facebook_messenger",
    ),
    sender=send_message_to_facebook,
    logger=logger,
)


@router.get("/_leoai/fb-webhook", response_class=JSONResponse)
async def verify_fb_webhook(request: Request):
    """Verify the Facebook webhook subscription."""
    params = request.query_params
    if (
        params.get("hub.mode") == "subscribe"
        and params.get("hub.verify_token") == FB_VERIFY_TOKEN
    ):
        logger.info("Facebook webhook verified")
        return PlainTextResponse(params.get("hub.challenge"))
    logger.warning("Facebook webhook verification failed")
    return JSONResponse(status_code=403, content={"error": "Verification failed"})


@router.post("/_leoai/fb-webhook", response_class=JSONResponse)
async def fb_webhook_handler(request: Request):
    """Handle inbound Facebook Messenger text messages."""
    try:
        body = await request.json()
        for entry in body.get("entry", []):
            for event in entry.get("messaging", []):
                sender_id = event.get("sender", {}).get("id")
                message = event.get("message", {}).get("text")
                if sender_id and message:
                    await message_processor.process(sender_id, message)
    except RequestFilterUnavailable:
        logger.exception("Facebook chat rate-limit store is unavailable")
        return JSONResponse(status_code=503, content={"error": "Chat service unavailable"})
    except Exception:
        logger.exception("Error in Facebook webhook handler")
        return JSONResponse(status_code=500, content={"error": "Webhook processing failed"})
    return {"ok": True}
