from unittest.mock import AsyncMock

import pytest

from leobot_router.common.webhook_processor import (
    WebhookChannel,
    WebhookMessageProcessor,
)
from leobot_router.leobot_request_filter import FilteredChatRequest


@pytest.mark.asyncio
async def test_processor_filters_invokes_rag_and_sends_reply():
    rag_agent = AsyncMock()
    rag_agent.process_chat_message.return_value = "AI reply"
    sender = AsyncMock()
    request_filter = lambda visitor_id, message: FilteredChatRequest(
        visitor_id=visitor_id.strip(),
        message=message.strip(),
    )
    processor = WebhookMessageProcessor(
        rag_agent=rag_agent,
        channel=WebhookChannel("fb_user", "facebook", "facebook_messenger"),
        sender=sender,
        message_filter=request_filter,
    )

    processed = await processor.process(" visitor-1 ", " hello ")

    assert processed is True
    rag_agent.process_chat_message.assert_awaited_once_with(
        user_id="visitor-1",
        user_message="hello",
        persona_id="fb_user",
        cdp_profile_id="",
        touchpoint_id="facebook",
        channel="facebook_messenger",
    )
    sender.assert_awaited_once_with(" visitor-1 ", "AI reply")


@pytest.mark.asyncio
async def test_processor_does_not_call_rag_or_sender_when_filter_rejects():
    rag_agent = AsyncMock()
    sender = AsyncMock()
    processor = WebhookMessageProcessor(
        rag_agent=rag_agent,
        channel=WebhookChannel("zalo_user", "zalo", "zalo_oa"),
        sender=sender,
        message_filter=lambda visitor_id, message: None,
    )

    processed = await processor.process("visitor-1", "invalid")

    assert processed is False
    rag_agent.process_chat_message.assert_not_awaited()
    sender.assert_not_awaited()
