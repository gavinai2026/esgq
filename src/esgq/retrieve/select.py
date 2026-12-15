"""Choose which chunks are allowed to support a question."""

from dataclasses import dataclass

from esgq.models import Chunk, Question
from esgq.retrieve.bm25 import BM25Index
from esgq.retrieve.tokenize import content_terms

DEFAULT_TOP_K = 5
DEFAULT_MIN_OVERLAP = 0.2


@dataclass(frozen=True)
class Hit:
    """A retrieved chunk plus the overlap that decided whether it can be used."""

    chunk: Chunk
    bm25: float
    support: float
    shared: tuple[str, ...]
    kept: bool


def question_query(question: Question) -> str:
    """Build the retrieval query from the question and its metadata."""

    parts = [
        question.text,
        question.guidance or "",
        question.section or "",
        question.topic or "",
        question.unit or "",
        " ".join(question.choices),
    ]
    return "\n".join(part for part in parts if part)


def search_hits(
    index: BM25Index,
    query: str,
    *,
    top_k: int = DEFAULT_TOP_K,
    min_overlap: float = DEFAULT_MIN_OVERLAP,
) -> list[Hit]:
    """Return the top chunks, flagged when they pass the evidence check."""

    query_terms = content_terms(query)
    scored = index.scores(query)
    hits: list[Hit] = []
    for chunk, bm25 in scored:
        chunk_terms = content_terms(chunk.text)
        shared_set = query_terms & chunk_terms
        shared = tuple(sorted(shared_set))
        support = (len(shared_set) / len(query_terms)) if query_terms else 0.0
        hits.append(
            Hit(
                chunk=chunk,
                bm25=bm25,
                support=support,
                shared=shared,
                kept=passes(shared_set, support, min_overlap),
            )
        )
    hits.sort(key=lambda hit: (hit.support, hit.bm25), reverse=True)
    if top_k < 1:
        return []
    return hits[:top_k]


def passes(shared: set[str], support: float, min_overlap: float) -> bool:
    """True when the chunk shares enough distinctive language with the question.

    A single long word (8 characters or more) or a multi-digit number can pass
    at a lower overlap, because those terms are rarely accidental. Otherwise
    at least two shared terms are required, and the overlap must meet
    `min_overlap`.
    """

    if not shared:
        return False
    distinctive = any(len(term) >= 8 or term.isdigit() for term in shared)
    if distinctive and support >= min(min_overlap, 0.08):
        return True
    return len(shared) >= 2 and support >= min_overlap


def best_support(hits: list[Hit]) -> float:
    if not hits:
        return 0.0
    return max(hit.support for hit in hits)


def kept_hits(hits: list[Hit]) -> list[Hit]:
    return [hit for hit in hits if hit.kept]
