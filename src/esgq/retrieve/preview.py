"""Readable retrieval report that does not call a model."""

from esgq.models import Question, Questionnaire
from esgq.retrieve.select import Hit


def format_preview(questionnaire: Questionnaire, rows: list[tuple[Question, list[Hit]]]) -> str:
    """Render one block per question."""

    title = questionnaire.title or questionnaire.source
    lines = [f"# Retrieval preview: {title}", ""]
    for question, hits in rows:
        lines.extend(_question_block(question, hits))
    return "\n".join(lines).rstrip() + "\n"


def _question_block(question: Question, hits: list[Hit]) -> list[str]:
    question_id = question.id
    text = question.text
    support = max((hit.support for hit in hits), default=0.0)
    kept = [hit for hit in hits if hit.kept]
    shared: list[str] = []
    for hit in kept or hits[:1]:
        for term in hit.shared:
            if term not in shared:
                shared.append(term)
    state = "The model would be called." if kept else "No evidence passed the check. The model would not be called."
    lines = [
        f"## {question_id}",
        "",
        text,
        "",
        f"Support: {support:.2f}. Shared terms: {', '.join(shared) if shared else 'none'}. {state}",
        "",
    ]
    if not hits:
        return lines
    for hit in hits:
        flag = "keep" if hit.kept else "below threshold"
        page = f" page {hit.chunk.page}" if hit.chunk.page else ""
        snippet = _window(hit.chunk.text, hit.shared)
        lines.append(f"- ({flag}) {hit.chunk.source}{page}: {snippet}")
    lines.append("")
    return lines


def _window(text: str, hints: tuple[str, ...], limit: int = 240) -> str:
    """Show the part of a passage that contains a shared term, not only its opening."""

    flat = " ".join(text.split())
    if len(flat) <= limit:
        return flat
    lowered = flat.casefold()
    positions = [lowered.find(hint.casefold()) for hint in hints if len(hint) >= 4]
    positions = [position for position in positions if position >= 0]
    if not positions:
        return flat[: limit - 3] + "..."
    start = max(0, min(positions) - 60)
    end = min(len(flat), start + limit)
    window = flat[start:end]
    if start > 0:
        window = "..." + window
    if end < len(flat):
        window = window + "..."
    return window
