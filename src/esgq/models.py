"""Normalized questionnaires, evidence, and cited answers."""

from enum import StrEnum

from pydantic import BaseModel, Field


class AnswerType(StrEnum):
    """How the questionnaire expects the answer to be shaped."""

    TEXT = "text"
    NUMBER = "number"
    YES_NO = "yes_no"
    CHOICE = "choice"
    MULTI_CHOICE = "multi_choice"
    DATE = "date"
    PERCENT = "percent"


class AnswerStatus(StrEnum):
    """Whether a draft is grounded or still needs a person."""

    ANSWERED = "answered"
    NEEDS_INPUT = "needs_input"


class Question(BaseModel):
    """One normalized question."""

    id: str
    text: str
    section: str | None = None
    guidance: str | None = None
    answer_type: AnswerType = AnswerType.TEXT
    unit: str | None = None
    choices: list[str] = Field(default_factory=list)
    required: bool = True
    framework: str | None = None
    topic: str | None = None
    parent_id: str | None = None


class Questionnaire(BaseModel):
    """A set of questions from one source file."""

    title: str | None = None
    source: str
    questions: list[Question]


class PageText(BaseModel):
    """Text extracted from one PDF page. Page numbers start at 1."""

    number: int
    text: str


class EvidenceDocument(BaseModel):
    """One evidence file or URL after text extraction."""

    source: str
    title: str
    text: str
    kind: str
    pages: list[PageText] = Field(default_factory=list)


class Chunk(BaseModel):
    """A retrieval window inside an evidence document."""

    id: str
    source: str
    title: str
    text: str
    page: int | None = None


class Citation(BaseModel):
    """A verbatim span that supports an answer."""

    source: str
    snippet: str
    page: int | None = None
    chunk_id: str


class Answer(BaseModel):
    """A drafted answer, or a needs_input result when evidence is missing."""

    question_id: str
    question: str
    section: str | None = None
    framework: str | None = None
    topic: str | None = None
    answer_type: AnswerType = AnswerType.TEXT
    unit: str | None = None
    status: AnswerStatus
    answer: str | None = None
    confidence: float = Field(ge=0, le=1)
    evidence_support: float = Field(ge=0, le=1)
    citations: list[Citation] = Field(default_factory=list)
    notes: str | None = None
    model: str | None = None


class AnswerSet(BaseModel):
    """Every drafted answer for one questionnaire run."""

    esgq_version: str
    questionnaire_source: str
    questionnaire_title: str | None = None
    evidence_sources: list[str]
    model: str
    created_at: str
    warnings: list[str] = Field(default_factory=list)
    answers: list[Answer]
