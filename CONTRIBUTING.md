# Contributing

Thanks for helping esgq stay boring in the right way: answers come from documents, and missing numbers stay missing.

## Setup

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

Checks:

```bash
ruff check .
ruff format --check .
mypy
pytest
```

`make lint` and `make test` run the same commands when `make` is available.

## Pull requests

- Keep the change focused.
- Add or update a test when behavior changes. Tests must not call a live model. Use `tests/support.py` `ScriptedLLM`.
- Do not add network calls to the default test run.
- If you change grounding, confidence, or the questionnaire schema, update `docs/` in the same change.
- Do not add badges for services this repository does not run.
- Sample data stays fictional. Do not replace Northline Packaging Co. with a real company's figures or text.

## Sample binaries

`samples/questionnaires/ecovadis-style.xlsx`, `samples/questionnaires/esrs-style.docx`, and `samples/evidence/northline/ghg-inventory-2024.pdf` are produced by:

```bash
python scripts/build_sample_files.py
```

Commit the regenerated files with the script change.

## Design constraints

- The model client stays OpenAI-compatible and vendor-neutral. Do not hard-code a hosted provider.
- If evidence does not support an answer, return `needs_input`.
- Do not store a drafted answer that failed the quote check, the type check, or the figure check.
- Do not compute a figure that is not written in the evidence.
