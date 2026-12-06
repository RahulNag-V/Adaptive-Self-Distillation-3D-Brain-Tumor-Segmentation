"""Schemas for chat requests, rich structured responses, sessions, and navigation events."""

from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class OperatingMode(str, Enum):
    BRAIN_KNOWLEDGE = "brain_knowledge"
    PATIENT_REPORT = "patient_report"


class AudienceLevel(str, Enum):
    AUTO = "auto"
    SIMPLE = "simple"
    EDUCATIONAL = "educational"
    TECHNICAL = "technical"
    CLINICAL_TERMINOLOGY = "clinical_terminology"


class ProviderName(str, Enum):
    GEMINI = "gemini"
    GROQ = "groq"
    LOCAL_FALLBACK = "local_fallback"
    DETERMINISTIC_LOCAL = "deterministic_local"


class ServiceStatus(str, Enum):
    ONLINE = "online"
    LIMITED = "limited"
    UNAVAILABLE = "unavailable"


class CitationSource(BaseModel):
    """Verified reference metadata from the curated knowledge base."""

    source_id: str
    title: str
    organization: str
    url: str
    publication_date: Optional[str] = None
    relevance_score: Optional[float] = None


class RichBlockType(str, Enum):
    TEXT = "text"
    MEASUREMENT_TABLE = "measurement_table"
    REPORT_SUMMARY_CARD = "report_summary_card"
    ANATOMICAL_REGION = "anatomical_region"
    UNCERTAINTY_NOTICE = "uncertainty_notice"
    NAVIGATION_ACTION = "navigation_action"


class RichContentBlock(BaseModel):
    """Structured UI block rendered safely by the frontend."""

    type: RichBlockType
    title: Optional[str] = None
    data: Dict[str, Any] = Field(default_factory=dict)


class NavigationDestination(str, Enum):
    REPORT_OVERVIEW = "report_overview"
    TUMOR_MEASUREMENTS = "tumor_measurements"
    ANATOMICAL_LOCALIZATION = "anatomical_localization"
    CLASSIFICATION_DETAILS = "classification_details"
    SEGMENTATION_METRICS = "segmentation_metrics"


class ChatRequest(BaseModel):
    """Incoming chat message payload."""

    session_id: Optional[str] = Field(default=None, max_length=128)
    case_id: Optional[str] = Field(default=None, max_length=128)
    message: str = Field(..., min_length=1, max_length=4000)
    audience_level: AudienceLevel = AudienceLevel.AUTO
    preferred_language: Optional[str] = Field(default=None, max_length=32)


class ChatResponse(BaseModel):
    """Structured non-streaming or final chat response."""

    session_id: str
    mode: OperatingMode
    provider: ProviderName
    fallback_active: bool = False
    language: str = "en"
    language_persisted: bool = False
    answer_markdown: str
    blocks: List[RichContentBlock] = Field(default_factory=list)
    citations: List[CitationSource] = Field(default_factory=list)
    suggested_followups: List[str] = Field(default_factory=list)
    disclaimer: Optional[str] = None
    uncertainty_flags: List[str] = Field(default_factory=list)
    truncated: bool = False
    service_status: ServiceStatus = ServiceStatus.ONLINE


class SuggestionsResponse(BaseModel):
    mode: OperatingMode
    case_id: Optional[str] = None
    greeting: str
    suggestions: List[str]


class SessionResetRequest(BaseModel):
    session_id: str = Field(..., min_length=1, max_length=128)
    case_id: Optional[str] = None
