"""Tenant-scoped entity resolution for enterprise chat.

The resolver translates natural-language names, locations, and business codes
into database records before prompt construction. Database access remains in
the repository; this module only plans searches, ranks returned candidates,
and connects approved knowledge metadata.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import re
import unicodedata
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Protocol

from pydantic import BaseModel, Field
from redis import Redis
from redis.exceptions import RedisError

from leoai.enterprise_chat_cache import EnterpriseChatCache
from leobot_apps.main_config import REDIS_HOST, REDIS_PORT, REDIS_USER_SESSION_DB


logger = logging.getLogger(__name__)

ENTITY_RESOLUTION_CACHE_VERSION = "v1"
ENTITY_RESOLUTION_CACHE_TTL_SECONDS = 300
MIN_ENTITY_CONFIDENCE = 0.22
MAX_ENTITY_CANDIDATES = 3
AMBIGUOUS_SCORE_DELTA = 0.08

ENTITY_STOP_WORDS = frozenset({
    "all", "and", "current", "give", "how", "investment", "latest",
    "opportunity", "opportunities", "our", "please", "project", "projects",
    "show", "summary", "that", "the", "this", "what", "which", "báo",
    "báo cáo", "các", "cho", "cơ hội", "của", "đầu tư", "dự án", "hiện",
    "tóm tắt", "và", "về", "xin",
})
RESOURCE_TITLE_FIELDS = (
    "name", "legal_name", "trading_name", "unit_code", "metric_name",
    "metric_code",
)
RESOURCE_CODE_FIELDS = (
    "opportunity_code", "project_code", "legal_entity_code", "unit_code",
    "metric_code",
)
RESOURCE_LOCATION_FIELDS = (
    "address", "district", "city", "region_id",
)
LOW_VALUE_MATCH_TOKENS = frozenset({
    "demo", "dat", "land", "binh", "chanh",
})

STORE_SCRIPT = """
if (redis.call('GET', KEYS[1]) or '0') ~= ARGV[1] then
    return 0
