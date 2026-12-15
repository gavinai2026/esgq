"""The functions the CLI, the MCP server, and library callers share."""

from collections.abc import Callable, Sequence
from pathlib import Path

from esgq.answer.engine import AnswerEngine
from esgq.errors import ESGQError
from esgq.ingest.evidence import EvidenceBundle, Fetcher, load_evidence
from esgq.ingest.questionnaire import load_questionnaire
from esgq.llm.base import LLMClient
from esgq.models import Answer, AnswerSet, Question, Questionnaire
from esgq.retrieve.bm25 import BM25Index
from esgq.retrieve.chunk import chunk_documents
from esgq.retrieve.preview import format_preview
from esgq.retrieve.select import (
    DEFAULT_MIN_OVERLAP,
    DEFAULT_TOP_K,
    Hit,
    question_query,
    search_hits,
)

MAX_TOP_K = 20


def answer_questionnaire(
    questionnaire: Questionnaire | str | Path,
    evidence: Sequence[str | Path] = (),
    *,
    urls: Sequence[str] = (),
    llm: LLMClient,
    top_k: int = DEFAULT_TOP_K,
    min_overlap: float = DEFAULT_MIN_OVERLAP,
    fetcher: Fetcher | None = None,
    on_answer: Callable[[Answer], None] | None = None,
) -> AnswerSet:
    """Draft a cited answer for every question.

    When a question has no usable evidence, the model is not called and the
    status is `needs_input`. Figures that are not in a verbatim citation are
    withheld.
    """

    check_retrieval_params(top_k, min_overlap)
    loaded = _questionnaire(questionnaire)
    bundle = _bundle(evidence, urls, fetcher)
    engine = AnswerEngine(llm, top_k=top_k, min_overlap=min_overlap)
    return engine.answer(loaded, bundle.documents, warnings=bundle.warnings, on_answer=on_answer)


def preview_retrieval(
    questionnaire: Questionnaire | str | Path,
    evidence: Sequence[str | Path] = (),
    *,
    urls: Sequence[str] = (),
    top_k: int = DEFAULT_TOP_K,
    min_overlap: float = DEFAULT_MIN_OVERLAP,
    fetcher: Fetcher | None = None,
) -> str:
    """Describe which passages would be sent to a model. Does not call one."""

    check_retrieval_params(top_k, min_overlap)
    loaded = _questionnaire(questionnaire)
    bundle = _bundle(evidence, urls, fetcher)
    rows = retrieval_rows(loaded, bundle, top_k=top_k, min_overlap=min_overlap)
    text = format_preview(loaded, rows)
    if bundle.warnings:
        warning_lines = "\n".join(f"- {warning}" for warning in bundle.warnings)
        return f"Warnings:\n\n{warning_lines}\n\n{text}"
    return text


def retrieval_rows(
    questionnaire: Questionnaire,
    bundle: EvidenceBundle,
    *,
    top_k: int,
    min_overlap: float,
) -> list[tuple[Question, list[Hit]]]:
    """Score every question. Returned as question/hit pairs."""

    index = BM25Index(chunk_documents(bundle.documents))
    rows: list[tuple[Question, list[Hit]]] = []
    for question in questionnaire.questions:
        hits = search_hits(
            index,
            question_query(question),
            top_k=top_k,
            min_overlap=min_overlap,
        )
        rows.append((question, hits))
    return rows


def check_retrieval_params(top_k: int, min_overlap: float) -> None:
    if top_k < 1 or top_k > MAX_TOP_K:
        raise ESGQError(f"top_k must be between 1 and {MAX_TOP_K}.")
    if not 0 <= min_overlap <= 1:
        raise ESGQError("min_overlap must be between 0 and 1.")


def _questionnaire(value: Questionnaire | str | Path) -> Questionnaire:
    if isinstance(value, Questionnaire):
        return value
    return load_questionnaire(Path(value))


def _bundle(
    evidence: Sequence[str | Path],
    urls: Sequence[str],
    fetcher: Fetcher | None,
) -> EvidenceBundle:
    if not evidence and not urls:
        raise ESGQError("Pass at least one evidence path or URL.")
    return load_evidence([Path(item) for item in evidence], list(urls), fetcher=fetcher)
