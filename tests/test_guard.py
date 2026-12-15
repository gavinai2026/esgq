"""Number and quote checks."""

from esgq.answer.guard import (
    canonicalize_answer,
    extract_numbers,
    figures_supported,
    quote_is_verbatim,
)
from esgq.models import AnswerType, Question


def question(text: str, answer_type: AnswerType = AnswerType.TEXT, **kwargs: object) -> Question:
    data = {"id": "q1", "text": text, "answer_type": answer_type}
    data.update(kwargs)
    return Question(**data)  # type: ignore[arg-type]


def test_numbers_ignore_words_and_match_commas() -> None:
    assert extract_numbers("CO2 and tCO2e are units, Scope 1 is not a big figure") == {"1"}
    assert extract_numbers("ISO 14001 and 4,280 tCO2e and 12.50%") == {"14001", "4280", "12.5"}
    assert extract_numbers("10.0") == {"10"}


def test_verbatim_quote_ignores_case_and_whitespace() -> None:
    chunk = "Gross Scope 1 greenhouse gas emissions in 2024 were 4,280 tCO2e."
    assert quote_is_verbatim("  gross   scope 1 greenhouse gas emissions in 2024 were 4,280 tCO2e.", chunk)
    assert not quote_is_verbatim("4,280 tCO2e", chunk)
    assert not quote_is_verbatim("Gross Scope 1 greenhouse gas emissions were 9,999 tCO2e.", chunk)


def test_figure_must_appear_in_a_quote_or_the_question() -> None:
    asked = question("What were gross Scope 1 greenhouse gas emissions in 2024?")
    quote = "Gross Scope 1 greenhouse gas emissions in 2024 were 4,280 tCO2e."
    assert figures_supported("4,280 tCO2e", [quote], asked)
    assert figures_supported("4280", [quote], asked)
    assert not figures_supported("10,430 tCO2e", [quote], asked)


def test_yes_no_and_choice_shapes() -> None:
    yes_no = question("Does a policy exist?", AnswerType.YES_NO)
    assert canonicalize_answer("yes", yes_no) == "Yes"
    assert canonicalize_answer("maybe", yes_no) is None
    choice = question("Pick one", AnswerType.CHOICE, choices=["Market-based", "Location-based"])
    assert canonicalize_answer("market-based", choice) == "Market-based"
    assert canonicalize_answer("Both", choice) is None
    number = question("How many?", AnswerType.NUMBER)
    assert canonicalize_answer("about 640 people", number) == "about 640 people"
    assert canonicalize_answer("several", number) is None
