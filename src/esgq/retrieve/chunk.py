"""Split evidence into citation-sized windows."""

import re

from esgq.models import Chunk, EvidenceDocument

DEFAULT_MAX_CHARS = 900
DEFAULT_OVERLAP = 120


def chunk_documents(
    documents: list[EvidenceDocument],
    *,
    max_chars: int = DEFAULT_MAX_CHARS,
    overlap: int = DEFAULT_OVERLAP,
) -> list[Chunk]:
    """Chunk each document. PDF pages are chunked separately so page numbers stay true."""

    chunks: list[Chunk] = []
    for document in documents:
        if document.pages:
            for page in document.pages:
                chunks.extend(
                    _chunk_text(
                        page.text,
                        source=document.source,
                        title=document.title,
                        page=page.number,
                        max_chars=max_chars,
                        overlap=overlap,
                        start_index=len(chunks) + 1,
                    )
                )
        else:
            chunks.extend(
                _chunk_text(
                    document.text,
                    source=document.source,
                    title=document.title,
                    page=None,
                    max_chars=max_chars,
                    overlap=overlap,
                    start_index=len(chunks) + 1,
                )
            )
    return chunks


def _chunk_text(
    text: str,
    *,
    source: str,
    title: str,
    page: int | None,
    max_chars: int,
    overlap: int,
    start_index: int,
) -> list[Chunk]:
    pieces = _pieces(text, max_chars)
    packed = _pack(pieces, max_chars=max_chars, overlap=overlap)
    chunks: list[Chunk] = []
    for offset, body in enumerate(packed):
        cleaned = body.strip()
        if not cleaned:
            continue
        chunks.append(
            Chunk(
                id=f"c{start_index + offset:04d}",
                source=source,
                title=title,
                text=cleaned,
                page=page,
            )
        )
    return chunks


def _pieces(text: str, max_chars: int) -> list[str]:
    paragraphs = [part.strip() for part in re.split(r"\n\s*\n", text) if part.strip()]
    pieces: list[str] = []
    for paragraph in paragraphs:
        pieces.extend(_split_long(paragraph, max_chars))
    return pieces


def _split_long(paragraph: str, max_chars: int) -> list[str]:
    if len(paragraph) <= max_chars:
        return [paragraph]
    sentences = re.split(r"(?<=[.!?])\s+", paragraph)
    pieces: list[str] = []
    buffer = ""
    for sentence in sentences:
        if len(sentence) > max_chars:
            if buffer:
                pieces.append(buffer)
                buffer = ""
            for start in range(0, len(sentence), max_chars):
                pieces.append(sentence[start : start + max_chars])
            continue
        if buffer and len(buffer) + 1 + len(sentence) > max_chars:
            pieces.append(buffer)
            buffer = sentence
        elif buffer:
            buffer = f"{buffer} {sentence}"
        else:
            buffer = sentence
    if buffer:
        pieces.append(buffer)
    return pieces


def _pack(pieces: list[str], *, max_chars: int, overlap: int) -> list[str]:
    packed: list[str] = []
    buffer = ""
    for piece in pieces:
        if not buffer:
            buffer = piece
            continue
        if len(buffer) + 2 + len(piece) <= max_chars:
            buffer = f"{buffer}\n\n{piece}"
            continue
        packed.append(buffer)
        tail = buffer[-overlap:].strip() if overlap else ""
        buffer = f"{tail}\n\n{piece}".strip() if tail else piece
    if buffer:
        packed.append(buffer)
    return packed
