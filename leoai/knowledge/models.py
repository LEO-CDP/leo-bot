
from pydantic import BaseModel, ConfigDict, Field, HttpUrl, constr, model_validator
from enum import Enum
import re

from typing import Any, Dict, List, Optional
from uuid import UUID
from datetime import datetime, timezone
from uuid6 import uuid7

# ---------------------------------------------------------------------
# Enum Models
# ---------------------------------------------------------------------
class KnowledgeSourceType(str, Enum):
    # Textual & Document Sources
    BOOK_SUMMARY = "book_summary"               # extracted or summarized from books
    EBOOK = "ebook"                             # complete electronic books
    REPORT_ANALYTICS = "report_analytics"       # business or market reports
    UPLOADED_DOCUMENT = "uploaded_document"     # user-uploaded PDFs, Word docs, etc.
    WEB_PAGE = "web_page"                       # scraped website content
    RESEARCH_PAPER = "research_paper"           # scientific or academic publication
    KNOWLEDGE_BASE_ARTICLE = "knowledge_base_article"  # internal or external wiki, FAQ, SOP
    TEXTBOOK = "textbook"                       # textbooks and training manuals
    WHITE_PAPER = "white_paper"                 # strategic or technical papers
    NEWS_ARTICLE = "news_article"               # news and editorial articles
    MANUAL = "manual"                           # product and operating manuals
    FAQ = "faq"                                 # frequently asked questions
    POLICY_DOCUMENT = "policy_document"         # policies and procedures
    COURSE_LECTURE = "course_lecture"           # course lessons and lecture materials
    PRESENTATION_SLIDES = "presentation_slides" # slide decks and presentation materials
    PROPERTY_LISTING = "property_listing"       # individual property or unit listings
    PROJECT_BROCHURE = "project_brochure"       # real-estate project sales brochures
    FLOOR_PLAN = "floor_plan"                   # unit, building, or master-plan layouts
    PROPERTY_VALUATION = "property_valuation"   # valuation reports and appraisals
    MARKET_ANALYSIS = "market_analysis"         # real-estate market and feasibility studies
    SALES_CONTRACT = "sales_contract"           # purchase and sales contracts
    LEASE_AGREEMENT = "lease_agreement"         # leases and tenancy agreements
    ZONING_APPROVAL = "zoning_approval"         # zoning, planning, and land-use approvals
    CONSTRUCTION_SPEC = "construction_spec"     # specifications and construction documents
    HANDOVER_DOCUMENT = "handover_document"     # handover, snagging, and completion records
    HOTEL_PROPERTY_PROFILE = "hotel_property_profile"  # hotel and resort property profiles
    ROOM_INVENTORY = "room_inventory"           # room types, rates, and availability catalogs
    TRAVEL_ITINERARY = "travel_itinerary"       # trip plans and day-by-day itineraries
    TOUR_PACKAGE = "tour_package"               # tour offers and package inclusions
    RESERVATION_POLICY = "reservation_policy"   # booking, cancellation, and refund terms
    GUEST_REVIEW = "guest_review"               # guest feedback and travel reviews
    HOSPITALITY_SOP = "hospitality_sop"         # hotel operations and service procedures
    DESTINATION_GUIDE = "destination_guide"     # destination and attraction guides
    HOMESTAY_GUESTHOUSE_PROFILE = "homestay_guesthouse_profile"  # homestay and guesthouse profiles
    RESTAURANT_PROFILE = "restaurant_profile"   # restaurant and dining profiles
    CAFE_BAR_PROFILE = "cafe_bar_profile"       # cafe, bar, and beverage profiles
    BANQUET_SERVICE = "banquet_service"         # event dining and banquet services
    TRAVEL_AGENCY_PROFILE = "travel_agency_profile"  # tour operator and travel agency profiles
    TRAVEL_TRANSPORT = "travel_transport"       # airport, transfer, bus, rail, and cruise transport
    AMUSEMENT_PARK_PROFILE = "amusement_park_profile"  # theme parks and entertainment venues
    SPA_WELLNESS_PROFILE = "spa_wellness_profile"  # spas and wellness centers
    CRUISE_PROFILE = "cruise_profile"           # cruise ship and river cruise profiles
    EVENT_SERVICE = "event_service"             # conferences, weddings, and event services
    COURSE_SYLLABUS = "course_syllabus"         # course outline and learning objectives
    LESSON_PLAN = "lesson_plan"                 # teaching plan and classroom activities
    LECTURE_NOTES = "lecture_notes"             # course and seminar notes
    EXAM_PAPER = "exam_paper"                   # exam, quiz, and assessment papers
    STUDENT_HANDBOOK = "student_handbook"       # student policies and campus guidance
    ADMISSIONS_GUIDE = "admissions_guide"       # admissions and enrollment guides
    CURRICULUM = "curriculum"                   # curriculum and program frameworks
    TRAINING_MATERIAL = "training_material"     # training manuals and learning modules

    # Data & Technical Sources
    DATASET = "dataset"                         # structured tabular data (CSV, JSON, SQL)
    CODE_REPOSITORY = "code_repository"         # source code or API docs
    API_DOCUMENTATION = "api_documentation"     # REST/GraphQL API reference or schema
    SYSTEM_LOG = "system_log"                   # application or infrastructure logs

    # Conversational & Social Sources
    CONVERSATION_LOG = "conversation_log"       # chatbot or customer support transcripts
    MEETING_TRANSCRIPT = "meeting_transcript"   # AI-generated meeting notes or Zoom calls
    SOCIAL_MEDIA_POST = "social_media_post"     # tweets, LinkedIn posts, or public threads

    # Media & Multimodal Sources
    IMAGE = "image"                             # diagrams, screenshots, and scanned images
    VIDEO_TRANSCRIPT = "video_transcript"       # text extracted from video
    AUDIO_TRANSCRIPT = "audio_transcript"       # text extracted from podcast or call
    OTHER = "other"                             # fallback for anything unclassified


