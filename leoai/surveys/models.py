from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import AliasChoices, BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Integer,
    MetaData,
    String,
    Table,
    Text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID as PGUUID


survey_metadata = MetaData()

customer_surveys = Table(
    "customer_surveys",
    survey_metadata,
    Column("id", PGUUID(as_uuid=True), primary_key=True),
    Column("tenant_id", String(50), nullable=False),
    Column("code", String(120), nullable=False),
    Column("name", String(255), nullable=False),
    Column("description", Text),
    Column("survey_type", String(50), nullable=False),
    Column("public_slug", String(120)),
    Column("qr_enabled", Boolean, nullable=False),
    Column("qr_label", String(255)),
    Column("status", String(30), nullable=False),
    Column("current_version", Integer, nullable=False),
    Column("draft_version_id", PGUUID(as_uuid=True)),
    Column("created_by", String(255)),
    Column("updated_by", String(255)),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("updated_at", DateTime(timezone=True), nullable=False),
)

customer_survey_versions = Table(
    "customer_survey_versions",
    survey_metadata,
    Column("id", PGUUID(as_uuid=True), primary_key=True),
    Column("tenant_id", String(50), nullable=False),
    Column("survey_id", PGUUID(as_uuid=True), nullable=False),
    Column("version", Integer, nullable=False),
    Column("status", String(30), nullable=False),
    Column("markdown_content", Text, nullable=False),
    Column("schema_json", JSONB, nullable=False),
    Column("published_at", DateTime(timezone=True)),
    Column("created_by", String(255)),
    Column("created_at", DateTime(timezone=True), nullable=False),
)

customer_survey_responses = Table(
    "customer_survey_responses",
    survey_metadata,
    Column("id", PGUUID(as_uuid=True), primary_key=True),
    Column("tenant_id", String(50), nullable=False),
    Column("survey_id", PGUUID(as_uuid=True), nullable=False),
    Column("survey_version_id", PGUUID(as_uuid=True), nullable=False),
    Column("response_code", String(100), nullable=False),
    Column("customer_profile_id", String(50)),
    Column("respondent_name", String(255)),
    Column("respondent_email", String(255)),
    Column("respondent_phone", String(100)),
    Column("answers_jsonb", JSONB, nullable=False),
    Column("status", String(30), nullable=False),
    Column("started_at", DateTime(timezone=True), nullable=False),
    Column("submitted_at", DateTime(timezone=True)),
    Column("source", String(50)),
    Column("metadata_jsonb", JSONB, nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("updated_at", DateTime(timezone=True), nullable=False),
)


SurveyType = Literal["assessment", "business", "customer", "feedback", "research"]
SurveyStatus = Literal["draft", "published", "archived"]
ResponseStatus = Literal["in_progress", "submitted", "abandoned"]


class SurveyQuestion(BaseModel):
    id: str
    label: str
    type: Literal[
        "text",
        "email",
        "tel",
        "number",
        "textarea",
        "radio",
        "checkbox",
        "select",
    ]
    required: bool = False
    placeholder: str = ""
    help_text: str = ""
    options: list[str] = Field(default_factory=list)
    maps_to: Literal[
        "respondent_name",
        "respondent_email",
        "respondent_phone",
        "company_name",
    ] | None = None
    validation: dict[str, Any] = Field(default_factory=dict)


class SurveySection(BaseModel):
    id: str
    title: str
    questions: list[SurveyQuestion]


class SurveySchema(BaseModel):
    title: str
    description: str = ""
    sections: list[SurveySection]


class SurveyCreateRequest(BaseModel):
    code: str = Field(min_length=2, max_length=120)
    name: str = Field(min_length=2, max_length=255)
    description: str | None = Field(default=None, max_length=2000)
    survey_type: SurveyType = "assessment"
    public_slug: str | None = Field(default=None, min_length=2, max_length=120)
    qr_enabled: bool = True
    qr_label: str | None = Field(default=None, max_length=255)
    markdown_content: str

    @field_validator("code")
    @classmethod
    def normalize_code(cls, value: str) -> str:
        code = value.strip().lower()
        if not all(character.isalnum() or character in "-_" for character in code):
            raise ValueError("Code may contain only letters, numbers, '_' and '-'.")
        return code

    @field_validator("public_slug")
    @classmethod
    def normalize_public_slug(cls, value: str | None) -> str | None:
        if value is None:
            return None
        slug = value.strip().lower()
        if not slug or not all(character.isalnum() or character in "-_" for character in slug):
            raise ValueError("Public slug may contain only letters, numbers, '_' and '-'.")
        return slug


class SurveyUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=255)
    description: str | None = Field(default=None, max_length=2000)
    survey_type: SurveyType | None = None
    public_slug: str | None = Field(default=None, min_length=2, max_length=120)
    qr_enabled: bool | None = None
    qr_label: str | None = Field(default=None, max_length=255)
    markdown_content: str | None = None

    @field_validator("public_slug")
    @classmethod
    def normalize_public_slug(cls, value: str | None) -> str | None:
        if value is None:
            return None
        slug = value.strip().lower()
        if not slug or not all(character.isalnum() or character in "-_" for character in slug):
            raise ValueError("Public slug may contain only letters, numbers, '_' and '-'.")
        return slug


