import asyncio
import json
import logging
import math
import os
from collections.abc import Mapping
from time import time_ns
from typing import Sequence
from uuid import NAMESPACE_URL, uuid5
from uuid6 import uuid7
import httpx
from google.api_core.exceptions import GoogleAPIError
from google.genai.errors import ClientError as GenAIClientError
from openai import OpenAIError
from leoai.ai.client import (
    TOUCHPOINT_EMBEDDING_DIMENSIONS,
    get_touchpoint_embedding_model,
)
from leoai.infrastructure.database import get_async_pg_conn, sha256_hash, to_pgvector
from leobot_apps.main_config import CHAT_HISTORY_RETENTION_DAYS

logger = logging.getLogger("ChatDB")
NEARBY_PLACES_RADIUS_METERS = int(
    os.getenv("NEARBY_PLACES_RADIUS_METERS", "6000")
)
NEARBY_PLACES_LIMIT = int(os.getenv("NEARBY_PLACES_LIMIT", "5"))
TOUCHPOINT_NAME_DEFAULT = "Web visitor"
TOUCHPOINT_TYPE_DEFAULT = "web"
PLACE_VECTOR_MAX_DISTANCE = 0.35
PLACE_VECTOR_TIMEOUT_SECONDS = 5
TOUCHPOINT_CONTEXT_CONTENT_MAX_LENGTH = 100_000


class NearbyLocationUnavailable(ValueError):
    """The visitor has not supplied coordinates or an owned location touchpoint."""


def build_touchpoint_embedding_text(
    name: str | None,
    description: str | None,
    touchpoint_type: str | None,
    keywords: Sequence[str] | None,
) -> str:
    """Build stable text for a touchpoint's dedicated embedding."""
    parts = [
        f"name: {(name or '').strip()}",
        f"description: {(description or '').strip()}",
        f"type: {(touchpoint_type or '').strip()}",
        f"keywords: {', '.join(keyword.strip() for keyword in (keywords or []) if keyword.strip())}",
    ]
    return "\n".join(parts)


def get_touchpoint_full_url(
    full_url: object, metadata: object = None
) -> str | None:
    """Read a URL from the dedicated column or legacy JSONB metadata."""
    if isinstance(full_url, str) and full_url:
        return full_url
    if isinstance(metadata, str):
        try:
            metadata = json.loads(metadata)
        except json.JSONDecodeError:
            logger.warning("Touchpoint metadata contains invalid JSON.")
            return None
    if not isinstance(metadata, Mapping):
        if metadata is not None:
            logger.warning("Touchpoint metadata is not a JSON object.")
        return None
    legacy_url = metadata.get("full_url") or metadata.get("url")
    if legacy_url is None:
        return None
    if not isinstance(legacy_url, str):
        logger.warning("Touchpoint metadata URL is not a string.")
        return None
    return legacy_url


