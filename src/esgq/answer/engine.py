"""Retrieve evidence, ask the model, and withhold anything that is not grounded."""

from collections.abc import Callable
from datetime import UTC, datetime

from esgq.answer.guard import (
    canonicalize_answer,
    extract_numbers,
    figures_supported,
    quote_is_verbatim,
    safe_note,
)
from esgq.answer.parse import DraftAnswer, parse_draft
from esgq.answer.prompt import SYSTEM_PROMPT, user_prompt
from esgq.llm.base import LLMClient
from esgq.llm.messages import ChatMessage
from esgq.models import (
    Answer,
    AnswerSet,
    AnswerStatus,
    Citation,
    EvidenceDocument,
    Question,
    Questionnaire,
)
from esgq.retrieve.bm25 import BM25Index
from esgq.retrieve.chunk import chunk_documents
from esgq.retrieve.select import (
    DEFAULT_MIN_OVERLAP,
    DEFAULT_TOP_K,
    Hit,
    best_support,
    kept_hits,
    question_query,
    search_hits,
)

Progress = Callable[[Answer], None]

NOTE_NO_EVIDENCE = "No supporting evidence was found in the provided documents."
NOTE_BAD_JSON = "The model response was not valid JSON, so no answer was recorded."
NOTE_NO_QUOTE = "The draft did not include a verbatim excerpt, so it was withheld."
NOTE_BAD_TYPE = "The draft did not match the expected answer type, so it was withheld."
NOTE_BAD_FIGURE = (
    "The draft included a figure that is not present in a cited excerpt or in the question, so it was withheld."
)
NOTE_INSUFFICIENT = "The evidence excerpts were not sufficient to answer."


class AnswerEngine:
    """Draft one answer per question from an in-memory evidence pack."""

    def __init__(
        self,
        llm: LLMClient,
        *,
        top_k: int = DEFAULT_TOP_K,
        min_overlap: float = DEFAULT_MIN_OVERLAP,
    ) -> None:
        self.llm = llm
        self.top_k = top_k
        self.min_overlap = min_overlap

    def answer(
        self,
        questionnaire: Questionnaire,
        documents: list[EvidenceDocument],
        *,
        warnings: list[str] | None = None,
        on_answer: Progress | None = None,
    ) -> AnswerSet:
        from esgq import __version__

        chunks = chunk_documents(documents)
        index = BM25Index(chunks)
        answers: list[Answer] = []
        for question in questionnaire.questions:
            drafted = self.answer_question(question, index)
            answers.append(drafted)
            if on_answer is not None:
                on_answer(drafted)
        return AnswerSet(
            esgq_version=__version__,
            questionnaire_source=questionnaire.source,
            questionnaire_title=questionnaire.title,
            evidence_sources=[document.source for document in documents],
            model=self.llm.model,
            created_at=datetime.now(UTC).replace(microsecond=0).isoformat(),
            warnings=list(warnings or []),
            answers=answers,
        )

    def answer_question(self, question: Question, index: BM25Index) -> Answer:
        hits = search_hits(
            index,
            question_query(question),
            top_k=self.top_k,
            min_overlap=self.min_overlap,
        )
        support = best_support(hits)
        usable = kept_hits(hits)
        if not usable:
            return self._needs_input(question, support, NOTE_NO_EVIDENCE, model=None, citations=[])

        messages: list[ChatMessage] = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt(question, usable)},
        ]
        raw = self.llm.complete(messages, temperature=0.0, json_mode=True)
        draft = parse_draft(raw)
        if draft is None:
            return self._needs_input(question, support, NOTE_BAD_JSON, model=self.llm.model, citations=[])
        return self._from_draft(question, support, usable, draft)

    def _from_draft(
        self,
        question: Question,
        support: float,
        hits: list[Hit],
        draft: DraftAnswer,
    ) -> Answer:
        citations = _verified_citations(draft, hits)
        allowed_numbers = extract_numbers(question.text)
        for hit in hits:
            allowed_numbers |= extract_numbers(hit.chunk.text)
        if draft.status != "answered":
            note = safe_note(draft.notes, allowed_numbers) or NOTE_INSUFFICIENT
            return self._needs_input(
                question,
                support,
                note,
                model=self.llm.model,
                citations=citations,
            )
        if not citations:
            return self._needs_input(question, support, NOTE_NO_QUOTE, model=self.llm.model, citations=[])
        if draft.answer is None:
            return self._needs_input(question, support, NOTE_BAD_TYPE, model=self.llm.model, citations=citations)
        shaped = canonicalize_answer(draft.answer, question)
        if shaped is None:
            return self._needs_input(question, support, NOTE_BAD_TYPE, model=self.llm.model, citations=citations)
        quotes = [citation.snippet for citation in citations]
        if not figures_supported(shaped, quotes, question):
            return self._needs_input(
                question,
                support,
                NOTE_BAD_FIGURE,
                model=self.llm.model,
                citations=citations,
            )
        confidence = _answered_confidence(draft.confidence, support, len(citations))
        return self._record(
            question,
            status=AnswerStatus.ANSWERED,
            answer=shaped,
            confidence=confidence,
            support=support,
            citations=citations,
            notes=safe_note(draft.notes, allowed_numbers),
            model=self.llm.model,
        )

    def _needs_input(
        self,
        question: Question,
        support: float,
        note: str,
        *,
        model: str | None,
        citations: list[Citation],
    ) -> Answer:
        confidence = round(min(0.34, support * 0.5), 2)
        return self._record(
            question,
            status=AnswerStatus.NEEDS_INPUT,
            answer=None,
            confidence=confidence,
            support=support,
            citations=citations,
            notes=note,
            model=model,
        )

    def _record(
        self,
        question: Question,
        *,
        status: AnswerStatus,
        answer: str | None,
        confidence: float,
        support: float,
        citations: list[Citation],
        notes: str | None,
        model: str | None,
    ) -> Answer:
        return Answer(
            question_id=question.id,
            question=question.text,
            section=question.section,
            framework=question.framework,
            topic=question.topic,
            answer_type=question.answer_type,
            unit=question.unit,
            status=status,
            answer=answer,
            confidence=_unit_interval(confidence),
            evidence_support=_unit_interval(round(support, 2)),
            citations=citations,
            notes=notes,
            model=model,
        )


