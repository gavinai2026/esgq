# Quickstart

esgq drafts questionnaire answers from documents you already have. It cites a verbatim snippet for each draft and returns `needs_input` when the documents do not support an answer.

## 1. Install from a checkout

The package is not published to PyPI yet.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
esgq --version
```

## 2. Look at the fictional sample

`samples/` describes Northline Packaging Co. That company is not real. The numbers were invented for this repository. Do not send them to a customer or a survey platform.

Questionnaires:

- `samples/questionnaires/cdp-supply-chain.csv`
- `samples/questionnaires/ecovadis-style.xlsx`
- `samples/questionnaires/esrs-style.docx`
- `samples/questionnaires/customer-survey.txt`

Evidence:

- `samples/evidence/northline/`

Normalize a questionnaire if you want to see the internal schema:

```bash
esgq ingest samples/questionnaires/customer-survey.txt
```

## 3. Preview retrieval

```bash
esgq retrieve samples/questionnaires/cdp-supply-chain.csv \
  --evidence samples/evidence/northline
```

Each question is marked either "The model would be called" or "The model would not be called". The biodiversity question in the sample has no supporting passage, so a later answer run will not ask the model about it.

## 4. Configure a model

esgq talks to any server that implements `POST /v1/chat/completions`. You choose the host and the model name.

```bash
export ESGQ_BASE_URL=http://127.0.0.1:11434/v1
export ESGQ_MODEL=llama3.1
```

For llama.cpp's server, a typical root is `http://127.0.0.1:8080/v1`. Set `ESGQ_API_KEY` only if the server checks a bearer token. Prefer the environment variable over `--api-key`, because shell history keeps flags.

## 5. Draft answers

```bash
esgq answer samples/questionnaires/cdp-supply-chain.csv \
  --evidence samples/evidence/northline \
  --out answers.xlsx
```

Open the Citations sheet next to each answer. If you use `--strict`, the process exits with status 3 when any question is `needs_input`. That is a completed run, not a crash: the file is still written.

Other outputs:

```bash
esgq answer samples/questionnaires/cdp-supply-chain.csv \
  --evidence samples/evidence/northline \
  --out answers.md
```

## 6. Add a public page

```bash
esgq answer questionnaire.xlsx \
  --evidence ./docs \
  --url https://example.com/sustainability \
  --out answers.csv
```

Only `http` and `https` URLs are fetched. The page is read as HTML or, when the response is a PDF, as a PDF. Scripts in the page are not executed.

## What to expect from the sample

The inventory states Scope 1 emissions of 4,280 tCO2e for 2024, a market-based Scope 2 figure, a location-based Scope 2 figure, a partial Scope 3 total, and a reduction target that is not yet validated. A careful model can quote those sentences.

The pack does not contain a biodiversity assessment, a living wage assessment, reusable-packaging revenue, or a written sum of Scope 1 and market-based Scope 2. Those questions should come back as `needs_input`. If a model adds the two emissions figures together, esgq withholds the draft because that sum is not written in a citation.
