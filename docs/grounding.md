# Grounding

esgq is a drafter with a few hard checks. It is not a guarantee that a qualitative sentence is fair. A person still has to read the citation before the answer is submitted.

## When the model is not called

Each question is turned into a query from its text, guidance, section, topic, unit, and choices. Passages are scored with BM25. A passage is eligible only when it also shares distinctive terms with the question:

- at least two shared content terms, and an overlap of at least `--min-overlap` (default 0.2), or
- one shared term that is a number or at least 8 characters, with a small overlap

Content terms drop very common survey words such as "company", "reporting", and "year", so a long question can still match a short inventory sentence. Single digits are ignored because they show up in almost every numbered question.

If no passage qualifies, the status is `needs_input`, confidence is low, and the model is not called. `esgq retrieve` shows this decision before you spend a request.

## What the model must return

The model sees the question and the eligible passages, labeled `e1`, `e2`, and so on. It must return JSON:

```json
{
  "status": "answered",
  "answer": "4,280 tCO2e",
  "confidence": 0.8,
  "citations": [
    {
      "id": "e1",
      "quote": "Gross Scope 1 greenhouse gas emissions in 2024 were 4,280 tCO2e."
    }
  ],
  "notes": null
}
```

A quote is accepted only when, after case and whitespace are normalized, it is a contiguous span of at least 20 characters from that passage. A paraphrase is rejected. The drafted answer is then discarded and the status becomes `needs_input`. The rejected answer text is not stored.

## Figures

Every number in an accepted answer must appear in a quote or in the question text. `4,280`, `4280`, and `4280.0` are treated as the same number. Trailing zeros after the decimal point are ignored. Percent signs are ignored, so `46%` matches `46`.

esgq does not add, ratio, or round. If Scope 1 and Scope 2 are both in the documents but their sum is not written down, a draft that states the sum is withheld. Put a calculated workbook in the evidence folder if you want that figure to be citable.

Years and other numbers that are already in the question may be repeated.

## Answer shape

- `yes_no` must be yes or no. It is stored as `Yes` or `No`.
- `choice` must be one of the listed choices.
- `multi_choice` must be a `;` or `|` separated subset of the choices.
- `number` and `percent` must contain a number.
- `date` must contain a four-digit year.

A draft that fails the shape check is withheld.

## Confidence

Confidence is about the drafted answer, not about the company.

For an accepted answer, esgq blends three signals and keeps the result between 0.05 and 0.95:

```text
0.45 * model confidence + 0.40 * term overlap + 0.15 * citation signal
```

The citation signal is 0.5 for one citation and 1 for two or more. A missing model confidence is treated as 0.5. Values the model reports between 1 and 100 are read as percentages.

For `needs_input`, confidence is `min(0.34, overlap * 0.5)`. `evidence_support` still records the overlap so you can see whether the documents were close.

## What these checks do not catch

A model can quote a real sentence and still misstate it, for example by answering "Yes" when the sentence says a target is not yet validated. The citation is stored beside the answer so a reviewer can see the sentence. esgq does not try to be a second model that judges tone or negation.

If the model puts an unsupported number in its notes, those notes are replaced with a fixed sentence. The number is not copied into the export.
