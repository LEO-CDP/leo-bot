from __future__ import annotations

import json
from functools import lru_cache
from importlib.resources import files
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator

class EnterpriseAgentDefinition(BaseModel):
    model_config = ConfigDict(extra="forbid")

    resources: list[str]
    view: str = Field(min_length=1)
    keywords: list[str] = Field(min_length=1)
    instructions: str = Field(min_length=1)

    @model_validator(mode="after")
    def validate_keywords(self):
        normalized = [item.strip().casefold() for item in self.keywords]
        if any(not item for item in normalized):
            raise ValueError("Enterprise agent keywords cannot be empty.")
        if len(normalized) != len(set(normalized)):
            raise ValueError("Enterprise agent keywords must be unique.")
        if len(self.resources) != len(set(self.resources)):
            raise ValueError("Enterprise agent resources must be unique.")
        return self


class EnterpriseChatDocument(BaseModel):
    model_config = ConfigDict(extra="forbid")

    version: int = Field(ge=1)
    system_instruction: str = Field(min_length=1)
    document_instruction: str = Field(min_length=1)
    agents: dict[str, EnterpriseAgentDefinition] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_agents(self):
        valid_views = {
            "overview", "enterprise-chat", "executive-brief",
            "investment-pipeline", "project-performance", "legal-entities",
            "projects", "units", "opportunities", "metrics", "knowledge-sources",
            "customer-profiles", "surveys", "work-runs", "audit-events",
            "user-management",
        }
        for name, agent in self.agents.items():
            if agent.view not in valid_views:
                raise ValueError(
                    f"Enterprise agent {name} references unknown view {agent.view}."
                )
            if not name.strip():
                raise ValueError("Enterprise agent names cannot be empty.")
        valid_resources = {
            "legal-entities", "projects", "units", "opportunities", "metrics",
        }
        for name, agent in self.agents.items():
            unknown = set(agent.resources) - valid_resources
            if unknown:
                raise ValueError(
                    f"Enterprise agent {name} references unknown resources: "
                    f"{sorted(unknown)}."
                )
        return self


DATA_PATH = files("leoai.agent_base_data").joinpath("enterprise_chat.json")


@lru_cache(maxsize=1)
def load_enterprise_chat_data() -> EnterpriseChatDocument:
    try:
        raw: Any = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise RuntimeError(
            f"Enterprise chat data is missing: {DATA_PATH}"
        ) from exc
    except json.JSONDecodeError as exc:
        raise RuntimeError(
            f"Enterprise chat data is invalid JSON: {DATA_PATH}"
        ) from exc
    return EnterpriseChatDocument.model_validate(raw)


ENTERPRISE_CHAT_DATA = load_enterprise_chat_data()
ENTERPRISE_CHAT_SYSTEM_INSTRUCTION = ENTERPRISE_CHAT_DATA.system_instruction
ENTERPRISE_DOCUMENT_CHAT_INSTRUCTION = ENTERPRISE_CHAT_DATA.document_instruction
ENTERPRISE_AGENT_CONFIG: dict[str, dict[str, Any]] = {
    name: {
        "resources": tuple(agent.resources),
        "view": agent.view,
        "keywords": tuple(agent.keywords),
        "instructions": agent.instructions,
    }
    for name, agent in ENTERPRISE_CHAT_DATA.agents.items()
}