class ChatDBManager:
    def __init__(self, embedding_model):
        self.embedding_model = embedding_model

    @staticmethod
    def normalize_chat_session_id(chat_session_id: str | None) -> str:
        if not isinstance(chat_session_id, str):
            raise ValueError("chat_session_id must be text")
        chat_session_id = chat_session_id.strip()
        if not chat_session_id:
            raise ValueError("chat_session_id must not be empty")
        if len(chat_session_id) > 64:
            raise ValueError("chat_session_id must be 64 characters or fewer")
        return chat_session_id

    @staticmethod
    def derive_chat_session_id(
        tenant_id: str,
        user_id: str,
        channel: str = "webchat",
        touchpoint_id: str | None = None,
    ) -> str:
        scope = f"{tenant_id}:{user_id}:{channel}:{touchpoint_id or 'no-touchpoint'}"
        return sha256_hash(scope)[:64]

    async def _ensure_chat_session(
        self,
        conn,
        *,
        tenant_id: str,
        user_id: str,
        chat_session_id: str,
        cdp_profile_id: str | None,
        touchpoint_id: str | None,
        persona_id: str | None,
        channel: str,
        title: str | None = None,
    ) -> None:
        await conn.execute(
            """
            INSERT INTO chat_sessions (
                tenant_id, user_id, chat_session_id, cdp_profile_id,
                touchpoint_id, persona_id, channel, title
            )
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
            ON CONFLICT (tenant_id, user_id, chat_session_id) DO UPDATE
            SET cdp_profile_id = COALESCE(EXCLUDED.cdp_profile_id, chat_sessions.cdp_profile_id),
                touchpoint_id = COALESCE(EXCLUDED.touchpoint_id, chat_sessions.touchpoint_id),
                persona_id = COALESCE(EXCLUDED.persona_id, chat_sessions.persona_id),
                title = COALESCE(chat_sessions.title, EXCLUDED.title),
                channel = CASE
                    WHEN chat_sessions.channel = 'webchat' THEN EXCLUDED.channel
                    ELSE chat_sessions.channel
                END,
                updated_at = NOW()
            """,
            tenant_id,
            user_id,
            chat_session_id,
            cdp_profile_id,
            touchpoint_id,
            persona_id,
            channel,
            title,
        )

    async def upsert_geolocation_touchpoint(
        self,
        user_id: str,
        latitude: float,
        longitude: float,
        touchpoint_id: str | None = None,
        tenant_id: str = "default",
        name: str = TOUCHPOINT_NAME_DEFAULT,
        description: str = "",
        touchpoint_type: str = TOUCHPOINT_TYPE_DEFAULT,
        keywords: Sequence[str] = (),
    ) -> dict:
        """Persist a visitor location and return nearby PostGIS places."""
        if not isinstance(user_id, str):
            raise ValueError("user_id must be a string")
        user_id = user_id.strip()
        if not user_id:
            raise ValueError("user_id must be non-empty")
        if len(user_id) > 255:
            raise ValueError("user_id must be 255 characters or fewer")
        if (
            isinstance(latitude, bool)
            or not isinstance(latitude, (int, float))
            or not math.isfinite(latitude)
            or not -90 <= latitude <= 90
        ):
            raise ValueError("latitude or longitude is out of range")
        if (
            isinstance(longitude, bool)
            or not isinstance(longitude, (int, float))
            or not math.isfinite(longitude)
            or not -180 <= longitude <= 180
        ):
            raise ValueError("latitude or longitude is out of range")
        if touchpoint_id is not None:
            if not isinstance(touchpoint_id, str):
                raise ValueError("touchpoint_id must be a string")
            touchpoint_id = touchpoint_id.strip()
            if not touchpoint_id:
                raise ValueError("touchpoint_id must be non-empty")
            if len(touchpoint_id) > 64:
                raise ValueError("touchpoint_id must be 64 characters or fewer")
        if len(touchpoint_type) > 50:
            raise ValueError("touchpoint type must be 50 characters or fewer")
        if any(not isinstance(keyword, str) or not keyword.strip() for keyword in keywords):
            raise ValueError("touchpoint keywords must be non-empty strings")

        touchpoint_id = touchpoint_id or str(uuid7())
        embedding_model = get_touchpoint_embedding_model()
        embedding = await asyncio.to_thread(
            embedding_model.encode,
            build_touchpoint_embedding_text(
                name, description, touchpoint_type, keywords
            ),
            normalize_embeddings=True,
        )
        embedding_vector = embedding.tolist()
        if len(embedding_vector) != TOUCHPOINT_EMBEDDING_DIMENSIONS:
            raise ValueError(
                "touchpoint embedding must have "
                f"{TOUCHPOINT_EMBEDDING_DIMENSIONS} dimensions; "
                f"got {len(embedding_vector)}"
            )
        embedding_str = to_pgvector(embedding_vector)
        async with get_async_pg_conn(tenant_id) as conn:
            saved_touchpoint = await conn.fetchval(
                """
                INSERT INTO touchpoints (
                    touchpoint_id, user_id, tenant_id, latitude, longitude, geom,
                    name, description, type, keywords, embedding,
                    updated_at, last_seen_at
                )
                VALUES (
                    $1, $4, $5, $2, $3,
                    ST_SetSRID(ST_MakePoint(
                        $7::double precision, $6::double precision
                    ), 4326),
                    $8, $9, $10, $11, $12::vector,
                    NOW(), NOW()
                )
                ON CONFLICT (tenant_id, touchpoint_id) DO UPDATE SET
                    user_id = EXCLUDED.user_id,
                    latitude = EXCLUDED.latitude,
                    longitude = EXCLUDED.longitude,
                    geom = EXCLUDED.geom,
                    name = EXCLUDED.name,
                    description = EXCLUDED.description,
                    type = EXCLUDED.type,
                    keywords = EXCLUDED.keywords,
                    embedding = EXCLUDED.embedding,
                    updated_at = NOW(),
                    last_seen_at = NOW()
                WHERE touchpoints.user_id = EXCLUDED.user_id
                RETURNING touchpoint_id;
                """,
                touchpoint_id,
                latitude,
                longitude,
                user_id,
                tenant_id,
                latitude,
                longitude,
                name,
                description,
                touchpoint_type,
                list(keywords),
                embedding_str,
            )
            if saved_touchpoint is None:
                raise ValueError("touchpoint_id already belongs to another visitor.")
            places = await conn.fetch(
                """
                SELECT id, name, address, description, category, tags,
                       ST_Distance(
                           geom::geography,
                           ST_SetSRID(ST_MakePoint(
                               $2::double precision, $1::double precision
                           ), 4326)::geography
                       ) AS distance_meters
                FROM geo_places
                WHERE ST_DWithin(
                    geom::geography,
                    ST_SetSRID(ST_MakePoint(
                        $2::double precision, $1::double precision
                    ), 4326)::geography,
                    $3
                )
                  AND tenant_id IN ($5, 'global')
                ORDER BY geom::geography <-> ST_SetSRID(ST_MakePoint(
                    $2::double precision, $1::double precision
                ), 4326)::geography
                LIMIT $4;
                """,
                latitude,
                longitude,
                NEARBY_PLACES_RADIUS_METERS,
                NEARBY_PLACES_LIMIT,
                tenant_id,
            )

        return {
            "touchpoint_id": touchpoint_id,
            "latitude": latitude,
            "longitude": longitude,
            "nearby_places": [
                {
                    "id": str(row["id"]),
                    "name": row["name"],
                    "address": row["address"],
                    "description": row["description"],
                    "category": row["category"],
                    "tags": row["tags"] or [],
                    "distance_meters": round(float(row["distance_meters"]), 1),
                }
                for row in places
            ],
        }

    async def get_touchpoint_context(
        self,
        touchpoint_id: str | None,
        *,
        user_id: str,
        tenant_id: str = "default",
    ) -> dict | None:
        if not touchpoint_id:
            return None
        async with get_async_pg_conn(tenant_id) as conn:
            row = await conn.fetchrow(
                """
                SELECT touchpoint_id, latitude, longitude, name, description,
                       type, keywords, content, full_url, metadata
                FROM touchpoints
                WHERE tenant_id = $1 AND touchpoint_id = $2 AND user_id = $3;
                """,
                tenant_id,
                touchpoint_id,
                user_id,
            )
            if not row:
                return None
            places = []
            if row["latitude"] is not None and row["longitude"] is not None:
                places = await conn.fetch(
                    """
                    SELECT id, name, address, description, category, tags,
                           ST_Distance(
                               geom::geography,
                               ST_SetSRID(ST_MakePoint(
                                   $2::double precision, $1::double precision
                               ), 4326)::geography
                           ) AS distance_meters
                    FROM geo_places
                    WHERE ST_DWithin(
                        geom::geography,
                        ST_SetSRID(ST_MakePoint(
                            $2::double precision, $1::double precision
                        ), 4326)::geography,
                        $3
                    )
                      AND tenant_id IN ($5, 'global')
                    ORDER BY geom::geography <-> ST_SetSRID(
                        ST_MakePoint(
                            $2::double precision, $1::double precision
                        ) , 4326
                    )::geography
                    LIMIT $4;
                    """,
                    row["latitude"],
                    row["longitude"],
                    NEARBY_PLACES_RADIUS_METERS,
                    NEARBY_PLACES_LIMIT,
                    tenant_id,
                )
        full_url = get_touchpoint_full_url(
            row["full_url"] if "full_url" in row.keys() else None,
            row["metadata"] if "metadata" in row.keys() else None,
        )
        return {
            "latitude": (
                float(row["latitude"]) if row["latitude"] is not None else None
            ),
            "longitude": (
                float(row["longitude"]) if row["longitude"] is not None else None
            ),
            "name": row["name"],
            "description": row["description"],
            "type": row["type"],
            "keywords": row["keywords"] or [],
            "full_url": full_url,
            "url": full_url,
            "content": (
                (row["content"] if "content" in row.keys() else "") or ""
            )[:TOUCHPOINT_CONTEXT_CONTENT_MAX_LENGTH],
            "nearby_places": [
                {
                    "id": str(place["id"]),
                    "name": place["name"],
                    "address": place["address"],
                    "description": place["description"],
                    "category": place["category"],
                    "tags": place["tags"] or [],
                    "distance_meters": round(float(place["distance_meters"]), 1),
                }
                for place in places
            ],
        }

    async def upsert_web_qr_touchpoint(
        self,
        user_id: str,
        full_url: str,
        name: str,
        description: str,
        keywords: Sequence[str],
        content: str,
        touchpoint_id: str | None = None,
        tenant_id: str = "default",
    ) -> dict:
        """Persist crawled QR page context as a visitor-owned touchpoint."""
        user_id = user_id.strip()
        full_url = full_url.strip()
        if not user_id:
            raise ValueError("user_id must be non-empty")
        if not full_url:
            raise ValueError("full_url must be non-empty")
        if len(user_id) > 50:
            raise ValueError("user_id must be 50 characters or fewer")
        if len(name) > 500 or len(description) > 5000:
            raise ValueError("touchpoint metadata is too long")
        if any(not isinstance(keyword, str) or not keyword.strip() for keyword in keywords):
            raise ValueError("touchpoint keywords must be non-empty strings")

        touchpoint_id = touchpoint_id or str(
            uuid5(NAMESPACE_URL, f"web_qr:{tenant_id}:{user_id}:{full_url}")
        )
        embedding_model = get_touchpoint_embedding_model()
        embedding = await asyncio.to_thread(
            embedding_model.encode,
            build_touchpoint_embedding_text(
                name,
                f"{description}\n{content[:10000]}",
                "web_qr",
                keywords,
            ),
            normalize_embeddings=True,
        )
        embedding_vector = embedding.tolist()
        if len(embedding_vector) != TOUCHPOINT_EMBEDDING_DIMENSIONS:
            raise ValueError(
                "touchpoint embedding must have "
                f"{TOUCHPOINT_EMBEDDING_DIMENSIONS} dimensions; "
                f"got {len(embedding_vector)}"
            )
        embedding_str = to_pgvector(embedding_vector)
        async with get_async_pg_conn(tenant_id) as conn:
            saved_touchpoint = await conn.fetchval(
                """
                INSERT INTO touchpoints (
                    touchpoint_id, user_id, tenant_id, latitude, longitude, geom,
                    name, description, type, keywords, content, full_url,
                    embedding, metadata,
                    updated_at, last_seen_at
                )
                VALUES (
                    $1, $2, $3, NULL, NULL, NULL,
                    $4, $5, 'web_qr', $6, $7, $8::text, $9::vector,
                    jsonb_build_object('full_url', $8::text), NOW(), NOW()
                )
                ON CONFLICT (tenant_id, touchpoint_id) DO UPDATE SET
                    user_id = EXCLUDED.user_id,
                    latitude = NULL,
                    longitude = NULL,
                    geom = NULL,
                    name = EXCLUDED.name,
                    description = EXCLUDED.description,
                    type = EXCLUDED.type,
                    keywords = EXCLUDED.keywords,
                    content = EXCLUDED.content,
                    full_url = EXCLUDED.full_url,
                    embedding = EXCLUDED.embedding,
                    metadata = COALESCE(touchpoints.metadata, '{}'::jsonb)
                        || EXCLUDED.metadata,
                    updated_at = NOW(),
                    last_seen_at = NOW()
                WHERE touchpoints.user_id = EXCLUDED.user_id
                RETURNING touchpoint_id;
                """,
                touchpoint_id,
                user_id,
                tenant_id,
                name,
                description,
                list(keywords),
                content,
                full_url,
                embedding_str,
            )
            if saved_touchpoint is None:
                raise ValueError("touchpoint_id already belongs to another visitor.")

        return {
            "touchpoint_id": touchpoint_id,
            "full_url": full_url,
            "url": full_url,
            "name": name,
            "description": description,
            "keywords": list(keywords),
            "type": "web_qr",
            "latitude": None,
            "longitude": None,
            "nearby_places": [],
        }

    async def resolve_nearby_location(
        self,
        touchpoint_id: str | None,
        *,
        user_id: str,
        latitude: float | None = None,
        longitude: float | None = None,
        tenant_id: str = "default",
    ) -> tuple[float, float]:
        """Resolve validated coordinates directly or from a visitor-owned touchpoint."""
        if not isinstance(user_id, str):
            raise ValueError("user_id must be a string")
        user_id = user_id.strip()
        if not user_id:
            raise ValueError("user_id must be non-empty")
        if len(user_id) > 255:
            raise ValueError("user_id must be 255 characters or fewer")
        if touchpoint_id is not None:
            if not isinstance(touchpoint_id, str):
                raise ValueError("touchpoint_id must be a string")
            touchpoint_id = touchpoint_id.strip()
            if not touchpoint_id:
                touchpoint_id = None
            elif len(touchpoint_id) > 64:
                raise ValueError("touchpoint_id must be 64 characters or fewer")
        if (latitude is None) != (longitude is None):
            raise ValueError("latitude and longitude must be provided together")
        if latitude is None or longitude is None:
            async with get_async_pg_conn(tenant_id) as conn:
                location = await conn.fetchrow(
                    """
                    SELECT latitude, longitude FROM touchpoints
                    WHERE tenant_id = $1 AND touchpoint_id = $2 AND user_id = $3;
                    """,
                    tenant_id,
                    touchpoint_id,
                    user_id,
                )
            if (
                location is None
                or location["latitude"] is None
                or location["longitude"] is None
            ):
                raise NearbyLocationUnavailable("A visitor location is required.")
            latitude = float(location["latitude"])
            longitude = float(location["longitude"])
        if (
            isinstance(latitude, bool)
            or not isinstance(latitude, (int, float))
            or not math.isfinite(latitude)
            or not -90 <= latitude <= 90
        ):
            raise ValueError("latitude or longitude is out of range")
        if (
            isinstance(longitude, bool)
            or not isinstance(longitude, (int, float))
            or not math.isfinite(longitude)
            or not -180 <= longitude <= 180
        ):
            raise ValueError("latitude or longitude is out of range")
        return latitude, longitude

    async def find_nearby_places(
        self,
        touchpoint_id: str | None,
        search_terms: Sequence[str] = (),
        limit: int = NEARBY_PLACES_LIMIT,
        *,
        user_id: str,
        latitude: float | None = None,
        longitude: float | None = None,
        radius_meters: float = NEARBY_PLACES_RADIUS_METERS,
        tenant_id: str = "default",
        similar_places: list[dict] | None = None,
    ) -> list[dict]:
        """Return name matches; optionally collect vector recommendations separately."""
        if isinstance(limit, bool) or not isinstance(limit, int) or limit <= 0:
            raise ValueError("limit must be positive")
        if (
            isinstance(radius_meters, bool)
            or not isinstance(radius_meters, (int, float))
            or not math.isfinite(radius_meters)
            or radius_meters <= 0
        ):
            raise ValueError("radius_meters must be positive and finite")
        latitude, longitude = await self.resolve_nearby_location(
            touchpoint_id,
            user_id=user_id,
            latitude=latitude,
            longitude=longitude,
            tenant_id=tenant_id,
        )
        if isinstance(search_terms, (str, bytes)):
            raise ValueError("search_terms must be a sequence of strings")
        if any(not isinstance(term, str) for term in search_terms):
            raise ValueError("search_terms must contain only strings")
        terms = [term.strip().lower() for term in search_terms if term.strip()]
        semantic_rows = []
        async with get_async_pg_conn(tenant_id) as conn:
            rows = await conn.fetch(
                """
                WITH location AS (
                    SELECT ST_SetSRID(ST_MakePoint(
                        $1::double precision, $2::double precision
                    ), 4326)::geography AS point
                )
                SELECT p.id, p.name, p.address, p.description, p.category, p.tags,
                       ST_Distance(p.geom::geography, t.point) AS distance_meters
                FROM geo_places AS p
                CROSS JOIN location AS t
                WHERE p.tenant_id IN ($6, 'global')
                  AND ST_DWithin(p.geom::geography, t.point, $4)
                  AND (
                      cardinality($3::text[]) = 0
                      OR EXISTS (
                          SELECT 1
                          FROM unnest($3::text[]) AS term
                          WHERE to_tsvector(
                              'simple', coalesce(p.name, '')
                          ) @@ plainto_tsquery('simple', term)
                      )
                  )
                ORDER BY distance_meters, p.id
                LIMIT $5;
                """,
                longitude,
                latitude,
                terms,
                radius_meters,
                limit,
                tenant_id,
            )
            if (
                similar_places is not None
                and terms
                and len(rows) < limit
                and self.embedding_model is not None
            ):
                has_vectors = await conn.fetchval(
                    """
                    SELECT EXISTS (
                        SELECT 1
                        FROM geo_places AS p
                        JOIN knowledge_sources AS ks
                          ON ks.metadata->>'geo_place_id' = p.id::text
                         AND ks.tenant_id = p.tenant_id
                        JOIN knowledge_chunks AS kc
                          ON kc.source_id = ks.id AND kc.tenant_id = ks.tenant_id
                        WHERE p.tenant_id IN ($4, 'global')
                          AND p.id::text <> ALL($5::text[])
                          AND ks.status = 'active'
                          AND (ks.metadata->>'source' = 'geo_places'
                               OR ks.metadata->>'provider' = 'brave_search')
                          AND ST_DWithin(
                              p.geom::geography,
                              ST_SetSRID(ST_MakePoint(
                                  $1::double precision, $2::double precision
                              ), 4326)::geography,
                              $3
                          )
                    )
                    """,
                    longitude, latitude, radius_meters, tenant_id,
                    [str(row["id"]) for row in rows],
                )
                if has_vectors:
                    try:
                        embedding = await asyncio.wait_for(
                            asyncio.to_thread(
                                self.embedding_model.encode,
                                " ".join(terms),
                                normalize_embeddings=True,
                            ),
                            timeout=PLACE_VECTOR_TIMEOUT_SECONDS,
                        )
                        vector = embedding.tolist()
                        if (
                            len(vector) != 768
                            or any(
                                isinstance(value, bool)
                                or not isinstance(value, (int, float))
                                or not math.isfinite(value)
                                for value in vector
                            )
                            or not any(value != 0 for value in vector)
                        ):
                            raise ValueError("Invalid 768-dimensional place search vector")
                    except (
                        TimeoutError, ValueError, RuntimeError, GoogleAPIError,
                        GenAIClientError, OpenAIError, httpx.HTTPError,
                    ):
                        logger.exception(
                            "Semantic nearby search failed; retaining %d lexical "
                            "matches and allowing discovery to fill missing results.",
                            len(rows),
                        )
                    else:
                        semantic_rows = await conn.fetch(
                            """
                            WITH location AS (
                                SELECT ST_SetSRID(ST_MakePoint(
                                    $1::double precision, $2::double precision
                                ), 4326)::geography AS point
                            )
                            SELECT p.id, p.name, p.address, p.description,
                                   p.category, p.tags,
                                   ST_Distance(p.geom::geography, t.point)
                                       AS distance_meters,
                                   min(kc.embedding <=> $6::vector) AS vector_distance
                            FROM geo_places AS p
                            CROSS JOIN location AS t
                            JOIN knowledge_sources AS ks
                              ON ks.metadata->>'geo_place_id' = p.id::text
                             AND ks.tenant_id = p.tenant_id
                            JOIN knowledge_chunks AS kc
                              ON kc.source_id = ks.id AND kc.tenant_id = ks.tenant_id
                            WHERE p.tenant_id IN ($5, 'global')
                              AND ST_DWithin(p.geom::geography, t.point, $3)
                              AND ks.status = 'active'
                              AND ks.is_current
                              AND kc.retrievable
                              AND (ks.metadata->>'source' = 'geo_places'
                                   OR ks.metadata->>'provider' = 'brave_search')
                              AND kc.embedding <=> $6::vector <= $7
                              AND p.id::text <> ALL($8::text[])
                            GROUP BY p.id, p.name, p.address, p.description,
                                     p.category, p.tags, t.point
                            ORDER BY distance_meters, vector_distance, p.id
                            LIMIT $4
                            """,
                            longitude, latitude, radius_meters,
                            limit, tenant_id, to_pgvector(vector),
                            PLACE_VECTOR_MAX_DISTANCE,
                            [str(row["id"]) for row in rows],
                        )
        if similar_places is not None:
            similar_places.extend(self._serialize_places(semantic_rows))
        return self._serialize_places(rows)

    @staticmethod
    def _serialize_places(rows) -> list[dict]:
        return [
            {
                "id": str(row["id"]),
                "name": row["name"],
                "address": row["address"],
                "description": row["description"],
                "category": row["category"],
                "tags": row["tags"] or [],
                "distance_meters": round(float(row["distance_meters"]), 1),
            }
            for row in rows
        ]

    async def save_chat_message(self, user_id, role, message,
                                cdp_profile_id=None, persona_id=None,
                                touchpoint_id=None, keywords=None,
                                tenant_id="default", chat_session_id=None,
                                channel="webchat",
                                *, embed: bool = True):
        if not user_id or not message:
            return

        if keywords is None:
            keywords = []
        if chat_session_id is None:
            chat_session_id = self.derive_chat_session_id(
                tenant_id, user_id, touchpoint_id=touchpoint_id
            )
        else:
            chat_session_id = self.normalize_chat_session_id(chat_session_id)

        msg_hash = sha256_hash(
            f"{user_id}:{chat_session_id}:{role}:{message}:{time_ns()}"
        )
        msg_vector_str = None
        if embed:
            loop = asyncio.get_event_loop()
            msg_vector = await loop.run_in_executor(
                None,
                lambda: self.embedding_model.encode(
                    f"{role}: {message}", normalize_embeddings=True
                ).tolist()
            )
            msg_vector_str = to_pgvector(msg_vector)

        async with get_async_pg_conn(tenant_id) as conn:
            cdp_profile_id = await self._existing_cdp_profile_id(
                conn, tenant_id, cdp_profile_id
            )
            await self._ensure_chat_session(
                conn,
                tenant_id=tenant_id,
                user_id=user_id,
                chat_session_id=chat_session_id,
                cdp_profile_id=cdp_profile_id,
                touchpoint_id=touchpoint_id,
                persona_id=persona_id,
                channel=channel,
                title=message[:128] if role == "user" else None,
            )
            inserted = await conn.fetchrow("""
                INSERT INTO chat_messages
                (message_hash, user_id, cdp_profile_id, tenant_id, persona_id,
                 touchpoint_id, chat_session_id, role, message, keywords, created_at)
                VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,NOW())
                ON CONFLICT (tenant_id, message_hash) DO NOTHING
                RETURNING message_hash;
            """, msg_hash, user_id, cdp_profile_id, tenant_id, persona_id,
                touchpoint_id, chat_session_id, role, message, keywords)

            if inserted and msg_vector_str is not None:
                await conn.execute("""
                    INSERT INTO chat_message_embeddings
                    (message_hash, tenant_id, embedding, created_at)
                    VALUES ($1,$2,$3::vector,NOW())
                    ON CONFLICT (tenant_id, message_hash) DO NOTHING;
                """, msg_hash, tenant_id, msg_vector_str)

        logger.info(f"💾 Stored {role} message for user={user_id}")

    async def get_recent_chat_sessions(
        self, user_id: str, tenant_id: str = "default", limit: int = 20
    ) -> list[dict]:
        """Return recent per-session summaries without mixing visitor histories."""
        limit = max(1, min(20, int(limit)))
        async with get_async_pg_conn(tenant_id) as conn:
            rows = await conn.fetch(
                """
                SELECT chat_session_id, touchpoint_id, title,
                       metadata, created_at, updated_at
                FROM chat_sessions
                WHERE tenant_id = $1 AND user_id = $2
                  AND status = 'active'
                  AND updated_at >= NOW() - ($4 * INTERVAL '1 day')
                ORDER BY
                    CASE WHEN metadata ->> 'pinned' = 'true' THEN 1 ELSE 0 END DESC,
                    updated_at DESC
                LIMIT $3
                """,
                tenant_id,
                user_id,
                limit,
                CHAT_HISTORY_RETENTION_DAYS,
            )
        sessions = []
        for row in rows:
            metadata = row["metadata"] or {}
            if isinstance(metadata, str):
                metadata = json.loads(metadata)
            sessions.append({
                "id": row["chat_session_id"],
                "title": (row["title"] or "New chat")[:128],
                "touchpoint_id": row["touchpoint_id"],
                "pinned": metadata.get("pinned") is True,
                "group": metadata.get("group"),
                "renamed": metadata.get("renamed") is True,
                "created_at": row["created_at"].isoformat(),
                "updated_at": row["updated_at"].isoformat(),
            })
        return sessions

    async def update_chat_session(
        self,
        user_id: str,
        chat_session_id: str,
        *,
        tenant_id: str = "default",
        title: str | None = None,
        pinned: bool | None = None,
        group: str | None = None,
        clear_group: bool = False,
    ) -> dict | None:
        """Update visitor-owned presentation metadata for one chat session."""
        metadata_patch: dict[str, object] = {}
        if pinned is not None:
            metadata_patch["pinned"] = pinned
        if group is not None:
            metadata_patch["group"] = group
        if title is not None:
            metadata_patch["renamed"] = True

        async with get_async_pg_conn(tenant_id) as conn:
            row = await conn.fetchrow(
                """
                UPDATE chat_sessions
                SET title = COALESCE($4, title),
                    metadata = CASE
                        WHEN $6
                            THEN (metadata || $5::jsonb) - 'group'
                        ELSE metadata || $5::jsonb
                    END
                WHERE tenant_id = $1 AND user_id = $2
                  AND chat_session_id = $3 AND status = 'active'
                RETURNING chat_session_id, touchpoint_id, title, metadata,
                          created_at, updated_at
                """,
                tenant_id,
                user_id,
                chat_session_id,
                title,
                json.dumps(metadata_patch),
                clear_group,
            )
        if not row:
            return None
        metadata = row["metadata"] or {}
        if isinstance(metadata, str):
            metadata = json.loads(metadata)
        return {
            "id": row["chat_session_id"],
            "title": (row["title"] or "New chat")[:128],
            "touchpoint_id": row["touchpoint_id"],
            "pinned": metadata.get("pinned") is True,
            "group": metadata.get("group"),
            "renamed": metadata.get("renamed") is True,
            "created_at": row["created_at"].isoformat(),
            "updated_at": row["updated_at"].isoformat(),
        }

    async def archive_chat_session(
        self,
        user_id: str,
        chat_session_id: str,
        *,
        tenant_id: str = "default",
    ) -> bool:
        """Archive one visitor's session while retaining its transcript."""
        async with get_async_pg_conn(tenant_id) as conn:
            row = await conn.fetchrow(
                """
                UPDATE chat_sessions
                SET status = 'archived', updated_at = NOW()
                WHERE tenant_id = $1 AND user_id = $2
                  AND chat_session_id = $3 AND status = 'active'
                RETURNING chat_session_id
                """,
                tenant_id,
                user_id,
                chat_session_id,
            )
        return row is not None

    async def get_chat_session_messages(
        self,
        user_id: str,
        chat_session_id: str,
        tenant_id: str = "default",
        limit: int = 200,
    ) -> list[dict]:
        """Return one visitor's session transcript in chronological order."""
        limit = max(1, min(500, int(limit)))
        async with get_async_pg_conn(tenant_id) as conn:
            rows = await conn.fetch(
                """
                SELECT role, message, touchpoint_id, created_at
                FROM chat_messages
                WHERE tenant_id = $1 AND user_id = $2 AND chat_session_id = $3
                  AND created_at >= NOW() - ($5 * INTERVAL '1 day')
                ORDER BY created_at DESC
                LIMIT $4
                """,
                tenant_id,
                user_id,
                chat_session_id,
                limit,
                CHAT_HISTORY_RETENTION_DAYS,
            )
        return [
            {
                "role": row["role"],
                "message": row["message"],
                "touchpoint_id": row["touchpoint_id"],
                "created_at": row["created_at"].isoformat(),
            }
            for row in reversed(rows)
        ]

    async def purge_expired_chat_history(
        self,
        *,
        tenant_id: str = "default",
        retention_days: int = CHAT_HISTORY_RETENTION_DAYS,
    ) -> dict[str, int]:
        """Delete expired chat data while preserving linked sales-lead records."""
        if retention_days < 1:
            raise ValueError("retention_days must be greater than zero")
        tenant_id = tenant_id.strip()
        if not tenant_id:
            raise ValueError("tenant_id must not be empty")

        async with get_async_pg_conn(tenant_id) as conn:
            async with conn.transaction():
                locked = await conn.fetchval(
                    """
                    SELECT pg_try_advisory_xact_lock(
                        hashtext($1::text)::bigint
                    )
                    """,
                    f"leobot:chat-retention:{tenant_id}",
                )
                if not locked:
                    return {
                        "messages": 0,
                        "contexts": 0,
                        "sessions": 0,
                        "sales_leads_unlinked": 0,
                        "skipped": 1,
                    }

                sales_leads_unlinked = await conn.fetchval(
                    """
                    WITH expired_sessions AS (
                        SELECT tenant_id, user_id, chat_session_id
                        FROM chat_sessions
                        WHERE tenant_id = $1
                          AND created_at < NOW() - ($2 * INTERVAL '1 day')
                          AND NOT EXISTS (
                              SELECT 1
                              FROM chat_messages AS cm
                              WHERE cm.tenant_id = chat_sessions.tenant_id
                                AND cm.user_id = chat_sessions.user_id
                                AND cm.chat_session_id =
                                    chat_sessions.chat_session_id
                                AND cm.created_at >= NOW()
                                    - ($2 * INTERVAL '1 day')
                          )
                          AND NOT EXISTS (
                              SELECT 1
                              FROM conversational_context AS cc
                              WHERE cc.tenant_id = chat_sessions.tenant_id
                                AND cc.user_id = chat_sessions.user_id
                                AND cc.chat_session_id =
                                    chat_sessions.chat_session_id
                                AND cc.updated_at >= NOW()
                                    - ($2 * INTERVAL '1 day')
                          )
                    ),
                    unlinked AS (
                        UPDATE sales_leads AS sl
                        SET visitor_id = NULL, chat_session_id = NULL
                        FROM expired_sessions AS expired
                        WHERE sl.tenant_id = expired.tenant_id
                          AND sl.visitor_id = expired.user_id
                          AND sl.chat_session_id = expired.chat_session_id
                        RETURNING sl.id
                    )
                    SELECT count(*)::int FROM unlinked
                    """,
                    tenant_id,
                    retention_days,
                )
                messages = await conn.fetchval(
                    """
                    WITH deleted AS (
                        DELETE FROM chat_messages
                        WHERE tenant_id = $1
                          AND created_at < NOW() - ($2 * INTERVAL '1 day')
                        RETURNING message_hash
                    )
                    SELECT count(*)::int FROM deleted
                    """,
                    tenant_id,
                    retention_days,
                )
                contexts = await conn.fetchval(
                    """
                    WITH deleted AS (
                        DELETE FROM conversational_context
                        WHERE tenant_id = $1
                          AND updated_at < NOW() - ($2 * INTERVAL '1 day')
                        RETURNING chat_session_id
                    )
                    SELECT count(*)::int FROM deleted
                    """,
                    tenant_id,
                    retention_days,
                )
                sessions = await conn.fetchval(
                    """
                    WITH expired_sessions AS (
                        SELECT tenant_id, user_id, chat_session_id
                        FROM chat_sessions
                        WHERE tenant_id = $1
                          AND created_at < NOW() - ($2 * INTERVAL '1 day')
                          AND NOT EXISTS (
                              SELECT 1
                              FROM chat_messages AS cm
                              WHERE cm.tenant_id = chat_sessions.tenant_id
                                AND cm.user_id = chat_sessions.user_id
                                AND cm.chat_session_id =
                                    chat_sessions.chat_session_id
                          )
                          AND NOT EXISTS (
                              SELECT 1
                              FROM conversational_context AS cc
                              WHERE cc.tenant_id = chat_sessions.tenant_id
                                AND cc.user_id = chat_sessions.user_id
                                AND cc.chat_session_id =
                                    chat_sessions.chat_session_id
                          )
                    ),
                    deleted AS (
                        DELETE FROM chat_sessions AS cs
                        USING expired_sessions AS expired
                        WHERE cs.tenant_id = expired.tenant_id
                          AND cs.user_id = expired.user_id
                          AND cs.chat_session_id = expired.chat_session_id
                        RETURNING cs.chat_session_id
                    )
                    SELECT count(*)::int FROM deleted
                    """,
                    tenant_id,
                    retention_days,
                )
        return {
            "messages": int(messages or 0),
            "contexts": int(contexts or 0),
            "sessions": int(sessions or 0),
            "sales_leads_unlinked": int(sales_leads_unlinked or 0),
            "skipped": 0,
        }

    async def save_context_summary(self, user_id: str,
                                   touchpoint_id: str | None,
                                   cdp_profile_id: str | None,
                                   summary: dict,
                                   tenant_id: str = "default",
                                   chat_session_id: str | None = None) -> bool:
        """Save or update a conversational context summary (with pgvector embedding)."""
        
        if touchpoint_id is None:
            touchpoint_id = "_"
        if chat_session_id is None:
            chat_session_id = self.derive_chat_session_id(
                tenant_id, user_id, touchpoint_id=touchpoint_id
            )
        else:
            chat_session_id = self.normalize_chat_session_id(chat_session_id)

        try:
            context_json = json.dumps(summary, ensure_ascii=False, default=str)
            loop = asyncio.get_event_loop()

            # Create embedding in background thread
            embedding_vector = await loop.run_in_executor(
                None,
                lambda: self.embedding_model.encode(
                    context_json, normalize_embeddings=True
                ).tolist()
            )
            if len(embedding_vector) != 768:
                raise RuntimeError(
                    f"Context embedding must have 768 dimensions, got {len(embedding_vector)}"
                )
            embedding_str = to_pgvector(embedding_vector)

            async with get_async_pg_conn(tenant_id) as conn:
                cdp_profile_id = await self._existing_cdp_profile_id(
                    conn, tenant_id, cdp_profile_id
                )

                intent_confidence = summary.get("intent_confidence", 0.0)
                try:
                    intent_confidence = float(intent_confidence)
                except (TypeError, ValueError):
                    intent_confidence = 0.0
                if not math.isfinite(intent_confidence):
                    intent_confidence = 0.0
                intent_confidence = min(1.0, max(0.0, intent_confidence))

                await conn.execute("""
                    INSERT INTO conversational_context (
                        user_id, touchpoint_id, cdp_profile_id, tenant_id,
                        context_data, embedding, intent_label, chat_session_id,
                        intent_confidence, updated_at
                    )
                    VALUES ($1, $2, $3, $4, $5, $6::vector,
                            COALESCE($7, ''), $8, COALESCE($9, 0.0), NOW())
                    ON CONFLICT (tenant_id, user_id, touchpoint_id, chat_session_id)
                    DO UPDATE SET
                        cdp_profile_id = EXCLUDED.cdp_profile_id,
                        context_data = EXCLUDED.context_data,
                        embedding = EXCLUDED.embedding,
                        intent_label = EXCLUDED.intent_label,
                        intent_confidence = EXCLUDED.intent_confidence,
                        updated_at = NOW();
                """,
                user_id,
                touchpoint_id,
                cdp_profile_id,
                tenant_id,
                context_json,
                embedding_str,
                summary.get("intent_label"),
                chat_session_id,
                intent_confidence,
                )

            logger.info(f"💾 Context summary saved for user={user_id}, touchpoint={touchpoint_id}")
            return True

        except Exception:
            logger.exception(
                "Failed to save context summary for user=%s, touchpoint=%s, tenant=%s",
                user_id,
                touchpoint_id,
                tenant_id,
            )
            return False

    @staticmethod
    async def _existing_cdp_profile_id(
        conn, tenant_id: str, cdp_profile_id: str | None
    ) -> str | None:
        if not cdp_profile_id:
            return None
        profile_exists = await conn.fetchval(
            """
            SELECT EXISTS (
                SELECT 1 FROM customer_profile
                WHERE tenant_id = $1 AND cdp_profile_id = $2
            );
            """,
            tenant_id,
            cdp_profile_id,
        )
        return cdp_profile_id if profile_exists else None


async def run_chat_history_retention_loop(
    *,
    tenant_id: str,
    retention_days: int,
    interval_hours: int,
) -> None:
    """Run retention cleanup immediately, then daily until application shutdown."""
    manager = ChatDBManager(None)
    interval_seconds = interval_hours * 60 * 60
    while True:
        try:
            result = await manager.purge_expired_chat_history(
                tenant_id=tenant_id,
                retention_days=retention_days,
            )
            if not result["skipped"]:
                logger.info(
                    "Chat history retention cleanup completed for tenant %s: %s",
                    tenant_id,
                    result,
                )
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception(
                "Chat history retention cleanup failed for tenant %s",
                tenant_id,
            )
        await asyncio.sleep(interval_seconds)
