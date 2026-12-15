"""The fictional sample pack loads, retrieves, and does not invent a missing sum."""

import json
from pathlib import Path

from esgq.ingest.evidence import load_evidence
from esgq.ingest.questionnaire import load_questionnaire
from esgq.pipeline import answer_questionnaire, preview_retrieval
from tests.support import ScriptedLLM, draft

ROOT = Path(__file__).resolve().parents[1]
QUESTIONNAIRES = ROOT / "samples" / "questionnaires"
EVIDENCE = ROOT / "samples" / "evidence" / "northline"
QUOTE = "Gross Scope 1 greenhouse gas emissions in 2024 were 4,280 tCO2e."


def test_sample_questionnaires_cover_every_format() -> None:
    csv_questions = load_questionnaire(QUESTIONNAIRES / "cdp-supply-chain.csv")
    xlsx_questions = load_questionnaire(QUESTIONNAIRES / "ecovadis-style.xlsx")
    docx_questions = load_questionnaire(QUESTIONNAIRES / "esrs-style.docx")
    text_questions = load_questionnaire(QUESTIONNAIRES / "customer-survey.txt")
    assert csv_questions.questions[0].id == "C0.1"
    assert csv_questions.questions[-1].id == "C15.1"
    assert [item.id for item in xlsx_questions.questions] == [f"EV{i}" for i in range(1, 8)]
    assert docx_questions.questions[0].id == "E1.6"
    assert docx_questions.questions[-1].id == "E4.1"
    assert [item.id for item in text_questions.questions] == ["Q1", "Q2", "Q3", "Q4"]
    assert text_questions.title == "Northline customer sustainability survey"


def test_sample_evidence_contains_the_inventory_figure() -> None:
    bundle = load_evidence([EVIDENCE])
    blob = "\n".join(document.text for document in bundle.documents)
    assert "4,280" in blob
    assert "biodiversity" not in blob.casefold()
    assert "living wage" not in blob.casefold()
    pdf = next(document for document in bundle.documents if document.source.endswith(".pdf"))
    assert pdf.pages
    assert "4,280" in pdf.text


def test_biodiversity_question_does_not_call_the_model() -> None:
    preview = preview_retrieval(QUESTIONNAIRES / "cdp-supply-chain.csv", [EVIDENCE])
    biodiversity = preview.split("## C15.1", 1)[1].split("##", 1)[0]
    scope = preview.split("## C6.1", 1)[1].split("##", 1)[0]
    assert "would not be called" in biodiversity
    assert "would be called" in scope
    assert "4,280" in scope


def test_sample_answer_keeps_scope_1_and_withholds_a_sum() -> None:
    def respond(messages: list[dict[str, str]]) -> str:
        user = messages[-1]["content"]
        question, _, excerpts = user.partition("Excerpts:")
        if "sum of gross Scope 1" in question:
            return draft(
                answer="10,430 tCO2e",
                citations=[{"id": "e1", "quote": QUOTE}],
            )
        if QUOTE in excerpts and "Scope 1 greenhouse gas emissions" in question and "Scope 2" not in question:
            excerpt_id = "e1"
            for block in excerpts.split("[e")[1:]:
                number, _, body = block.partition("]")
                if QUOTE in body:
                    excerpt_id = f"e{number}"
                    break
            return draft(answer="4,280 tCO2e", citations=[{"id": excerpt_id, "quote": QUOTE}])
        return draft(status="needs_input", answer=None, notes="The excerpts do not answer this.")

    llm = ScriptedLLM(respond)
    result = answer_questionnaire(
        QUESTIONNAIRES / "cdp-supply-chain.csv",
        [EVIDENCE],
        llm=llm,
    )
    by_id = {item.question_id: item for item in result.answers}
    assert by_id["C6.1"].status.value == "answered"
    assert by_id["C6.1"].answer == "4,280 tCO2e"
    assert by_id["C6.1"].citations
    assert by_id["C15.1"].status.value == "needs_input"
    assert by_id["C6.9"].status.value == "needs_input"
    assert by_id["C6.9"].answer is None
    dumped = json.dumps(result.model_dump(mode="json"))
    assert "10,430" not in dumped
    assert "10430" not in dumped
    called = " ".join(call[-1]["content"] for call in llm.calls)
    assert "biodiversity" not in called.casefold()
