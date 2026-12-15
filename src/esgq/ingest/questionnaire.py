"""Load a questionnaire from CSV, XLSX, DOCX, Markdown, or plain text."""

import csv
import io
import re
from pathlib import Path
from typing import Any

from docx import Document
from openpyxl import load_workbook

from esgq.errors import IngestError
from esgq.ingest.paths import display_path
from esgq.ingest.prose import parse_prose
from esgq.ingest.rows import questions_from_rows
from esgq.ingest.textutil import decode_bytes
from esgq.models import Question, Questionnaire

_TEXT_SUFFIXES = {".txt", ".md", ".markdown"}
_COMMENT_META = re.compile(r"^#\s*(title|framework)\s*:\s*(.*)$", re.IGNORECASE)


def load_questionnaire(path: Path) -> Questionnaire:
    """Read one questionnaire file into the normalized schema."""

    source = path.expanduser()
    if not source.is_file():
        raise IngestError(f"Questionnaire file not found: {path}")
    suffix = source.suffix.lower()
    shown = display_path(source)
    framework = infer_framework(source)
    title = source.stem
    if suffix == ".csv":
        return _from_csv(source, shown=shown, title=title, framework=framework)
    if suffix == ".xlsx":
        return _from_xlsx(source, shown=shown, title=title, framework=framework)
    if suffix == ".docx":
        return _from_docx(source, shown=shown, title=title, framework=framework)
    if suffix in _TEXT_SUFFIXES:
        text = decode_bytes(source.read_bytes(), source=shown)
        return parse_prose(text, source=shown, default_framework=framework, default_title=title)
    raise IngestError(
        f"Unsupported questionnaire format '{suffix or source.name}'. Use .csv, .xlsx, .docx, .md, or .txt."
    )


def _dedupe_ids(questions: list[Question]) -> list[Question]:
    used: set[str] = set()
    for question in questions:
        base = question.id
        candidate = base
        suffix = 2
        while candidate in used:
            candidate = f"{base}-{suffix}"
            suffix += 1
        used.add(candidate)
        question.id = candidate
    return questions


def infer_framework(path: Path) -> str | None:
    """Guess a style label from the file name. Row values still win."""

    name = path.name.casefold()
    if "ecovadis" in name:
        return "EcoVadis-style"
    if "esrs" in name or "csrd" in name:
        return "ESRS-style"
    if "cdp" in name:
        return "CDP-style"
    return None


def _from_csv(path: Path, *, shown: str, title: str, framework: str | None) -> Questionnaire:
    text = decode_bytes(path.read_bytes(), source=shown)
    file_title, file_framework, body = _csv_preamble(text)
    if not body.strip():
        raise IngestError(f"{shown} does not contain any questions.")
    try:
        dialect = csv.Sniffer().sniff(body[:4096], delimiters=",;\t")
    except csv.Error:
        dialect = csv.excel
    reader = csv.reader(io.StringIO(body), dialect)
    rows: list[list[object]] = [list(row) for row in reader if any(cell.strip() for cell in row)]
    questions = questions_from_rows(
        rows,
        source=shown,
        default_framework=file_framework or framework,
        require_header=True,
    )
    return Questionnaire(title=file_title or title, source=shown, questions=questions)


def _csv_preamble(text: str) -> tuple[str | None, str | None, str]:
    title: str | None = None
    framework: str | None = None
    body: list[str] = []
    started = False
    for line in text.splitlines():
        stripped = line.strip()
        if not started and (stripped == "" or stripped.startswith("#")):
            meta = _COMMENT_META.match(stripped)
            if meta is not None:
                key = meta.group(1).lower()
                value = meta.group(2).strip()
                if key == "title" and value:
                    title = value
                elif key == "framework" and value:
                    framework = value
            continue
        started = True
        body.append(line)
    return title, framework, "\n".join(body)


def _from_xlsx(path: Path, *, shown: str, title: str, framework: str | None) -> Questionnaire:
    workbook = load_workbook(path, data_only=True, read_only=True)
    try:
        sheet = _pick_sheet(workbook.worksheets)
        rows: list[list[object]] = []
        for row in sheet.iter_rows(values_only=True):
            values = list(row)
            if all(cell is None or str(cell).strip() == "" for cell in values):
                continue
            rows.append(values)
    finally:
        workbook.close()
    questions = questions_from_rows(rows, source=shown, default_framework=framework, require_header=True)
    return Questionnaire(title=title, source=shown, questions=questions)


def _pick_sheet(sheets: Any) -> Any:
    preferred = {"questions", "questionnaire", "survey"}
    for sheet in sheets:
        title = str(getattr(sheet, "title", "")).strip().lower()
        if title in preferred:
            return sheet
    for sheet in sheets:
        return sheet
    raise IngestError("The workbook has no sheets.")


def _from_docx(path: Path, *, shown: str, title: str, framework: str | None) -> Questionnaire:
    document = Document(str(path))
    table_questions = []
    for table in document.tables:
        rows: list[list[object]] = []
        for row in table.rows:
            rows.append([cell.text.strip() for cell in row.cells])
        found = questions_from_rows(rows, source=shown, default_framework=framework, require_header=False)
        if found:
            table_questions.extend(found)
    if table_questions:
        return Questionnaire(title=title, source=shown, questions=_dedupe_ids(table_questions))
    lines: list[str] = []
    for paragraph in document.paragraphs:
        text = paragraph.text.strip()
        style_name = ""
        if paragraph.style is not None and paragraph.style.name:
            style_name = str(paragraph.style.name)
        if text == "":
            lines.append("")
            continue
        if style_name.startswith("Heading"):
            digits = "".join(character for character in style_name if character.isdigit())
            level = int(digits) if digits else 1
            lines.append(f"{'#' * min(level, 6)} {text}")
        else:
            lines.append(text)
    return parse_prose("\n".join(lines), source=shown, default_framework=framework, default_title=title)
