"""Token helpers for BM25 and the evidence check."""

import re

_TOKEN = re.compile(r"[a-z0-9]+", re.IGNORECASE)

# Words that rarely distinguish one evidence passage from another.
STOP = frozenset(
    """
    a an the of to and or for in on at by from with as is are was were be been being
    this that those these it its their our your you we they them if then than into
    over under about across per via not no yes do does did done have has had
    will would can could should may might must shall
    """.split()
)

# Question wording that should not dilute the overlap score.
GENERIC = frozenset(
    """
    reporting report reported reports year years metric tons tonne tonnes equivalent
    gross global company please describe provide including include includes method
    methods based using used total value chain operational operations written
    approved management during state share percentage percent number numbers
    completed complete what were when where which about your have been with from
    this that into across under over within without their there other another
    operating sites site status whether information detail details following
    questionnaire response responses answer answers question questions supply
    supplier suppliers customer customers calendar annual annually
    """.split()
)


def tokenize(text: str) -> list[str]:
    """Lowercase word tokens with stopwords removed, for BM25."""

    return [token.lower() for token in _TOKEN.findall(text) if len(token) > 1 and token.lower() not in STOP]


def content_terms(text: str) -> set[str]:
    """Terms used to decide whether a passage is about the question.

    Numbers of at least two digits are kept. Single digits are ignored because
    they show up in almost every numbered question. Generic survey wording is
    ignored so a long question can still match a short inventory sentence.
    """

    terms: set[str] = set()
    for token in _TOKEN.findall(text):
        lowered = token.lower()
        if lowered.isdigit():
            if len(lowered) >= 2:
                terms.add(lowered)
            continue
        if len(lowered) >= 4 and lowered not in STOP and lowered not in GENERIC:
            terms.add(lowered)
    return terms
