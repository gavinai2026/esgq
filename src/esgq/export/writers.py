"""Exporters. Citations are included in every format."""

import csv
import json
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from esgq.errors import ExportError
from esgq.models import Answer, AnswerSet, Citation

COLUMNS = [
    "question_id",
    "section",
    "framework",
    "topic",
    "question",
    "answer_type",
    "unit",
    "status",
    "answer",
    "confidence",
    "evidence_support",
    "citations",
    "notes",
]


def export_answers(answer_set: AnswerSet, path: Path) -> None:
    """Write an answer set. The format follows the file extension."""

    destination = path.expanduser()
    if destination.parent and not destination.parent.exists():
        raise ExportError(f"Output directory does not exist: {destination.parent}")
    suffix = destination.suffix.lower()
    if suffix == ".csv":
        _write_csv(answer_set, destination)
    elif suffix == ".xlsx":
        _write_xlsx(answer_set, destination)
    elif suffix in {".md", ".markdown"}:
        destination.write_text(_markdown(answer_set), encoding="utf-8")
    elif suffix == ".json":
        destination.write_text(_json(answer_set), encoding="utf-8")
    else:
        raise ExportError(f"Unsupported output format '{suffix or destination.name}'. Use .csv, .xlsx, .md, or .json.")


def summary(answer_set: AnswerSet) -> str:
    """One line a command can print after a run."""

    answered = sum(1 for item in answer_set.answers if item.status.value == "answered")
    needs = len(answer_set.answers) - answered
    return f"Answered {answered}, needs input {needs}."


def progress_line(answer: Answer) -> str:
    """One terminal line for a single question."""

    text = " ".join(answer.question.split())
    if len(text) > 72:
        text = text[:69] + "..."
    return f"[{answer.status.value} {answer.confidence:.2f}] {answer.question_id} {text}"


def format_citation(citation: Citation) -> str:
    page = f" (page {citation.page})" if citation.page else ""
    snippet = " ".join(citation.snippet.split())
    return f'{citation.source}{page}: "{snippet}"'


def _write_csv(answer_set: AnswerSet, path: Path) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS, lineterminator="\n")
        writer.writeheader()
        for answer in answer_set.answers:
            writer.writerow(_row(answer))


def _write_xlsx(answer_set: AnswerSet, path: Path) -> None:
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Answers"
    header_font = Font(bold=True, color="FFFFFF")
    header_fill = PatternFill("solid", fgColor="1F4E79")
    wrap = Alignment(wrap_text=True, vertical="top")
    sheet.append(COLUMNS)
    for cell in sheet[1]:
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = Alignment(vertical="center")
    for answer in answer_set.answers:
        sheet.append([_row(answer)[column] for column in COLUMNS])
    for row in sheet.iter_rows(min_row=2):
        for cell in row:
            cell.alignment = wrap
    widths = {
        "question": 48,
        "answer": 42,
        "citations": 64,
        "notes": 36,
        "question_id": 16,
        "status": 14,
    }
    for index, column in enumerate(COLUMNS, start=1):
        sheet.column_dimensions[get_column_letter(index)].width = widths.get(column, 18)
    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = sheet.dimensions

    citations = workbook.create_sheet("Citations")
    citation_columns = ["question_id", "source", "page", "chunk_id", "snippet"]
    citations.append(citation_columns)
    for cell in citations[1]:
        cell.font = header_font
        cell.fill = header_fill
    for answer in answer_set.answers:
        for citation in answer.citations:
            citations.append(
                [
                    answer.question_id,
                    citation.source,
                    citation.page if citation.page is not None else "",
                    citation.chunk_id,
                    citation.snippet,
                ]
            )
    for row in citations.iter_rows(min_row=2):
        for cell in row:
            cell.alignment = wrap
    for index, width in enumerate([16, 42, 10, 12, 80], start=1):
        citations.column_dimensions[get_column_letter(index)].width = width
    citations.freeze_panes = "A2"
    workbook.save(path)


def _markdown(answer_set: AnswerSet) -> str:
    title = answer_set.questionnaire_title or answer_set.questionnaire_source
    lines = [
        f"# Answers: {title}",
        "",
        f"Questionnaire: `{answer_set.questionnaire_source}`",
        f"Model: `{answer_set.model}`",
        f"Created: {answer_set.created_at}",
        "",
        summary(answer_set),
        "",
    ]
    if answer_set.warnings:
        lines.append("Warnings:")
        lines.append("")
        for warning in answer_set.warnings:
            lines.append(f"- {warning}")
        lines.append("")
    current_section: str | None = None
    for answer in answer_set.answers:
        section = answer.section or "General"
        if section != current_section:
            lines.append(f"## {section}")
            lines.append("")
            current_section = section
        lines.append(f"### {answer.question_id}. {answer.question}")
        lines.append("")
        lines.append(f"- Status: {answer.status.value}")
        lines.append(f"- Confidence: {answer.confidence:.2f}")
        lines.append(f"- Evidence support: {answer.evidence_support:.2f}")
        if answer.framework:
            lines.append(f"- Framework: {answer.framework}")
        if answer.topic:
            lines.append(f"- Topic: {answer.topic}")
        if answer.unit:
            lines.append(f"- Unit: {answer.unit}")
        lines.append("")
        if answer.answer:
            lines.append(answer.answer)
            lines.append("")
        if answer.citations:
            lines.append("Citations:")
            lines.append("")
            for citation in answer.citations:
                lines.append(f"- {format_citation(citation)}")
            lines.append("")
        if answer.notes:
            lines.append(f"Notes: {answer.notes}")
            lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def _json(answer_set: AnswerSet) -> str:
    payload = answer_set.model_dump(mode="json")
    return json.dumps(payload, indent=2, ensure_ascii=False) + "\n"


def _row(answer: Answer) -> dict[str, str]:
    citations = "\n".join(format_citation(citation) for citation in answer.citations)
    return {
        "question_id": answer.question_id,
        "section": answer.section or "",
        "framework": answer.framework or "",
        "topic": answer.topic or "",
        "question": answer.question,
        "answer_type": answer.answer_type.value,
        "unit": answer.unit or "",
        "status": answer.status.value,
        "answer": answer.answer or "",
        "confidence": f"{answer.confidence:.2f}",
        "evidence_support": f"{answer.evidence_support:.2f}",
        "citations": citations,
        "notes": answer.notes or "",
    }
