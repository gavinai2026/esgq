"""Questionnaire and evidence readers."""

from pathlib import Path

from docx import Document
from openpyxl import Workbook

from esgq.errors import IngestError
from esgq.ingest.evidence import FetchResponse, load_evidence
from esgq.ingest.questionnaire import load_questionnaire
from tests.support import build_plaintext_pdf


def test_csv_aliases_and_semicolon(tmp_path: Path) -> None:
    path = tmp_path / "cdp-supply.csv"
    path.write_text(
        "# title: Climate request\n"
        "code;category;prompt;response type;units\n"
        "C6.1;Emissions;What were gross Scope 1 emissions?;number;tCO2e\n",
        encoding="utf-8",
    )
    loaded = load_questionnaire(path)
    assert loaded.title == "Climate request"
    assert loaded.questions[0].id == "C6.1"
    assert loaded.questions[0].section == "Emissions"
    assert loaded.questions[0].answer_type.value == "number"
    assert loaded.questions[0].unit == "tCO2e"
    assert loaded.questions[0].framework == "CDP-style"


def test_xlsx_integer_cells(tmp_path: Path) -> None:
    path = tmp_path / "survey.xlsx"
    workbook = Workbook()
    sheet = workbook.active
    assert sheet is not None
    sheet.title = "Questions"
    sheet.append(["id", "question", "answer_type", "required"])
    sheet.append([1, "How many people were employed?", "number", True])
    workbook.save(path)
    loaded = load_questionnaire(path)
    assert loaded.questions[0].id == "1"
    assert loaded.questions[0].required is True
    assert loaded.questions[0].answer_type.value == "number"


def test_docx_table_and_narrative(tmp_path: Path) -> None:
    table_path = tmp_path / "table.docx"
    document = Document()
    table = document.add_table(rows=2, cols=3)
    table.rows[0].cells[0].text = "id"
    table.rows[0].cells[1].text = "question"
    table.rows[0].cells[2].text = "answer_type"
    table.rows[1].cells[0].text = "Q1"
    table.rows[1].cells[1].text = "Do you have an environmental policy?"
    table.rows[1].cells[2].text = "yes_no"
    document.save(table_path)
    loaded = load_questionnaire(table_path)
    assert loaded.questions[0].id == "Q1"
    assert loaded.questions[0].answer_type.value == "yes_no"

    prose_path = tmp_path / "prose.docx"
    prose = Document()
    prose.add_heading("Climate", level=1)
    prose.add_heading("C6.1 What were gross Scope 1 greenhouse gas emissions in 2024?", level=2)
    prose.add_paragraph("Type: number")
    prose.add_paragraph("Unit: tCO2e")
    prose.add_paragraph("Do not include offsets.")
    prose.save(prose_path)
    narrative = load_questionnaire(prose_path)
    assert narrative.questions[0].id == "C6.1"
    assert narrative.questions[0].section == "Climate"
    assert narrative.questions[0].unit == "tCO2e"
    assert narrative.questions[0].guidance is not None
    assert "offsets" in narrative.questions[0].guidance


def test_text_and_markdown_table(tmp_path: Path) -> None:
    path = tmp_path / "survey.txt"
    path.write_text(
        "Title: Customer survey\n"
        "Framework: custom\n\n"
        "# Climate\n\n"
        "Q1. What were gross Scope 1 greenhouse gas emissions in 2024?\n"
        "Type: number\n"
        "Unit: tCO2e\n\n"
        "What is your favorite color?\n",
        encoding="utf-8",
    )
    loaded = load_questionnaire(path)
    assert loaded.title == "Customer survey"
    assert [item.id for item in loaded.questions] == ["Q1", "q002"]
    assert loaded.questions[0].section == "Climate"
    assert loaded.questions[1].text == "What is your favorite color?"

    table = tmp_path / "table.md"
    table.write_text(
        "| id | question | type |\n| --- | --- | --- |\n| A1 | Do you publish a policy? | yes/no |\n",
        encoding="utf-8",
    )
    parsed = load_questionnaire(table)
    assert parsed.questions[0].id == "A1"
    assert parsed.questions[0].answer_type.value == "yes_no"


def test_unknown_answer_type_and_empty_file(tmp_path: Path) -> None:
    path = tmp_path / "bad.csv"
    path.write_text("question,answer_type\nHow many?,furlongs\n", encoding="utf-8")
    try:
        load_questionnaire(path)
    except IngestError as exc:
        assert "furlongs" in str(exc)
    else:
        raise AssertionError("expected IngestError")


def test_evidence_markdown_html_and_pdf(tmp_path: Path) -> None:
    docs = tmp_path / "docs"
    docs.mkdir()
    (docs / "policy.md").write_text(
        "# Environmental policy\n\nThe environmental policy was approved by the chief executive.\n",
        encoding="utf-8",
    )
    (docs / "water.html").write_text(
        "<html><head><title>Water</title></head><body><script>ignore()</script>"
        "<p>Total water withdrawal in 2024 was 48,200 cubic meters.</p></body></html>",
        encoding="utf-8",
    )
    (docs / "inventory.pdf").write_bytes(
        build_plaintext_pdf([["Gross Scope 1 greenhouse gas emissions in 2024 were 4,280 tCO2e."]])
    )
    bundle = load_evidence([docs])
    sources = " ".join(document.source for document in bundle.documents)
    assert "policy.md" in sources
    assert "water.html" in sources
    assert "inventory.pdf" in sources
    pdf = next(document for document in bundle.documents if document.source.endswith(".pdf"))
    assert pdf.pages[0].number == 1
    assert "4,280" in pdf.text
    html = next(document for document in bundle.documents if document.source.endswith(".html"))
    assert "48,200" in html.text
    assert "ignore" not in html.text


def test_url_fetcher_and_rejected_scheme(tmp_path: Path) -> None:
    class FakeFetcher:
        def fetch(self, url: str) -> FetchResponse:
            return FetchResponse(
                url=url,
                content=b"<html><body><p>Scope 1 emissions were 10 tCO2e in the public report.</p></body></html>",
                content_type="text/html",
            )

    bundle = load_evidence([], ["https://example.test/report"], fetcher=FakeFetcher())
    assert bundle.documents[0].kind == "url"
    assert "10 tCO2e" in bundle.documents[0].text
    try:
        load_evidence([], ["file:///etc/passwd"], fetcher=FakeFetcher())
    except IngestError as exc:
        assert "http" in str(exc)
    else:
        raise AssertionError("expected IngestError")