class ProcessingStatus(str, Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    ACTIVE = "active"
    FAILED = "failed"
    ARCHIVED = "archived"


class KnowledgeVisibilityScope(str, Enum):
    INTERNAL = "internal"
    PARTNER = "partner"
    PUBLIC = "public"


class KnowledgeApprovalStatus(str, Enum):
    DRAFT = "draft"
    PENDING_REVIEW = "pending_review"
    APPROVED = "approved"
    REJECTED = "rejected"
    EXPIRED = "expired"
    WITHDRAWN = "withdrawn"


# ---------------------------------------------------------------------
# Pydantic Table Models
# ---------------------------------------------------------------------
class KnowledgeSource(BaseModel):
    id: UUID = Field(default_factory=uuid7)
    user_id: constr(strip_whitespace=True, min_length=1) # type: ignore
    tenant_id: constr(strip_whitespace=True, min_length=1) # type: ignore
    source_type: KnowledgeSourceType = Field(default=KnowledgeSourceType.OTHER)
    name: str
    code_name: Optional[str] = "DOCUMENT"
    uri: Optional[str] = None
    public_slug: Optional[str] = None
    qr_enabled: bool = True
    qr_label: Optional[str] = None
    status: ProcessingStatus = Field(default=ProcessingStatus.PENDING)
    visibility_scope: KnowledgeVisibilityScope = Field(
        default=KnowledgeVisibilityScope.INTERNAL
    )
    approval_status: KnowledgeApprovalStatus = Field(
        default=KnowledgeApprovalStatus.DRAFT
    )
    owner_unit: Optional[str] = None
    content_version: int = Field(default=1, gt=0)
    chunk_count: int = Field(default=0, ge=0)
    logical_source_id: Optional[UUID] = None
    supersedes_source_id: Optional[UUID] = None
    is_current: bool = True
    effective_from: Optional[datetime] = None
    effective_until: Optional[datetime] = None
    approved_by: Optional[str] = None
    approved_at: Optional[datetime] = None
    source_record_id: Optional[str] = None
    legal_entity_code: Optional[str] = None
    project_id: Optional[UUID] = None
    opportunity_id: Optional[UUID] = None
    checksum_sha256: Optional[str] = Field(
        default=None, pattern=r"^[0-9a-fA-F]{64}$"
    )
    metadata: Optional[Dict[str, Any]] = None
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc))

    model_config = ConfigDict(from_attributes=True, use_enum_values=True)

    @model_validator(mode="after")
    def validate_approval_and_effectivity(self):
        if self.logical_source_id is None:
            self.logical_source_id = self.id
        if (
            self.effective_from is not None
            and self.effective_until is not None
            and self.effective_until <= self.effective_from
        ):
            raise ValueError("effective_until must be later than effective_from.")
        if self.approval_status == KnowledgeApprovalStatus.APPROVED:
            if not self.approved_by or self.approved_at is None:
                raise ValueError(
                    "Approved knowledge requires approved_by and approved_at."
                )
        return self


