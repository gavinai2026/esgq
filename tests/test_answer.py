"""Grounded answering with a scripted model."""

from esgq.answer.engine import AnswerEngine
from esgq.models import AnswerStatus, AnswerType, EvidenceDocument, Question, Questionnaire
from tests.support import ScriptedLLM, draft

INVENTORY = (
    "Gross Scope 1 greenhouse gas emissions in 2024 were 4,280 tCO2e.\n\n"
    "Gross Scope 2 greenhouse gas emissions in 2024 were 6,150 tCO2e using the market-based method.\n\n"
    "The company prohibits child labor in its operations and in its supply chain."
)
QUOTE_SCOPE1 = "Gross Scope 1 greenhouse gas emissions in 2024 were 4,280 tCO2e."
QUOTE_LABOR = "The company prohibits child labor in its operations and in its supply chain."


def questionnaire(*questions: Question) -> Questionnaire:
    return Questionnaire(title="Test", source="memory", questions=list(questions))


def evidence() -> list[EvidenceDocument]:
    return [EvidenceDocument(source="ghg.md", title="Inventory", text=INVENTORY, kind="file")]


def ask(text: str, **kwargs: object) -> Question:
    payload = {"id": "q", "text": text}
    payload.update(kwargs)
    return Question(**payload)  # type: ignore[arg-type]


def test_no_evidence_does_not_call_the_model() -> None:
    llm = ScriptedLLM(draft(answer="invented"))
    engine = AnswerEngine(llm)
    result = engine.answer(
        questionnaire(ask("Has a biodiversity impact assessment been completed?", id="bio")),
        evidence(),
    )
    assert llm.calls == []
    answer = result.answers[0]
    assert answer.status == AnswerStatus.NEEDS_INPUT
    assert answer.answer is None
    assert answer.notes is not None
    assert "No supporting evidence" in answer.notes


def test_answered_when_the_quote_contains_the_figure() -> None:
    llm = ScriptedLLM(
        draft(
            answer="4,280 tCO2e",
            citations=[{"id": "e1", "quote": QUOTE_SCOPE1}],
        )
    )
    result = AnswerEngine(llm).answer(
        questionnaire(
            ask(
                "What were gross Scope 1 greenhouse gas emissions in 2024?",
                id="C6.1",
                answer_type=AnswerType.NUMBER,
                unit="tCO2e",
            )
        ),
        evidence(),
    )
    answer = result.answers[0]
    assert answer.status == AnswerStatus.ANSWERED
    assert answer.answer == "4,280 tCO2e"
    assert answer.citations[0].snippet == QUOTE_SCOPE1
    assert answer.citations[0].source == "ghg.md"
    assert answer.model == "mock-model"
    assert 0 < answer.confidence < 1
    assert llm.calls


def test_fabricated_sum_is_withheld() -> None:
    llm = ScriptedLLM(
        draft(
            answer="10,430 tCO2e",
            citations=[{"id": "e1", "quote": QUOTE_SCOPE1}],
        )
    )
    result = AnswerEngine(llm).answer(
        questionnaire(
            ask(
                "What is the sum of gross Scope 1 and market-based Scope 2 emissions?",
                id="C6.9",
                answer_type=AnswerType.NUMBER,
                unit="tCO2e",
            )
        ),
        evidence(),
    )
    answer = result.answers[0]
    assert answer.status == AnswerStatus.NEEDS_INPUT
    assert answer.answer is None
    dumped = result.model_dump_json()
    assert "10430" not in dumped
    assert "10,430" not in dumped
    assert answer.notes is not None
    assert "figure" in answer.notes


def test_paraphrased_quote_is_withheld() -> None:
    llm = ScriptedLLM(
        draft(
            answer="4,280 tCO2e",
            citations=[
                {
                    "id": "e1",
                    "quote": "The inventory says Scope 1 was about 4,280 tCO2e last year.",
                }
            ],
        )
    )
    result = AnswerEngine(llm).answer(
        questionnaire(ask("What were gross Scope 1 greenhouse gas emissions in 2024?", id="C6.1")),
        evidence(),
    )
    assert result.answers[0].status == AnswerStatus.NEEDS_INPUT
    assert result.answers[0].answer is None


def test_yes_no_is_canonical_and_json_fences_are_accepted() -> None:
    payload = "```json\n" + draft(answer="yes", citations=[{"id": "e1", "quote": QUOTE_LABOR}]) + "\n```"
    result = AnswerEngine(ScriptedLLM(payload)).answer(
        questionnaire(ask("Does the company prohibit child labor?", id="labor", answer_type=AnswerType.YES_NO)),
        evidence(),
    )
    assert result.answers[0].status == AnswerStatus.ANSWERED
    assert result.answers[0].answer == "Yes"


def test_invalid_json_does_not_keep_the_raw_text() -> None:
    llm = ScriptedLLM("Scope 1 was 99999 tCO2e, I am sure.")
    result = AnswerEngine(llm).answer(
        questionnaire(ask("What were gross Scope 1 greenhouse gas emissions in 2024?", id="C6.1")),
        evidence(),
    )
    assert result.answers[0].answer is None
    assert "99999" not in result.model_dump_json()


def test_choice_must_match() -> None:
    quote = "Gross Scope 2 greenhouse gas emissions in 2024 were 6,150 tCO2e using the market-based method."
    llm = ScriptedLLM(draft(answer="Both", citations=[{"id": "e1", "quote": quote}]))
    result = AnswerEngine(llm).answer(
        questionnaire(
            ask(
                "Which Scope 2 method is reported as 6,150 tCO2e?",
                id="method",
                answer_type=AnswerType.CHOICE,
                choices=["Market-based", "Location-based"],
            )
        ),
        evidence(),
    )
    assert result.answers[0].status == AnswerStatus.NEEDS_INPUT
    assert result.answers[0].answer is None
