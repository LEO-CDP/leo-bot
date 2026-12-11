from __future__ import annotations

import json
from functools import lru_cache
from importlib.resources import files
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator

from leoai.enterprise.data.entity_sql_queries import ENTITY_SQL_QUERY_DATA


class ExecutiveQuestion(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1, max_length=100)
    text: str = Field(min_length=1)
    text_vi: str = Field(min_length=1)
    analytics: list[str] = Field(min_length=1)


class ExecutiveQuestionGroup(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1, max_length=100)
    domain: str = Field(min_length=1, max_length=100)
    title: str = Field(min_length=1)
    title_vi: str = Field(min_length=1)
    icon: str = Field(min_length=1)
    scope: str = Field(min_length=1)
    questions: list[ExecutiveQuestion] = Field(min_length=1)


class ExecutiveQuestionDocument(BaseModel):
    model_config = ConfigDict(extra="forbid")

    version: int = Field(ge=1)
    role_priorities: dict[str, list[str]] = Field(min_length=1)
    groups: list[ExecutiveQuestionGroup] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_references(self):
        group_ids = [group.id for group in self.groups]
        domains = [group.domain for group in self.groups]
        question_ids = [
            question.id
            for group in self.groups
            for question in group.questions
        ]
        if len(group_ids) != len(set(group_ids)):
            raise ValueError("Executive question group IDs must be unique.")
        if len(domains) != len(set(domains)):
            raise ValueError("Executive question domains must be unique.")
        if len(question_ids) != len(set(question_ids)):
            raise ValueError("Executive question IDs must be unique.")
        known_analytics = set(ENTITY_SQL_QUERY_DATA.queries)
        for group in self.groups:
            for question in group.questions:
                unknown = set(question.analytics) - known_analytics
                if unknown:
                    raise ValueError(
                        f"Executive question {question.id} references unknown "
                        f"analytics: {sorted(unknown)}."
                    )
        known_domains = set(domains)
        for role, priority in self.role_priorities.items():
            if len(priority) != len(set(priority)):
                raise ValueError(
                    f"Executive question priorities for {role} must be unique."
                )
            unknown = set(priority) - known_domains
            if unknown:
                raise ValueError(
                    f"Executive question priorities for {role} contain "
                    f"unknown domains: {sorted(unknown)}."
                )
        return self


DATA_PATH = files("leoai.enterprise.data").joinpath("executive_questions.json")


@lru_cache(maxsize=1)
def load_executive_question_data() -> ExecutiveQuestionDocument:
    try:
        raw: Any = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise RuntimeError(
            f"Executive question data is missing: {DATA_PATH}"
        ) from exc
    except json.JSONDecodeError as exc:
        raise RuntimeError(
            f"Executive question data is invalid JSON: {DATA_PATH}"
        ) from exc
    return ExecutiveQuestionDocument.model_validate(raw)


def executive_question_catalog() -> tuple[dict[str, Any], ...]:
    document = load_executive_question_data()
    return tuple(
        {
            **group.model_dump(exclude={"questions"}),
            "questions": tuple(
                (question.id, question.text, question.text_vi)
                for question in group.questions
            ),
        }
        for group in document.groups
    )


def executive_question_role_priorities() -> dict[str, tuple[str, ...]]:
    return {
        role: tuple(priority)
        for role, priority in load_executive_question_data().role_priorities.items()
    }


def executive_question_analytics() -> dict[str, tuple[str, ...]]:
    return {
        question.id: tuple(question.analytics)
        for group in load_executive_question_data().groups
        for question in group.questions
    }


EXECUTIVE_QUESTION_CATALOG = executive_question_catalog()
EXECUTIVE_ROLE_QUESTION_PRIORITIES = executive_question_role_priorities()
EXECUTIVE_QUESTION_ANALYTICS = executive_question_analytics()
