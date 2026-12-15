"""Parse the JSON object the model was asked to return."""

import json
import re
from dataclasses import dataclass
from typing import Literal, cast


@dataclass(frozen=True)
class DraftCitation:
    excerpt_id: str
    quote: str


@dataclass(frozen=True)
class DraftAnswer:
    status: Literal["answered", "needs_input"]
    answer: str | None
    confidence: float | None
    citations: list[DraftCitation]
    notes: str | None


def parse_draft(text: str) -> DraftAnswer | None:
    """Return a draft, or None when the model output is not usable JSON."""

    payload = _extract_object(text)
    if payload is None:
        return None
    status = _status(payload.get("status"))
    if status is None:
        return None
    return DraftAnswer(
        status=status,
        answer=_answer_text(payload.get("answer")),
        confidence=_confidence(payload.get("confidence")),
        citations=_citations(payload.get("citations")),
        notes=_optional_text(payload.get("notes")),
    )


def _extract_object(text: str) -> dict[str, object] | None:
    raw = text.strip()
    if raw.startswith("```"):
        raw = re.sub(r"^```[A-Za-z0-9]*\s*", "", raw)
        raw = re.sub(r"\s*```$", "", raw)
    parsed = _loads(raw)
    if parsed is None:
        start = raw.find("{")
        end = raw.rfind("}")
        if start < 0 or end <= start:
            return None
        parsed = _loads(raw[start : end + 1])
    return _as_dict(parsed)


def _loads(raw: str) -> object | None:
    try:
        return cast(object, json.loads(raw))
    except json.JSONDecodeError:
        return None


def _as_dict(value: object | None) -> dict[str, object] | None:
    if not isinstance(value, dict):
        return None
    result: dict[str, object] = {}
    for key, item in value.items():
        if not isinstance(key, str):
            return None
        result[key] = cast(object, item)
    return result


def _status(value: object) -> Literal["answered", "needs_input"] | None:
    if not isinstance(value, str):
        return None
    key = value.strip().lower().replace("-", "_").replace(" ", "_")
    if key in {"answered", "answer"}:
        return "answered"
    if key in {"needs_input", "need_input", "insufficient", "unknown", "not_found"}:
        return "needs_input"
    return None


def _answer_text(value: object) -> str | None:
    if value is None:
        return None
    if isinstance(value, bool):
        return "Yes" if value else "No"
    if isinstance(value, (int, float)):
        return str(value)
    if isinstance(value, str):
        text = value.strip()
        return text or None
    return None


def _optional_text(value: object) -> str | None:
    if isinstance(value, str):
        text = value.strip()
        return text or None
    return None


def _confidence(value: object) -> float | None:
    number: float | None = None
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        number = float(value)
    elif isinstance(value, str):
        try:
            number = float(value.strip())
        except ValueError:
            return None
    if number is None:
        return None
    if 1 < number <= 100:
        number = number / 100
    if number < 0 or number > 1:
        return None
    return number


def _citations(value: object) -> list[DraftCitation]:
    if not isinstance(value, list):
        return []
    citations: list[DraftCitation] = []
    for item in value:
        parsed = _one_citation(item)
        if parsed is not None:
            citations.append(parsed)
    return citations


def _one_citation(item: object) -> DraftCitation | None:
    if isinstance(item, str):
        return DraftCitation(excerpt_id=item, quote="")
    if not isinstance(item, dict):
        return None
    raw_id = item.get("id", item.get("excerpt_id", item.get("chunk_id")))
    quote = item.get("quote", item.get("snippet", ""))
    if not isinstance(raw_id, str):
        return None
    quote_text = quote if isinstance(quote, str) else ""
    return DraftCitation(excerpt_id=raw_id, quote=quote_text)