def _verified_citations(draft: DraftAnswer, hits: list[Hit]) -> list[Citation]:
    citations: list[Citation] = []
    seen: set[tuple[str, str]] = set()
    for item in draft.citations:
        hit = _hit_for_excerpt(item.excerpt_id, hits)
        if hit is None or not quote_is_verbatim(item.quote, hit.chunk.text):
            continue
        snippet = " ".join(item.quote.split())
        key = (hit.chunk.id, snippet.casefold())
        if key in seen:
            continue
        seen.add(key)
        citations.append(
            Citation(
                source=hit.chunk.source,
                snippet=snippet,
                page=hit.chunk.page,
                chunk_id=hit.chunk.id,
            )
        )
    return citations


def _hit_for_excerpt(raw_id: str, hits: list[Hit]) -> Hit | None:
    key = raw_id.strip().strip("[]").lower()
    if key.startswith("excerpt"):
        key = key[len("excerpt") :].strip()
    if key.startswith("e") and key[1:].isdigit():
        index = int(key[1:]) - 1
    elif key.isdigit():
        index = int(key) - 1
    else:
        return None
    if 0 <= index < len(hits):
        return hits[index]
    return None


def _answered_confidence(model_confidence: float | None, support: float, citation_count: int) -> float:
    """Blend the model's own score with retrieval support. Never report certainty."""

    model_score = 0.5 if model_confidence is None else model_confidence
    citation_signal = min(1.0, citation_count / 2)
    blended = 0.45 * model_score + 0.40 * min(1.0, support) + 0.15 * citation_signal
    return round(min(0.95, max(0.05, blended)), 2)


def _unit_interval(value: float) -> float:
    if value < 0:
        return 0.0
    if value > 1:
        return 1.0
    return value
