"""Reusable webhook message processing for external chat channels.

Routers own transport parsing and response contracts. This service owns the
channel-independent application flow: input filtering, RAG invocation, and
delivery through an injected channel adapter.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Awaitable, Callable

from leoai.chat.agent import RAGAgent
from leobot_router.leobot_request_filter import (
    FilteredChatRequest,
    filter_webhook_message,
)

MessageFilter = Callable[[str, str], FilteredChatRequest | None]
MessageSender = Callable[[str, str], Awaitable[None]]


@dataclass(frozen=True)
class WebhookChannel:
    """Channel-specific identity passed to the RAG application service."""

    persona_id: str
    touchpoint_id: str
    channel: str


class WebhookMessageProcessor:
    """Orchestrate a validated inbound message and its outbound AI reply."""

    def __init__(
        self,
        *,
        rag_agent: RAGAgent,
        channel: WebhookChannel,
        sender: MessageSender,
        message_filter: MessageFilter = filter_webhook_message,
        logger: logging.Logger | None = None,
    ) -> None:
        self._rag_agent = rag_agent
        self._channel = channel
        self._sender = sender
        self._message_filter = message_filter
        self._logger = logger or logging.getLogger(__name__)

    async def process(self, visitor_id: str, message: str) -> bool:
        """Process one message; return False when input is rejected."""
        filtered = self._message_filter(visitor_id, message)
        if filtered is None:
            self._logger.warning(
                "Rejected invalid or rate-limited %s message",
                self._channel.channel,
            )
            return False

        self._logger.info(
            "%s user '%s' sent an accepted message",
            self._channel.channel,
            filtered.visitor_id,
        )
        reply = await self._rag_agent.process_chat_message(
            user_id=filtered.visitor_id,
            user_message=filtered.message,
            persona_id=self._channel.persona_id,
            cdp_profile_id="",
            touchpoint_id=self._channel.touchpoint_id,
            channel=self._channel.channel,
        )
        await self._sender(visitor_id, reply)
        return True
