# esgq

esgq drafts answers to supplier ESG and carbon questionnaires from your own source documents. Every drafted answer carries a citation: a file or URL, and a verbatim snippet. If the documents do not support an answer, the status is `needs_input`. esgq does not invent figures, and it does not calculate a new number from other numbers.

Answers are drafts for a person to review before they are sent to a customer or entered in a survey. esgq does not submit questionnaires to CDP, EcoVadis, or anyone else, and it is not affiliated with those organizations.

The package is not on PyPI yet. Install it from a checkout.

## Install

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

You need Python 3.11 or newer.

## Quickstart

The `samples/` folder is fictional and lives in the git repository. It is not copied into the installed package. Northline Packaging Co. is not a real company.

Preview which passages would be used. This does not call a model:

```bash
esgq retrieve samples/questionnaires/cdp-supply-chain.csv \
  --evidence samples/evidence/northline
```

Point esgq at any OpenAI-compatible chat server, including a local one:

```bash
export ESGQ_BASE_URL=http://127.0.0.1:11434/v1
export ESGQ_MODEL=llama3.1
# Set ESGQ_API_KEY only when the server requires a bearer token.

esgq answer samples/questionnaires/cdp-supply-chain.csv \
  --evidence samples/evidence/northline \
  --out answers.xlsx
```

`answers.xlsx` has an Answers sheet and a Citations sheet. Use `.csv`, `.md`, or `.json` for the other exporters. Questions the sample pack cannot support, including biodiversity and the sum of Scope 1 and Scope 2, come back as `needs_input`.

More detail is in [docs/quickstart.md](docs/quickstart.md).

## What a run does

1. Read the questionnaire from CSV, XLSX, DOCX, Markdown, or plain text.
2. Read evidence from local PDF, DOCX, Markdown, HTML, text, CSV, and XLSX files, plus optional public `http` and `https` URLs.
3. Retrieve passages with BM25 and a term-overlap check.
4. Ask the model only when a passage clears that check. The model must quote a verbatim span.
5. Drop the draft when a quote is not verbatim, the answer shape is wrong, or a figure is not in the quote or the question.

The overlap rule, the quote rule, and the confidence formula are in [docs/grounding.md](docs/grounding.md).

## Commands

```bash
esgq ingest questionnaire.xlsx
esgq retrieve questionnaire.xlsx --evidence ./docs --url https://example.com/report
esgq answer questionnaire.xlsx --evidence ./docs --out answers.xlsx
esgq schema questions
esgq schema answers
esgq serve
```

`--evidence` and `--url` can be repeated. `--strict` exits with status 3 when any question needs input. `esgq retrieve` is the way to inspect grounding before you spend a model call.

## MCP

`esgq serve` speaks the Model Context Protocol on stdio. A client config looks like this:

```json
{
  "mcpServers": {
    "esgq": {
      "command": "esgq",
      "args": ["serve"],
      "env": {
        "ESGQ_BASE_URL": "http://127.0.0.1:11434/v1",
        "ESGQ_MODEL": "llama3.1"
      }
    }
  }
}
```

The tools are `ingest_questionnaire`, `retrieve_evidence`, `answer_questionnaire`, and `export_answer_set`. See [docs/mcp.md](docs/mcp.md).

## Configuration

| Variable | Meaning |
| --- | --- |
| `ESGQ_BASE_URL` | API root, usually ending in `/v1` |
| `ESGQ_MODEL` | Model name the server expects |
| `ESGQ_API_KEY` | Optional bearer token |

Flags `--base-url`, `--model`, and `--api-key` override the variables. There is no default vendor and no default model. Local examples:

```bash
# Ollama
export ESGQ_BASE_URL=http://127.0.0.1:11434/v1
export ESGQ_MODEL=llama3.1

# llama.cpp server
export ESGQ_BASE_URL=http://127.0.0.1:8080/v1
export ESGQ_MODEL=local
```

Evidence text is sent to whatever endpoint you configure. esgq does not add telemetry. See [docs/configuration.md](docs/configuration.md).

## Library

```python
from esgq import answer_questionnaire, load_evidence, load_questionnaire
from esgq.llm import OpenAICompatibleClient

questionnaire = load_questionnaire("questionnaire.xlsx")
with OpenAICompatibleClient(base_url="http://127.0.0.1:11434/v1", model="llama3.1") as llm:
    answers = answer_questionnaire(questionnaire, ["docs"], llm=llm)
```

## Limits in this version

- No OCR. A scanned PDF with no text layer produces a warning and no evidence.
- Web pages are fetched as HTML. JavaScript is not run.
- Retrieval is lexical. A paraphrase that shares no words with the documents can be missed. Lower `--min-overlap` to keep more passages.
- Qualitative mistakes are still possible. Read the citation. Numeric claims that are not in the citation are removed.
- One model call per question that has evidence.

## Development

```bash
pip install -e ".[dev]"
ruff check .
ruff format --check .
mypy
pytest
```

See [CONTRIBUTING.md](CONTRIBUTING.md). Version history is in [CHANGELOG.md](CHANGELOG.md). Publishing steps, including the PyPI name to re-check, are in [docs/publishing.md](docs/publishing.md).

## License

MIT. See [LICENSE](LICENSE).
