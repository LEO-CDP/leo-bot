from __future__ import annotations

import json
import re
from functools import lru_cache
from importlib.resources import files
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator


class EntitySqlQueryDefinition(BaseModel):
    model_config = ConfigDict(extra="forbid")

    keywords: list[str] = Field(min_length=1)
    title: str = Field(min_length=1)
    sql: str = Field(min_length=1)
    safe_columns: list[str] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_definition(self):
        normalized_keywords = [item.strip().casefold() for item in self.keywords]
        if any(not item for item in normalized_keywords):
            raise ValueError("SQL query keywords cannot be empty.")
        if len(self.safe_columns) != len(set(self.safe_columns)):
            raise ValueError("SQL query safe columns must be unique.")
        if len(normalized_keywords) != len(set(normalized_keywords)):
            raise ValueError("SQL query keywords must be unique.")
        if ":tenant_id" not in self.sql:
            raise ValueError("Every SQL query must be tenant scoped with :tenant_id.")
        if ";" in self.sql.rstrip().removesuffix(";"):
            raise ValueError("SQL query definitions must contain one statement.")
        statement = self.sql.strip().removesuffix(";").lstrip()
        if not re.match(r"(?is)^(?:SELECT|WITH)\b", statement):
            raise ValueError(
                "SQL query definitions must start with SELECT or WITH."
            )
        if re.search(
            r"(?is)\b(?:INSERT|UPDATE|DELETE|MERGE|ALTER|DROP|TRUNCATE|"
            r"CREATE|GRANT|REVOKE|CALL|COPY)\b",
            statement,
        ):
            raise ValueError("SQL query definitions cannot contain mutations.")
        return self


class EntitySqlQueryDocument(BaseModel):
    model_config = ConfigDict(extra="forbid")

    version: int = Field(ge=1)
    max_reports: int = Field(ge=1, le=50)
    sensitive_fields: list[str] = Field(min_length=1)
    entity_defaults: dict[str, str]
    query_entities: dict[str, str]
    queries: dict[str, EntitySqlQueryDefinition]

    @model_validator(mode="after")
    def validate_catalog(self):
        query_names = set(self.queries)
        if len(self.sensitive_fields) != len(set(self.sensitive_fields)):
            raise ValueError("Sensitive field names must be unique.")
        if set(self.entity_defaults.values()) - query_names:
            raise ValueError("An entity default references an unknown SQL query.")
        if set(self.query_entities) != query_names:
            missing = query_names - set(self.query_entities)
            extra = set(self.query_entities) - query_names
            raise ValueError(
                f"Query/entity mappings must cover all queries; "
                f"missing={sorted(missing)}, extra={sorted(extra)}."
            )
        for entity, query_name in self.entity_defaults.items():
            if self.query_entities[query_name] != entity:
                raise ValueError(
                    f"Default query {query_name} must belong to entity {entity}."
                )
        unknown_entities = set(self.query_entities.values()) - set(
            self.entity_defaults
        )
        if unknown_entities:
            raise ValueError(
                f"Query mapping references entities without defaults: "
                f"{sorted(unknown_entities)}."
            )
        sensitive = set(self.sensitive_fields)
        for name, query in self.queries.items():
            exposed = sensitive.intersection(query.safe_columns)
            if exposed:
                raise ValueError(
                    f"SQL query {name} exposes sensitive columns: "
                    f"{sorted(exposed)}."
                )
        return self


DATA_PATH = files("leoai.enterprise.data").joinpath("entity_sql_queries.json")


@lru_cache(maxsize=1)
def load_entity_sql_query_data() -> EntitySqlQueryDocument:
    try:
        raw: Any = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise RuntimeError(
            f"Entity SQL query data is missing: {DATA_PATH}"
        ) from exc
    except json.JSONDecodeError as exc:
        raise RuntimeError(
            f"Entity SQL query data is invalid JSON: {DATA_PATH}"
        ) from exc
    return EntitySqlQueryDocument.model_validate(raw)


ENTITY_SQL_QUERY_DATA = load_entity_sql_query_data()
