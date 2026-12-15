"""Read questionnaires written as headings, numbered lines, or Markdown tables."""

import re

from esgq.errors import IngestError
from esgq.ingest.rows import question_from_mapping, questions_from_rows
from esgq.models import Question, Questionnaire

_NUMBERED = re.compile(r"^(?:question\s+)?(q?\d{1,3})[\.\:\)]\s+(.+)$", re.IGNORECASE)
_CODED = re.compile(r"^([A-Za-z]\d+(?:\.\d+)+)\.?\s+(.+)$")
_HEADING = re.compile(r"^(#{1,6})\s+(.+)$")
_DOC_META = re.compile(r"^(title|framework)\s*:\s*(.*)$", re.IGNORECASE)
_FIELD = re.compile(
    r"^(id|type|answer type|unit|units|choices|options|guidance|framework|topic|required)\s*:\s*(.*)$",
    re.IGNORECASE,
)
_FIELD_MAP = {
    "id": "id",
    "type": "answer_type",
    "answer type": "answer_type",
    "unit": "unit",
    "units": "unit",
    "choices": "choices",
    "options": "choices",
    "guidance": "guidance",
    "framework": "framework",
    "topic": "topic",
    "required": "required",
}


class _Draft:
    def __init__(self, *, id_hint: str | None, text: str, section: str | None) -> None:
        self.id_hint = id_hint
        self.text = text
        self.section = section
        self.fields: dict[str, str] = {}
        self.guidance_lines: list[str] = []


def parse_prose(
    text: str,
    *,
    source: str,
    default_framework: str | None,
    default_title: str | None,
) -> Questionnaire:
    """Parse a plain-text or Markdown questionnaire."""

    lines = text.splitlines()
    title = default_title
    framework = default_framework
    questions: list[Question] = []
    used: set[str] = set()
    section: str | None = None
    current: _Draft | None = None
    seen_question = False
    index = 1
    cursor = 0

    def flush() -> None:
        nonlocal current, index
        if current is None:
            return
        questions.append(_finish(current, index=index, used=used, default_framework=framework, source=source))
        index += 1
        current = None

    while cursor < len(lines):
        line = lines[cursor].strip()
        if line == "":
            cursor += 1
            continue
        if _starts_table(lines, cursor):
            flush()
            table_rows, cursor = _read_table(lines, cursor)
            for question in questions_from_rows(
                table_rows,
                source=source,
                default_framework=framework,
                require_header=False,
            ):
                question.id = _reserve(question.id, used)
                if question.framework is None:
                    question.framework = framework
                questions.append(question)
                index += 1
            seen_question = seen_question or bool(questions)
            continue
        if not seen_question and current is None:
            doc_meta = _DOC_META.match(line)
            if doc_meta is not None:
                key = doc_meta.group(1).lower()
                value = doc_meta.group(2).strip()
                if key == "title" and value:
                    title = value
                elif key == "framework" and value:
                    framework = value
                cursor += 1
                continue
        heading = _HEADING.match(line)
        if heading is not None:
            content = heading.group(2).strip()
            id_hint, question_text = _match_question(content)
            if question_text is not None and (id_hint is not None or content.endswith("?")):
                flush()
                seen_question = True
                current = _Draft(id_hint=id_hint, text=question_text, section=section)
            else:
                flush()
                section = content
            cursor += 1
            continue
        field = _FIELD.match(line)
        if field is not None and current is not None:
            name = _FIELD_MAP[field.group(1).lower()]
            current.fields[name] = field.group(2).strip()
            cursor += 1
            continue
        id_hint, question_text = _match_question(line)
        if question_text is not None and (id_hint is not None or line.endswith("?")):
            flush()
            seen_question = True
            current = _Draft(id_hint=id_hint, text=question_text, section=section)
            cursor += 1
            continue
        if current is not None:
            current.guidance_lines.append(line)
            cursor += 1
            continue
        cursor += 1
    flush()
    if not questions:
        raise IngestError(
            f"{source} does not contain any questions. "
            "Use a question column, numbered lines, or lines that end with a question mark."
        )
    return Questionnaire(title=title, source=source, questions=questions)


def _finish(
    draft: _Draft,
    *,
    index: int,
    used: set[str],
    default_framework: str | None,
    source: str,
) -> Question:
    mapping = {
        "id": draft.id_hint or draft.fields.get("id", ""),
        "text": draft.text,
        "section": draft.section or "",
        "guidance": _guidance(draft),
        "answer_type": draft.fields.get("answer_type", ""),
        "unit": draft.fields.get("unit", ""),
        "choices": draft.fields.get("choices", ""),
        "required": draft.fields.get("required", ""),
        "framework": draft.fields.get("framework", ""),
        "topic": draft.fields.get("topic", ""),
    }
    return question_from_mapping(
        mapping,
        index=index,
        used=used,
        default_framework=default_framework,
        where=f"{source} question {index}",
    )


def _guidance(draft: _Draft) -> str:
    parts: list[str] = []
    explicit = draft.fields.get("guidance", "").strip()
    if explicit:
        parts.append(explicit)
    parts.extend(draft.guidance_lines)
    return "\n".join(parts)


def _match_question(line: str) -> tuple[str | None, str | None]:
    numbered = _NUMBERED.match(line)
    if numbered is not None:
        return _clean_id(numbered.group(1)), numbered.group(2).strip()
    coded = _CODED.match(line)
    if coded is not None:
        return coded.group(1), coded.group(2).strip()
    if line.endswith("?"):
        return None, line
    return None, None


def _clean_id(raw: str) -> str:
    if re.fullmatch(r"[Qq]\d{1,3}", raw):
        return "Q" + raw[1:]
    return raw


def _reserve(raw: str, used: set[str]) -> str:
    candidate = raw
    suffix = 2
    while candidate in used:
        candidate = f"{raw}-{suffix}"
        suffix += 1
    used.add(candidate)
    return candidate


def _starts_table(lines: list[str], index: int) -> bool:
    return "|" in lines[index] and index + 1 < len(lines) and _is_separator(lines[index + 1])


def _is_separator(line: str) -> bool:
    cells = _split_row(line)
    if not cells:
        return False
    return all(re.fullmatch(r":?-{3,}:?", cell.replace(" ", "")) for cell in cells)


def _split_row(line: str) -> list[str]:
    stripped = line.strip()
    if stripped.startswith("|"):
        stripped = stripped[1:]
    if stripped.endswith("|"):
        stripped = stripped[:-1]
    return [cell.strip() for cell in stripped.split("|")]


def _read_table(lines: list[str], index: int) -> tuple[list[list[str]], int]:
    rows: list[list[str]] = [_split_row(lines[index])]
    cursor = index + 2
    while cursor < len(lines) and lines[cursor].strip() and "|" in lines[cursor]:
        rows.append(_split_row(lines[cursor]))
        cursor += 1
    return rows, cursor
