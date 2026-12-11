import logging

import httpx
from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from leoai.chat.agent import RAGAgent
from leobot_router.common.webhook_processor import (
    WebhookChannel,
    WebhookMessageProcessor,
)
from leobot_router.leobot_request_filter import RequestFilterUnavailable
from leobot_apps.main_config import ZALO_OA_ACCESS_TOKEN

logger = logging.getLogger("leobot-zalo")
router = APIRouter()
rag_agent = RAGAgent()


async def send_message_to_zalo(recipient_id: str, message_text: str) -> None:
    """Send a text reply through the Zalo Official Account API."""
    url = "https://openapi.zalo.me/v3.0/oa/message/cs"
    params = {"access_token": ZALO_OA_ACCESS_TOKEN}
    payload = {
        "recipient": {"user_id": recipient_id},
        "message": {"text": message_text},
    }
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.post(url, params=params, json=payload)
            response.raise_for_status()
            data = response.json()
            if data.get("error") == 0:
                logger.info("Sent message to Zalo user %s", recipient_id)
            else:
                logger.warning("Zalo API returned an error: %s", data)
    except httpx.HTTPError:
        logger.exception("Failed to send message to Zalo user %s", recipient_id)


message_processor = WebhookMessageProcessor(
    rag_agent=rag_agent,
    channel=WebhookChannel(
        persona_id="zalo_user",
        touchpoint_id="zalo",
        channel="zalo_oa",
    ),
    sender=send_message_to_zalo,
    logger=logger,
)


@router.post("/_leoai/zalo-webhook", response_class=JSONResponse)
async def zalo_webhook_handler(request: Request):
    """Handle inbound Zalo Official Account text messages."""
    try:
        body = await request.json()
        if body.get("event_name") == "user_send_text":
            user_id = body.get("sender", {}).get("id")
            message = body.get("message", {}).get("text")
            if user_id and message:
                await message_processor.process(user_id, message)
    except RequestFilterUnavailable:
        logger.exception("Zalo chat rate-limit store is unavailable")
        return JSONResponse(status_code=503, content={"error": "Chat service unavailable"})
    except Exception:
        logger.exception("Error in Zalo webhook handler")
        return JSONResponse(status_code=500, content={"error": "Webhook processing failed"})
    return {"ok": True}