class KnowledgeChunk(BaseModel):
    id: UUID = Field(default_factory=uuid7)
    tenant_id: constr(strip_whitespace=True, min_length=1) # type: ignore
    source_id: UUID
    content: str
    embedding: List[float]
    chunk_sequence: Optional[int] = None
    retrievable: bool = False
    metadata: Optional[Dict[str, Any]] = None
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc))

    model_config = ConfigDict(from_attributes=True)


# ---------------------------------------------------------------------
# Utilities
# ---------------------------------------------------------------------
DEFAULT_MAX_TOKENS = 200 
DEFAULT_OVERLAP_TOKENS = 40

def token_count(text: str) -> int:
    """Return a lightweight whitespace-token estimate for text chunk sizing."""
    return len(text.split())


def smart_split(text: str, source_type: KnowledgeSourceType) -> List[str]:
    """
    Split text based on the structure of the source type.
    Each type uses natural delimiters or semantic cues.
    """
    if not text:
        return []

    if source_type in {
        KnowledgeSourceType.BOOK_SUMMARY,
        KnowledgeSourceType.EBOOK,
        KnowledgeSourceType.REPORT_ANALYTICS,
        KnowledgeSourceType.RESEARCH_PAPER,
        KnowledgeSourceType.KNOWLEDGE_BASE_ARTICLE,
        KnowledgeSourceType.WEB_PAGE,
        KnowledgeSourceType.TEXTBOOK,
        KnowledgeSourceType.WHITE_PAPER,
        KnowledgeSourceType.NEWS_ARTICLE,
        KnowledgeSourceType.MANUAL,
        KnowledgeSourceType.FAQ,
        KnowledgeSourceType.POLICY_DOCUMENT,
        KnowledgeSourceType.COURSE_LECTURE,
        KnowledgeSourceType.PRESENTATION_SLIDES,
        KnowledgeSourceType.PROPERTY_LISTING,
        KnowledgeSourceType.PROJECT_BROCHURE,
        KnowledgeSourceType.FLOOR_PLAN,
        KnowledgeSourceType.PROPERTY_VALUATION,
        KnowledgeSourceType.MARKET_ANALYSIS,
        KnowledgeSourceType.SALES_CONTRACT,
        KnowledgeSourceType.LEASE_AGREEMENT,
        KnowledgeSourceType.ZONING_APPROVAL,
        KnowledgeSourceType.CONSTRUCTION_SPEC,
        KnowledgeSourceType.HANDOVER_DOCUMENT,
        KnowledgeSourceType.HOTEL_PROPERTY_PROFILE,
        KnowledgeSourceType.ROOM_INVENTORY,
        KnowledgeSourceType.TRAVEL_ITINERARY,
        KnowledgeSourceType.TOUR_PACKAGE,
        KnowledgeSourceType.RESERVATION_POLICY,
        KnowledgeSourceType.GUEST_REVIEW,
        KnowledgeSourceType.HOSPITALITY_SOP,
        KnowledgeSourceType.DESTINATION_GUIDE,
        KnowledgeSourceType.HOMESTAY_GUESTHOUSE_PROFILE,
        KnowledgeSourceType.RESTAURANT_PROFILE,
        KnowledgeSourceType.CAFE_BAR_PROFILE,
        KnowledgeSourceType.BANQUET_SERVICE,
        KnowledgeSourceType.TRAVEL_AGENCY_PROFILE,
        KnowledgeSourceType.TRAVEL_TRANSPORT,
        KnowledgeSourceType.AMUSEMENT_PARK_PROFILE,
        KnowledgeSourceType.SPA_WELLNESS_PROFILE,
        KnowledgeSourceType.CRUISE_PROFILE,
        KnowledgeSourceType.EVENT_SERVICE,
        KnowledgeSourceType.COURSE_SYLLABUS,
        KnowledgeSourceType.LESSON_PLAN,
        KnowledgeSourceType.LECTURE_NOTES,
        KnowledgeSourceType.EXAM_PAPER,
        KnowledgeSourceType.STUDENT_HANDBOOK,
        KnowledgeSourceType.ADMISSIONS_GUIDE,
        KnowledgeSourceType.CURRICULUM,
        KnowledgeSourceType.TRAINING_MATERIAL,
    }:
        # Split by paragraphs or Markdown headings
        return re.split(r"\n{2,}|(?=^#{1,6}\s)", text, flags=re.MULTILINE)

    elif source_type in {
        KnowledgeSourceType.CONVERSATION_LOG,
        KnowledgeSourceType.MEETING_TRANSCRIPT,
        KnowledgeSourceType.SOCIAL_MEDIA_POST,
    }:
        # Split by speaker turns, timestamps, or message markers
        return re.split(r"(?<=\n)(?:\[?\d{1,2}:\d{2}|\w+:|\s*-\s)", text)

    elif source_type in {
        KnowledgeSourceType.CODE_REPOSITORY,
        KnowledgeSourceType.API_DOCUMENTATION,
    }:
        # Split by function/class blocks, or sections like "### Endpoint"
        return re.split(r"(?=^def\s|^class\s|^###\s|^#\s)", text, flags=re.MULTILINE)

    elif source_type == KnowledgeSourceType.SYSTEM_LOG:
        # Split by log lines or timestamps
        return re.split(r"(?=\n\d{4}-\d{2}-\d{2}|\nINFO|\nWARN|\nERROR)", text)

    elif source_type == KnowledgeSourceType.DATASET:
        # Split by CSV-like or JSON array chunks
        return re.split(r"\n(?=\[|\{|\d+,)", text)

    else:
        # Fallback: generic paragraph-based split
        return text.split("\n\n")


