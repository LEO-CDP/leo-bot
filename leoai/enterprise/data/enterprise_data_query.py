"""Deterministic, aggregate-only analytics queries for enterprise chat."""

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Mapping, Sequence

from sqlalchemy import text
from sqlalchemy.sql.elements import TextClause

from leoai.enterprise.data.entity_sql_queries import ENTITY_SQL_QUERY_DATA


@dataclass(frozen=True)
class EnterpriseAnalyticsQuery:
    data_entity: str
    title: str
    statement: TextClause
    safe_columns: tuple[str, ...]


@dataclass(frozen=True)
class EnterpriseDataEntityQuery:
    keywords: tuple[str, ...]
    title: str
    sql: str
    safe_columns: tuple[str, ...]


class EnterpriseDataQuery:
    """Compile approved analytics questions without accepting generated SQL."""

    MAX_REPORTS = ENTITY_SQL_QUERY_DATA.max_reports
    SENSITIVE_FIELDS = frozenset(ENTITY_SQL_QUERY_DATA.sensitive_fields)
    ENTITY_DEFAULTS = MappingProxyType(dict(ENTITY_SQL_QUERY_DATA.entity_defaults))
    QUERY_ENTITIES = MappingProxyType(dict(ENTITY_SQL_QUERY_DATA.query_entities))
    ENTITY_QUERIES: Mapping[str, EnterpriseDataEntityQuery] = MappingProxyType({
        name: EnterpriseDataEntityQuery(
            keywords=tuple(definition.keywords),
            title=definition.title,
            sql=definition.sql,
            safe_columns=tuple(definition.safe_columns),
        )
        for name, definition in ENTITY_SQL_QUERY_DATA.queries.items()
    })

    @classmethod
    def compile(
        cls,
        question: str,
        data_entities: Sequence[str],
        query_keys: Sequence[str] = (),
    ) -> tuple[EnterpriseAnalyticsQuery, ...]:
        allowed = []
        unknown = sorted(set(data_entities) - set(cls.ENTITY_DEFAULTS))
        if unknown:
            raise ValueError(
                f"Unsupported enterprise analytics entities: {unknown}."
            )
        normalized = " ".join(question.casefold().split())
        if query_keys:
            unknown_queries = sorted(set(query_keys) - set(cls.ENTITY_QUERIES))
            if unknown_queries:
                raise ValueError(
                    f"Unsupported enterprise analytics queries: {unknown_queries}."
                )
            plans = []
            for query_key in dict.fromkeys(query_keys):
                definition = cls.ENTITY_QUERIES[query_key]
                entity = cls.QUERY_ENTITIES[query_key]
                if entity not in data_entities:
                    raise ValueError(
                        f"Analytics query {query_key} is not allowed for "
                        f"entities {list(data_entities)}."
                    )
                plans.append(EnterpriseAnalyticsQuery(
                    data_entity=entity,
                    title=definition.title,
                    statement=text(definition.sql),
                    safe_columns=definition.safe_columns,
                ))
            return tuple(plans[:cls.MAX_REPORTS])

        ranked = []
        for index, entity in enumerate(dict.fromkeys(data_entities)):
            definition = cls.ENTITY_QUERIES[cls.ENTITY_DEFAULTS[entity]]
            score = sum(
                normalized.count(keyword.casefold())
                for keyword in definition.keywords
            )
            ranked.append((score, -index, entity, definition))
        matched = [
            (entity, definition)
            for score, _, entity, definition in sorted(ranked, reverse=True)
            if score > 0
        ]
        if not matched:
            matched = [(entity, definition) for entity, definition in (
                (item[2], item[3]) for item in ranked
            )]
        for entity, definition in matched[:cls.MAX_REPORTS]:
            allowed.append(EnterpriseAnalyticsQuery(
                data_entity=entity,
                title=definition.title,
                statement=text(definition.sql),
                safe_columns=definition.safe_columns,
            ))
        return tuple(allowed)

    @classmethod
    def sanitize_rows(
        cls,
        query: EnterpriseAnalyticsQuery,
        rows: Sequence[Mapping[str, Any]],
    ) -> list[dict[str, Any]]:
        allowed = set(query.safe_columns)
        if allowed & cls.SENSITIVE_FIELDS:
            raise ValueError(
                f"Analytics query for {query.data_entity} exposes sensitive data."
            )
        sanitized: list[dict[str, Any]] = []
        for row in rows:
            sanitized.append({
                column: row[column]
                for column in query.safe_columns
                if column in row and column not in cls.SENSITIVE_FIELDS
            })
        return sanitized