class SurveyMarkdownRequest(BaseModel):
    markdown_content: str = Field(
        validation_alias=AliasChoices(
            "markdown_content",
            "markdown",
            "content",
        ),
        min_length=1,
        max_length=500_000,
    )


class SurveySessionRequest(BaseModel):
    source: str | None = Field(default=None, max_length=50)
    respondent_name: str | None = Field(default=None, max_length=255)
    respondent_email: str | None = Field(default=None, max_length=255)
    metadata: dict[str, Any] = Field(default_factory=dict)


class SurveySubmissionRequest(BaseModel):
    answers: dict[str, Any] = Field(default_factory=dict)
    source: str | None = Field(default=None, max_length=50)


class SurveyListItem(BaseModel):
    id: UUID
    code: str
    name: str
    description: str | None
    survey_type: str
    public_slug: str | None = None
    qr_enabled: bool = True
    qr_label: str | None = None
    status: str
    current_version: int
    has_draft: bool
    response_count: int
    submitted_count: int
    completion_rate: float | None
    updated_at: datetime
    created_at: datetime


class SurveyListResponse(BaseModel):
    items: list[SurveyListItem]
    total: int
    page: int
    page_size: int
    has_next: bool


class SurveyDetail(BaseModel):
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    id: UUID
    tenant_id: str
    code: str
    name: str
    description: str | None
    survey_type: str
    public_slug: str | None = None
    qr_enabled: bool = True
    qr_label: str | None = None
    status: str
    current_version: int
    draft_version_id: UUID | None
    draft_version: int | None = None
    markdown_content: str
    parsed_schema: dict[str, Any] = Field(alias="schema_json")
    created_by: str | None
    updated_by: str | None
    created_at: datetime
    updated_at: datetime
    versions: list[dict[str, Any]] = Field(default_factory=list)


class PublicSurvey(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: UUID
    code: str
    name: str
    description: str | None
    survey_type: str
    public_slug: str | None = None
    qr_enabled: bool = True
    qr_label: str | None = None
    version: int
    survey_schema: SurveySchema = Field(alias="schema")


class SurveySessionResponse(BaseModel):
    session_id: UUID
    response_code: str
    survey_id: UUID
    version: int
    started_at: datetime


class SurveySubmissionResponse(BaseModel):
    response_id: UUID
    response_code: str
    status: Literal["submitted"] = "submitted"
    submitted_at: datetime
    message: str = "Survey submitted successfully."


class SurveyResponseItem(BaseModel):
    id: UUID
    response_code: str
    survey_id: UUID
    survey_version: int
    respondent_name: str | None
    respondent_email: str | None
    status: str
    started_at: datetime
    submitted_at: datetime | None
    duration_seconds: int | None


class SurveyResponsesPage(BaseModel):
    items: list[SurveyResponseItem]
    total: int
    page: int
    page_size: int
    has_next: bool


class SurveyReport(BaseModel):
    survey_id: UUID
    survey_code: str
    survey_name: str
    total_sessions: int
    submitted_responses: int
    in_progress_responses: int
    abandoned_responses: int
    completion_rate: float | None
    average_completion_seconds: float | None
    period_start: datetime | None = None
    period_end: datetime | None = None