def tokenized_chunk_text(
    text: str,
    source_type: KnowledgeSourceType = KnowledgeSourceType.OTHER,
    max_tokens: int = DEFAULT_MAX_TOKENS,
    overlap_tokens: int = DEFAULT_OVERLAP_TOKENS,
) -> List[str]:
    """
    Context-aware text chunker for all knowledge source types.

    Features:
    - Dynamically splits text based on KnowledgeSourceType.
    - Preserves context with token overlap.
    - Gracefully handles long segments.
    """
    if not text:
        return []

    sections = [s.strip() for s in smart_split(text, source_type) if s.strip()]
    chunks: List[str] = []
    current = ""
    current_tokens = 0

    for sec in sections:
        sec_tokens = token_count(sec)
        # Add section to current chunk if fits
        if current_tokens + sec_tokens <= max_tokens:
            current += ("\n\n" + sec) if current else sec
            current_tokens += sec_tokens
        else:
            if current:
                chunks.append(current)
            # Split oversized section into token windows
            tokens = sec.split()
            while len(tokens) > max_tokens:
                part_tokens = tokens[:max_tokens]
                chunks.append(" ".join(part_tokens))
                tokens = tokens[max_tokens - overlap_tokens :]
            current = " ".join(tokens)
            current_tokens = token_count(current)

    if current:
        chunks.append(current)

    return chunks