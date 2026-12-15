"""Exports, retrieval, and chunk coverage."""

import csv
from pathlib import Path

from openpyxl import load_workbook

from esgq.answer.engine import AnswerEngine
from esgq.export.writers import export_answers
from esgq.models import AnswerStatus, EvidenceDocument, Question, Questionnaire
from esgq.pipeline import preview_retrieval
from esgq.retrieve.chunk import chunk_documents
from tests.support import ScriptedLLM, draft

QUOTE = "Gross Scope 1 greenhouse gas emissions in 2024 were 4,280 tCO2e."


def _answer_set():
    llm = ScriptedLLM(draft(answer="4,280 tCO2e", citations=[{"id": "e1", "quote": QUOTE}]))
    questionnaire = Questionnaire(
        title="Demo",
        source="questions.csv",
        questions=[
            Question(
                id="C6.1",
                text="What were gross Scope 1 greenhouse gas emissions in 2024?",
                section="Emissions",
            )
        ],
    )
    documents = [EvidenceDocument(source="ghg.md", title="GHG", text=QUOTE, kind="file")]
    return AnswerEngine(llm).answer(questionnaire, documents)


def test_exports_include_the_citation(tmp_path: Path) -> None:
    answer_set = _answer_set()
    csv_path = tmp_path / "answers.csv"
    xlsx_path = tmp_path / "answers.xlsx"
    md_path = tmp_path / "answers.md"
    json_path = tmp_path / "answers.json"
    for path in (csv_path, xlsx_path, md_path, json_path):
        export_answers(answer_set, path)

    with csv_path.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert rows[0]["status"] == "answered"
    assert "4,280" in rows[0]["citations"]
    assert "ghg.md" in rows[0]["citations"]

    workbook = load_workbook(xlsx_path)
    assert workbook.sheetnames == ["Answers", "Citations"]
    citations = list(workbook["Citations"].iter_rows(values_only=True))
    assert citations[1][0] == "C6.1"
    assert "4,280" in str(citations[1][4])

    markdown = md_path.read_text(encoding="utf-8")
    assert "C6.1" in markdown
    assert "ghg.md" in markdown
    assert "4,280" in markdown
    assert answer_set.model in json_path.read_text(encoding="utf-8")
    assert answer_set.answers[0].status == AnswerStatus.ANSWERED


def test_preview_skips_unrelated_questions(tmp_path: Path) -> None:
    questions = tmp_path / "questions.txt"
    questions.write_text(
        "Q1. What were gross Scope 1 greenhouse gas emissions in 2024?\n"
        "Q2. Has a biodiversity impact assessment been completed?\n",
        encoding="utf-8",
    )
    evidence = tmp_path / "evidence.md"
    evidence.write_text(QUOTE + "\n", encoding="utf-8")
    preview = preview_retrieval(questions, [evidence])
    assert "The model would be called." in preview
    assert "The model would not be called." in preview
    assert "4,280" in preview


def test_chunks_cover_every_paragraph() -> None:
    text = "\n\n".join(f"Paragraph {index} says something specific about emissions." for index in range(20))
    document = EvidenceDocument(source="long.md", title="Long", text=text, kind="file")
    chunks = chunk_documents([document], max_chars=120, overlap=20)
    blob = "\n".join(chunk.text for chunk in chunks)
    for index in range(20):
        assert f"Paragraph {index}" in blob
