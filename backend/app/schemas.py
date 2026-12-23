from datetime import datetime
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator

ExplanationMode = Literal[
    "simple",
    "detailed",
    "examples",
    "analogy",
    "step_by_step",
    "summary",
]

SupportedLanguage = Literal[
    "English",
    "Kannada",
    "Hindi",
    "Tamil",
    "Telugu",
]

UtilityAction = Literal[
    "summarize",
    "simplify",
    "key_points",
    "more_examples",
    "explain_further",
]

FeedbackRating = Literal["helpful", "not_helpful"]


class ChatRequest(BaseModel):
    """Incoming payload for generating an OpenAI explanation response."""

    conversation_id: int | None = Field(default=None, ge=1)
    message: str = Field(..., max_length=15000)
    mode: ExplanationMode = "simple"
    language: SupportedLanguage = "English"
    action: UtilityAction | None = None
    regenerate: bool = False
    target_message_id: int | None = Field(default=None, ge=1)
    include_follow_ups: bool = True

    @field_validator("message")
    @classmethod
    def validate_non_empty_message(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Message cannot be empty or whitespace only.")
        return cleaned


class ConversationCreate(BaseModel):
    title: str = Field(default="New Chat", min_length=1, max_length=160)

    @field_validator("title")
    @classmethod
    def strip_title(cls, value: str) -> str:
        cleaned = value.strip()
        return cleaned or "New Chat"


class MessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    conversation_id: int
    role: str
    content: str
    mode: str
    language: str
    follow_ups: list[str] = Field(default_factory=list)
    feedback_rating: FeedbackRating | None = None
    created_at: datetime


class ConversationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    created_at: datetime
    updated_at: datetime
    message_count: int = 0
    preview: str | None = None


class ConversationMessagesOut(BaseModel):
    conversation: ConversationOut
    messages: list[MessageOut]


class ChatResponse(BaseModel):
    conversation: ConversationOut
    user_message: MessageOut
    assistant_message: MessageOut
    follow_up_questions: list[str] = Field(default_factory=list)
    model_used: str


class FeedbackCreate(BaseModel):
    message_id: int = Field(..., ge=1)
    rating: FeedbackRating
    comment: str | None = Field(default=None, max_length=1000)

    @field_validator("comment")
    @classmethod
    def clean_comment(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class FeedbackOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    message_id: int
    rating: FeedbackRating
    comment: str | None = None
    created_at: datetime


class HealthOut(BaseModel):
    status: str
    app_name: str
    version: str
    provider: str
    database_connected: bool
    ai_configured: bool
    model: str
    modes: list[str]
    languages: list[str]


PdfSummaryType = Literal[
    "complete_report",
    "simple",
    "detailed",
    "key_points",
    "chapter_wise",
    "important_questions",
    "important_terms",
]


class DocumentChapter(BaseModel):
    title: str
    page: int


class PageExtractionDetail(BaseModel):
    page_number: int
    status: Literal["extracted", "ocr_processed", "ocr_required", "empty", "error"]
    char_count: int
    section_title: str | None = None
    error_detail: str | None = None


class ExtractionReport(BaseModel):
    total_pages: int
    pages_extracted: int
    pages_ocr_processed: int = 0
    pages_requiring_ocr: list[int] = Field(default_factory=list)
    pages_failed: list[int] = Field(default_factory=list)
    pages_empty: list[int] = Field(default_factory=list)
    total_extracted_chars: int = 0
    total_chunks: int = 0
    ocr_engine: str | None = None
    warnings: list[str] = Field(default_factory=list)
    page_details: list[PageExtractionDetail] = Field(default_factory=list)


class SummaryStats(BaseModel):
    total_pages: int
    total_chunks: int
    chunks_summarized: int
    pages_covered: list[int] = Field(default_factory=list)
    page_range_text: str = ""
    hierarchical_used: bool = False
    batches_processed: int = 1


class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    conversation_id: int
    original_filename: str
    file_size: int
    page_count: int
    status: str
    is_scanned: bool
    error_message: str | None = None
    chapters: list[DocumentChapter] = Field(default_factory=list)
    summaries: dict[str, str] = Field(default_factory=dict)
    summary_stats: dict[str, SummaryStats] = Field(default_factory=dict)
    extraction_report: ExtractionReport | None = None
    chunk_count: int = 0
    created_at: datetime


class DocumentUploadResponse(BaseModel):
    document: DocumentOut
    conversation: ConversationOut


class DocumentSummarizeRequest(BaseModel):
    summary_type: PdfSummaryType = "complete_report"
    language: SupportedLanguage = "English"
    conversation_id: int | None = Field(default=None, ge=1)
    force_refresh: bool = False


class DocumentSummaryResponse(BaseModel):
    document_id: int
    summary_type: PdfSummaryType
    language: SupportedLanguage
    content: str
    cached: bool = False
    model_used: str
    summary_stats: SummaryStats | None = None


class DocumentAskRequest(BaseModel):
    question: str = Field(..., max_length=15000)
    mode: ExplanationMode = "simple"
    language: SupportedLanguage = "English"
    conversation_id: int | None = Field(default=None, ge=1)

    @field_validator("question")
    @classmethod
    def validate_non_empty_question(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Question cannot be empty or whitespace only.")
        return cleaned


class DocumentSourceExcerpt(BaseModel):
    page_start: int
    page_end: int
    section_title: str | None = None
    snippet: str


class DocumentAskResponse(BaseModel):
    conversation: ConversationOut
    user_message: MessageOut
    assistant_message: MessageOut
    sources: list[DocumentSourceExcerpt] = Field(default_factory=list)
    follow_up_questions: list[str] = Field(default_factory=list)
    model_used: str
