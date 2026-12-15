"""Checks that stop fabricated figures and non-verbatim quotes."""

import re

from esgq.models import AnswerType, Question

_NUMBER = re.compile(r"(?<![A-Za-z0-9.])(-?\d{1,3}(?:,\d{3})+(?:\.\d+)?|-?\d+(?:\.\d+)?)%?(?![A-Za-z0-9])")
_DATE = re.compile(r"\d{4}")
MIN_QUOTE_CHARS = 20

_YES = {"yes", "y"}
_NO = {"no", "n"}


def normalize_ws(text: str) -> str:
    """Collapse whitespace and curly punctuation so a quote can be compared."""

    cleaned = text.replace("\u00a0", " ")
    cleaned = cleaned.replace("\u2018", "'").replace("\u2019", "'")
    cleaned = cleaned.replace("\u201c", '"').replace("\u201d", '"')
    cleaned = cleaned.replace("\u2013", "-").replace("\u2014", "-")
    cleaned = re.sub(r"\s+", " ", cleaned).strip().casefold()
    return cleaned


def quote_is_verbatim(quote: str, chunk_text: str) -> bool:
    """True when `quote` is a long enough contiguous span of `chunk_text`."""

    normalized_quote = normalize_ws(quote)
    if len(normalized_quote) < MIN_QUOTE_CHARS:
        return False
    return normalized_quote in normalize_ws(chunk_text)


def extract_numbers(text: str) -> set[str]:
    """Return canonical numbers found in text. `4,280` and `4280` both become `4280`."""

    found: set[str] = set()
    for match in _NUMBER.finditer(text):
        found.add(_canonical_number(match.group(1)))
    return found


def figures_supported(answer: str, quotes: list[str], question: Question) -> bool:
    """Every number in the answer must appear in a quote or in the question itself.

    esgq does not compute new figures. A sum, ratio, or rounded value that is
    not written in the cited text is treated as unsupported.
    """

    allowed = extract_numbers(question.text)
    if question.guidance:
        allowed |= extract_numbers(question.guidance)
    if question.unit:
        allowed |= extract_numbers(question.unit)
    for quote in quotes:
        allowed |= extract_numbers(quote)
    return extract_numbers(answer) <= allowed


def canonicalize_answer(answer: str, question: Question) -> str | None:
    """Return the answer in the shape the question asked for, or None."""

    text = " ".join(answer.split())
    if text == "":
        return None
    if question.answer_type == AnswerType.YES_NO:
        key = text.casefold().rstrip(".")
        if key in _YES:
            return "Yes"
        if key in _NO:
            return "No"
        return None
    if question.answer_type == AnswerType.CHOICE:
        if not question.choices:
            return text
        for choice in question.choices:
            if text.casefold() == choice.casefold():
                return choice
        return None
    if question.answer_type == AnswerType.MULTI_CHOICE:
        if not question.choices:
            return text
        parts = [part.strip() for part in re.split(r"[;|]", text) if part.strip()]
        if not parts:
            return None
        chosen: list[str] = []
        for part in parts:
            match = next((choice for choice in question.choices if choice.casefold() == part.casefold()), None)
            if match is None:
                return None
            chosen.append(match)
        return "; ".join(chosen)
    if question.answer_type in {AnswerType.NUMBER, AnswerType.PERCENT} and not extract_numbers(text):
        return None
    if question.answer_type == AnswerType.DATE and _DATE.search(text) is None:
        return None
    return text


def safe_note(note: str | None, allowed_numbers: set[str]) -> str | None:
    """Drop model notes that contain numbers the evidence does not contain."""

    if note is None:
        return None
    text = " ".join(note.split())
    if text == "":
        return None
    if extract_numbers(text) - allowed_numbers:
        return "The model reported that the evidence is insufficient."
    if len(text) > 500:
        return text[:497].rstrip() + "..."
    return text


def _canonical_number(raw: str) -> str:
    negative = raw.startswith("-")
    text = raw[1:] if negative else raw
    if text.endswith("%"):
        text = text[:-1]
    text = text.replace(",", "")
    if "." in text:
        whole, frac = text.split(".", 1)
        frac = frac.rstrip("0")
        text = whole if frac == "" else f"{whole}.{frac}"
    elif text.isdigit():
        text = str(int(text))
    if text.startswith("."):
        text = f"0{text}"
    if negative and text != "0":
        return f"-{text}"
    return text