end
redis.call('SET', KEYS[2], ARGV[2], 'EX', ARGV[3])
return 1
"""


def normalize_entity_text(value: Any) -> str:
    """Return accent-insensitive text for deterministic entity comparisons."""
    text = unicodedata.normalize("NFKD", str(value or ""))
    text = "".join(
        character
        for character in text
        if not unicodedata.combining(character)
    )
    return " ".join(
        re.sub(r"[^a-zA-Z0-9]+", " ", text.casefold()).split()
    )


class ResolvedEntity(BaseModel):
    resource: str
    record_id: str
    code: str | None = None
    title: str
    location: str | None = None
    confidence: float = Field(ge=0, le=1)


class EntityResolutionResult(BaseModel):
    original_question: str
    optimized_question: str
    primary_entity: ResolvedEntity | None = None
    entities: list[ResolvedEntity] = Field(default_factory=list)
    knowledge_source_ids: list[str] = Field(default_factory=list)
    knowledge_sources: list[dict[str, Any]] = Field(default_factory=list)
    record_groups: dict[str, list[dict[str, Any]]] = Field(default_factory=dict)
    ambiguous: bool = False

    def as_prompt_context(self) -> dict[str, Any]:
        """Exclude full record payloads from the compact prompt-resolution block."""
        return self.model_dump(mode="json", exclude={"record_groups"})


class EnterpriseEntityRepository(Protocol):
    """Repository contract consumed by the resolver; data access stays outside it."""

    supports_entity_resolution_cache: bool

    async def search_enterprise_records(
        self,
        tenant_id: str,
        resource: str,
        terms: Sequence[str],
        *,
        limit: int,
    ) -> list[dict[str, Any]]: ...

    async def find_related_enterprise_sources(
        self,
        tenant_id: str,
        *,
        entities: Sequence[dict[str, Any]],
        search_phrases: Sequence[str],
        limit: int,
    ) -> list[dict[str, Any]]: ...


class EntityResolutionCacheStore(Protocol):
    async def get(
        self,
        tenant_id: str,
        payload: dict[str, Any],
    ) -> EntityResolutionResult | None: ...

    async def set(
        self,
        tenant_id: str,
        payload: dict[str, Any],
        result: EntityResolutionResult,
    ) -> bool: ...


@dataclass(frozen=True)
class ScoredEntity:
    resource: str
    record: dict[str, Any]
    confidence: float


class EntitySearchPlanner:
    """Produce accented, unaccented, identifier, and phrase search candidates."""

    MAX_PHRASES = 16
    IDENTIFIER_PATTERN = re.compile(
        r"(?i)\b(?:[A-Z]{2,}(?:[-_/][A-Z0-9]+)+)\b"
    )
    WORD_PATTERN = re.compile(
        r"[A-Za-zÀ-ỹ0-9][A-Za-zÀ-ỹ0-9_-]*"
    )

    def phrases(self, question: str) -> list[str]:
        normalized = normalize_entity_text(question)
        normalized_phrases = self._token_phrases(
            normalized.split(),
            {
                normalize_entity_text(word)
                for word in ENTITY_STOP_WORDS
                if word
            },
        )
        raw_phrases = self._token_phrases(
            self.WORD_PATTERN.findall(question),
            {word.casefold() for word in ENTITY_STOP_WORDS},
        )
        identifiers = self.IDENTIFIER_PATTERN.findall(question)
        candidates = {
            phrase
            for phrase in [*identifiers, *normalized_phrases, *raw_phrases]
            if phrase.strip()
        }
        return sorted(
            candidates,
            key=lambda value: (-len(value), value),
        )[:self.MAX_PHRASES]

    @staticmethod
    def _token_phrases(
        raw_tokens: Sequence[str],
        stop_words: set[str],
    ) -> list[str]:
        tokens = [
            token
            for token in raw_tokens
            if token.casefold() not in stop_words and len(token) > 1
        ]
        phrases = list(tokens)
        for width in (4, 3, 2):
            phrases.extend(
                " ".join(tokens[index:index + width])
                for index in range(len(tokens) - width + 1)
            )
        return phrases


class EntityCandidateScorer:
    """Rank records using exact code/title matches before token overlap."""

    def rank(
        self,
        question: str,
        record_groups: Mapping[str, Sequence[dict[str, Any]]],
    ) -> list[ScoredEntity]:
        normalized_question = normalize_entity_text(question)
        question_tokens = set(normalized_question.split())
        scored = [
            ScoredEntity(resource, dict(record), score)
            for resource, records in record_groups.items()
            for record in records
            if (score := self._score(
                normalized_question,
                question_tokens,
                record,
            )) > 0
        ]
        return sorted(
            scored,
            key=lambda candidate: (
                -candidate.confidence,
                str(candidate.record.get("updated_at") or ""),
                candidate.resource,
            ),
        )

    @classmethod
    def _score(
        cls,
        normalized_question: str,
        question_tokens: set[str],
        record: Mapping[str, Any],
    ) -> float:
        score = 0.0
        score += 0.58 * sum(
            bool(code and code in normalized_question)
            for code in cls._normalized_values(record, RESOURCE_CODE_FIELDS)
        )
        for title in cls._normalized_values(record, RESOURCE_TITLE_FIELDS):
            if title == normalized_question:
                score += 0.5
            elif len(title) >= 4 and title in normalized_question:
                score += 0.34
        score += 0.16 * sum(
            bool(location and location in normalized_question)
            for location in cls._normalized_values(
                record,
                RESOURCE_LOCATION_FIELDS,
            )
        )

        searchable_tokens = {
            token
            for field in (
                RESOURCE_TITLE_FIELDS
                + RESOURCE_CODE_FIELDS
                + RESOURCE_LOCATION_FIELDS
            )
            for token in normalize_entity_text(record.get(field)).split()
        }
        meaningful_overlap = {
            token
            for token in question_tokens & searchable_tokens
            if len(token) > 2 and token not in LOW_VALUE_MATCH_TOKENS
        }
        score += min(0.2, 0.035 * len(meaningful_overlap))
        return min(1.0, score)

    @staticmethod
    def _normalized_values(
        record: Mapping[str, Any],
        fields: Sequence[str],
    ) -> list[str]:
        return [
            normalized
            for field in fields
            if (normalized := normalize_entity_text(record.get(field)))
        ]


class EntityPromptOptimizer:
    """Build a concise, evidence-oriented scope annotation for model prompts."""

    @staticmethod
    def optimize(
        original: str,
        entities: Sequence[ResolvedEntity],
        knowledge_sources: Sequence[dict[str, Any]],
        ambiguous: bool,
    ) -> str:
        if not entities:
            return " ".join(original.split())

        primary = entities[0]
        primary_label = primary.title
        if primary.code:
            primary_label += f" ({primary.code})"
        if primary.location:
            primary_label += f", {primary.location}"
        qualifiers = [primary_label]

        if len(entities) > 1:
            qualifiers.append(
                "Liên quan: "
                + "; ".join(entity.title for entity in entities[1:])
            )
        if knowledge_sources:
            qualifiers.append(
                "Nguồn liên kết: "
                + "; ".join(
                    str(source.get("name") or source.get("code_name"))
                    for source in knowledge_sources[:3]
                )
            )
        if ambiguous:
            qualifiers.append(
                "Cần ưu tiên bản ghi khớp cao nhất và nêu rõ bất định"
            )
        return (
            f"{' '.join(original.split())} "
            f"[Phạm vi đã phân giải: {' | '.join(qualifiers)}]"
        )


class EntityResolutionCache:
    """Best-effort Redis cache sharing enterprise-chat tenant revisions."""

    def __init__(
        self,
        client: Redis | None = None,
        *,
        ttl_seconds: int = ENTITY_RESOLUTION_CACHE_TTL_SECONDS,
    ):
        self.client = client if client is not None else Redis(
            host=REDIS_HOST,
            port=REDIS_PORT,
            db=REDIS_USER_SESSION_DB,
            decode_responses=True,
            socket_connect_timeout=1,
            socket_timeout=1,
        )
        self.ttl_seconds = ttl_seconds

    @staticmethod
    def _response_key(tenant_id: str, payload: dict[str, Any]) -> str:
        encoded = json.dumps(
            payload,
            sort_keys=True,
            ensure_ascii=False,
            separators=(",", ":"),
            allow_nan=False,
        )
        fingerprint = hashlib.sha256(encoded.encode("utf-8")).hexdigest()
        tenant_hash = EnterpriseChatCache.tenant_digest(tenant_id)
        return (
            f"enterprise-entity-resolution:{ENTITY_RESOLUTION_CACHE_VERSION}:"
            f"{tenant_hash}:response:{fingerprint}"
        )

    async def get(
        self,
        tenant_id: str,
        payload: dict[str, Any],
    ) -> EntityResolutionResult | None:
        revision_key = EnterpriseChatCache.revision_key(tenant_id)
        response_key = self._response_key(tenant_id, payload)
        revision, stored = await asyncio.to_thread(
            self.client.mget,
            revision_key,
            response_key,
        )
        if stored is None:
            return None
        entry = json.loads(stored)
        if not isinstance(entry, dict):
            raise ValueError("Invalid entity resolution cache entry.")
        current_revision = (
            revision.decode("utf-8")
            if isinstance(revision, bytes)
            else revision
        ) or "0"
        if entry.get("revision") != current_revision:
            return None
        result = entry.get("result")
        if not isinstance(result, dict):
            raise ValueError("Invalid cached entity resolution result.")
        return EntityResolutionResult.model_validate(result)

    async def set(
        self,
        tenant_id: str,
        payload: dict[str, Any],
        result: EntityResolutionResult,
    ) -> bool:
        revision_key = EnterpriseChatCache.revision_key(tenant_id)
        response_key = self._response_key(tenant_id, payload)
        revision = await asyncio.to_thread(self.client.get, revision_key)
        current_revision = (
            revision.decode("utf-8")
            if isinstance(revision, bytes)
            else revision
        ) or "0"
        encoded = json.dumps(
            {
                "revision": current_revision,
                "result": result.model_dump(mode="json"),
            },
            ensure_ascii=False,
            separators=(",", ":"),
            allow_nan=False,
        )
        return bool(
            await asyncio.to_thread(
                self.client.eval,
                STORE_SCRIPT,
                2,
                revision_key,
                response_key,
                current_revision,
                encoded,
                self.ttl_seconds,
            )
        )


class NullEntityResolutionCache:
    """No-op cache for custom repositories and isolated unit tests."""

    async def get(
        self,
        tenant_id: str,
        payload: dict[str, Any],
    ) -> None:
        return None

    async def set(
        self,
        tenant_id: str,
        payload: dict[str, Any],
        result: EntityResolutionResult,
    ) -> bool:
        return False


class EnterpriseEntityResolver:
    """Orchestrate tenant-safe search, ranking, caching, and prompt shaping."""

    def __init__(
        self,
        repository: EnterpriseEntityRepository,
        *,
        planner: EntitySearchPlanner | None = None,
        scorer: EntityCandidateScorer | None = None,
        prompt_optimizer: EntityPromptOptimizer | None = None,
        cache: EntityResolutionCacheStore | None = None,
    ):
        self.repository = repository
        self.planner = planner or EntitySearchPlanner()
        self.scorer = scorer or EntityCandidateScorer()
        self.prompt_optimizer = prompt_optimizer or EntityPromptOptimizer()
        cache_supported = bool(
            type(repository).__dict__.get(
                "supports_entity_resolution_cache",
                False,
            )
        )
        self.cache = (
            cache
            if cache is not None
            else EntityResolutionCache()
            if cache_supported
            else NullEntityResolutionCache()
        )

    async def resolve(
        self,
        tenant_id: str,
        question: str,
        resources: Sequence[str],
        allowed_resources: set[str],
        include_knowledge_sources: bool = False,
    ) -> EntityResolutionResult:
        scoped_resources = tuple(
            dict.fromkeys(
                resource
                for resource in resources
                if resource in allowed_resources
            )
        )
        cache_payload = {
            "question": normalize_entity_text(question),
            "resources": sorted(scoped_resources),
            "include_knowledge_sources": include_knowledge_sources,
        }
        cached = await self._read_cache(tenant_id, cache_payload)
        if cached is not None:
            return cached

        phrases = self.search_phrases(question)
        candidates = await self._load_candidates(
            tenant_id,
            scoped_resources,
            phrases,
        )
        resolved = [
            candidate
            for candidate in self.scorer.rank(question, candidates)
            if candidate.confidence >= MIN_ENTITY_CONFIDENCE
        ][:MAX_ENTITY_CANDIDATES]
        entities = [
            self._to_resolved_entity(candidate)
            for candidate in resolved
        ]
        primary = entities[0] if entities else None
        ambiguous = self._is_ambiguous(entities)

        knowledge_sources = await self._load_related_sources(
            tenant_id,
            entities,
            phrases,
            include_knowledge_sources,
        )
        result = EntityResolutionResult(
            original_question=question,
            optimized_question=self.prompt_optimizer.optimize(
                question,
                entities,
                knowledge_sources,
                ambiguous,
            ),
            primary_entity=primary,
            entities=entities,
            knowledge_source_ids=[
                str(source["id"])
                for source in knowledge_sources
                if source.get("id")
            ],
            knowledge_sources=knowledge_sources,
            record_groups=self._record_groups(
                scoped_resources,
                resolved,
            ),
            ambiguous=ambiguous,
        )
        await self._write_cache(tenant_id, cache_payload, result)
        return result

    def search_phrases(self, question: str) -> list[str]:
        """Compatibility helper for callers that need search-plan visibility."""
        return self.planner.phrases(question)

    async def _load_candidates(
        self,
        tenant_id: str,
        resources: Sequence[str],
        phrases: Sequence[str],
    ) -> dict[str, list[dict[str, Any]]]:
        if not phrases or not resources:
            return {}
        searches = await asyncio.gather(*[
            self.repository.search_enterprise_records(
                tenant_id,
                resource,
                phrases,
                limit=10,
            )
            for resource in resources
        ])
        return {
            resource: records
            for resource, records in zip(resources, searches)
            if records
        }

    async def _load_related_sources(
        self,
        tenant_id: str,
        entities: Sequence[ResolvedEntity],
        phrases: Sequence[str],
        include_knowledge_sources: bool,
    ) -> list[dict[str, Any]]:
        if not entities or not include_knowledge_sources:
            return []
        try:
            related_sources = self.repository.find_related_enterprise_sources
        except AttributeError:
            return []
        if not callable(related_sources):
            return []
        return await related_sources(
            tenant_id,
            entities=[
                {
                    "resource": entity.resource,
                    "record_id": entity.record_id,
                    "code": entity.code,
                    "title": entity.title,
                }
                for entity in entities
            ],
            search_phrases=phrases,
            limit=6,
        )

    @staticmethod
    def _is_ambiguous(entities: Sequence[ResolvedEntity]) -> bool:
        return (
            len(entities) > 1
            and entities[0].confidence - entities[1].confidence
            < AMBIGUOUS_SCORE_DELTA
        )

    @staticmethod
    def _record_groups(
        resources: Sequence[str],
        candidates: Sequence[ScoredEntity],
    ) -> dict[str, list[dict[str, Any]]]:
        return {
            resource: records
            for resource in resources
            if (
                records := [
                    candidate.record
                    for candidate in candidates
                    if candidate.resource == resource
                ]
            )
        }

    @staticmethod
    def _to_resolved_entity(candidate: ScoredEntity) -> ResolvedEntity:
        record = candidate.record
        code = next(
            (
                str(record[field])
                for field in RESOURCE_CODE_FIELDS
                if record.get(field)
            ),
            None,
        )
        title = next(
            (
                str(record[field])
                for field in RESOURCE_TITLE_FIELDS
                if record.get(field)
            ),
            candidate.resource,
        )
        location = next(
            (
                str(record[field])
                for field in RESOURCE_LOCATION_FIELDS
                if record.get(field)
            ),
            None,
        )
        return ResolvedEntity(
            resource=candidate.resource,
            record_id=str(record["id"]),
            code=code,
            title=title,
            location=location,
            confidence=candidate.confidence,
        )

    async def _read_cache(
        self,
        tenant_id: str,
        payload: dict[str, Any],
    ) -> EntityResolutionResult | None:
        try:
            # Resolver entries share EnterpriseChatCache's tenant revision, so
            # current record/knowledge mutations invalidate both cache layers.
            return await self.cache.get(tenant_id, payload)
        except (RedisError, ValueError, json.JSONDecodeError) as exc:
            # Resolution remains available when Redis is offline; cache failures
            # must not turn an otherwise answerable question into an outage.
            logger.warning("Entity resolution cache lookup failed: %s", exc)
            return None

    async def _write_cache(
        self,
        tenant_id: str,
        payload: dict[str, Any],
        result: EntityResolutionResult,
    ) -> None:
        try:
            await self.cache.set(tenant_id, payload, result)
        except (RedisError, ValueError, json.JSONDecodeError) as exc:
            logger.warning("Entity resolution cache write failed: %s", exc)

    @staticmethod
    def _score_candidates(
        question: str,
        record_groups: Mapping[str, Sequence[dict[str, Any]]],
    ) -> list[dict[str, Any]]:
        """Compatibility adapter for focused scorer tests."""
        return [
            {
                "resource": candidate.resource,
                "record": candidate.record,
                "confidence": candidate.confidence,
            }
            for candidate in EntityCandidateScorer().rank(
                question,
                record_groups,
            )
        ]

    @staticmethod
    def _candidate_model(candidate: Mapping[str, Any]) -> ResolvedEntity:
        """Compatibility adapter for legacy direct-call tests."""
        return EnterpriseEntityResolver._to_resolved_entity(
            ScoredEntity(
                resource=candidate["resource"],
                record=dict(candidate["record"]),
                confidence=float(candidate["confidence"]),
            )
        )

    @staticmethod
    def _optimized_question(
        original: str,
        entities: Sequence[ResolvedEntity],
        knowledge_sources: Sequence[dict[str, Any]],
        ambiguous: bool,
    ) -> str:
        """Compatibility adapter around the prompt optimizer."""
        return EntityPromptOptimizer.optimize(
            original,
            entities,
            knowledge_sources,
            ambiguous,
        )
