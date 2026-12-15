"""Turn tabular rows into questions. Used by CSV, XLSX, and Markdown tables."""

import re
from collections.abc import Sequence

from esgq.errors import IngestError
from esgq.models import AnswerType, Question

HEADER_MAP = {
    "id": "id",
    "question id": "id",
    "qid": "id",
    "code": "id",
    "question": "text",
    "question text": "text",
    "text": "text",
    "prompt": "text",
    "section": "section",
    "category": "section",
    "theme": "section",
    "group": "section",
    "guidance": "guidance",
    "help": "guidance",
    "help text": "guidance",
    "instructions": "guidance",
    "hint": "guidance",
    "answer type": "answer_type",
    "type": "answer_type",
    "response type": "answer_type",
    "unit": "unit",
    "units": "unit",
    "choices": "choices",
    "options": "choices",
    "allowed values": "choices",
    "required": "required",
    "framework": "framework",
    "standard": "framework",
    "topic": "topic",
    "parent id": "parent_id",
    "parent": "parent_id",
}

_TYPE_ALIASES = {
    "text": AnswerType.TEXT,
    "string": AnswerType.TEXT,
    "free text": AnswerType.TEXT,
    "free_text": AnswerType.TEXT,
    "narrative": AnswerType.TEXT,
    "number": AnswerType.NUMBER,
    "numeric": AnswerType.NUMBER,
    "integer": AnswerType.NUMBER,
    "float": AnswerType.NUMBER,
    "yes_no": AnswerType.YES_NO,
    "yes/no": AnswerType.YES_NO,
    "yesno": AnswerType.YES_NO,
    "boolean": AnswerType.YES_NO,
    "bool": AnswerType.YES_NO,
    "choice": AnswerType.CHOICE,
    "single choice": AnswerType.CHOICE,
    "single_choice": AnswerType.CHOICE,
    "select": AnswerType.CHOICE,
    "multi_choice": AnswerType.MULTI_CHOICE,
    "multi choice": AnswerType.MULTI_CHOICE,
    "multi": AnswerType.MULTI_CHOICE,
    "multiple": AnswerType.MULTI_CHOICE,
    "date": AnswerType.DATE,
    "percent": AnswerType.PERCENT,
    "percentage": AnswerType.PERCENT,
    "%": AnswerType.PERCENT,
}


def questions_from_rows(
    rows: Sequence[Sequence[object]],
    *,
    source: str,
    default_framework: str | None,
    require_header: bool,
) -> list[Question]:
    """Read a header row and the question rows under it."""

    header_index = _find_header(rows)
    if header_index is None:
        if require_header:
            raise IngestError(f"{source} has no question column. Use a column named question.")
        return []
    headers = [_header_name(cell) for cell in rows[header_index]]
    questions: list[Question] = []
    used: set[str] = set()
    running_index = 1
    for offset, row in enumerate(rows[header_index + 1 :], start=header_index + 2):
        mapping = _row_mapping(headers, row)
        if not any(mapping.values()):
            continue
        questions.append(
            question_from_mapping(
                mapping,
                index=running_index,
                used=used,
                default_framework=default_framework,
                where=f"{source} row {offset}",
            )
        )
        running_index += 1
    if require_header and not questions:
        raise IngestError(f"{source} does not contain any questions.")
    return questions


def question_from_mapping(
    mapping: dict[str, str],
    *,
    index: int,
    used: set[str],
    default_framework: str | None,
    where: str,
) -> Question:
    text = mapping.get("text", "").strip()
    if text == "":
        raise IngestError(f"{where} is missing question text.")
    framework = _blank(mapping.get("framework")) or default_framework
    return Question(
        id=_assign_id(mapping.get("id"), index, used),
        text=text,
        section=_blank(mapping.get("section")),
        guidance=_blank(mapping.get("guidance")),
        answer_type=_answer_type(mapping.get("answer_type"), where),
        unit=_blank(mapping.get("unit")),
        choices=_choices(mapping.get("choices")),
        required=_required(mapping.get("required"), where),
        framework=framework,
        topic=_blank(mapping.get("topic")),
        parent_id=_blank(mapping.get("parent_id")),
    )


def _find_header(rows: Sequence[Sequence[object]]) -> int | None:
    for index, row in enumerate(rows[:30]):
        names = [_header_name(cell) for cell in row]
        if "text" in names:
            return index
    return None


def _header_name(value: object) -> str | None:
    if value is None:
        return None
    text = str(value).strip().lower().replace("-", " ").replace("_", " ")
    text = re.sub(r"\s+", " ", text)
    return HEADER_MAP.get(text)


def _row_mapping(headers: Sequence[str | None], row: Sequence[object]) -> dict[str, str]:
    mapping: dict[str, str] = {}
    for index, header in enumerate(headers):
        if header is None:
            continue
        value = row[index] if index < len(row) else None
        mapping[header] = _cell_text(value)
    return mapping


def _cell_text(value: object) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    if isinstance(value, int):
        return str(value)
    return str(value).strip()


def _assign_id(raw: str | None, index: int, used: set[str]) -> str:
    base = (raw or "").strip() or f"q{index:03d}"
    candidate = base
    suffix = 2
    while candidate in used:
        candidate = f"{base}-{suffix}"
        suffix += 1
    used.add(candidate)
    return candidate


def _answer_type(raw: str | None, where: str) -> AnswerType:
    if raw is None or raw.strip() == "":
        return AnswerType.TEXT
    key = raw.strip().lower().replace("-", " ").replace("_", " ")
    key = re.sub(r"\s+", " ", key)
    compact = key.replace(" ", "_")
    found = _TYPE_ALIASES.get(key) or _TYPE_ALIASES.get(compact) or _TYPE_ALIASES.get(raw.strip().lower())
    if found is None:
        allowed = "text, number, yes_no, choice, multi_choice, date, percent"
        raise IngestError(f"{where} has an unknown answer type '{raw.strip()}'. Use one of: {allowed}.")
    return found


def _required(raw: str | None, where: str) -> bool:
    if raw is None or raw.strip() == "":
        return True
    key = raw.strip().lower()
    if key in {"1", "true", "yes", "y", "required"}:
        return True
    if key in {"0", "false", "no", "n", "optional"}:
        return False
    raise IngestError(f"{where} has a required value of '{raw.strip()}'. Use yes or no.")


def _choices(raw: str | None) -> list[str]:
    if raw is None or raw.strip() == "":
        return []
    return [part.strip() for part in re.split(r"[|;]", raw) if part.strip()]


def _blank(raw: str | None) -> str | None:
    if raw is None:
        return None
    text = raw.strip()
    return text or None
