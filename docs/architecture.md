# Architecture

esgq is a small pipeline with one public entry point, `answer_questionnaire`. The CLI and the MCP server both call it.

```text
questionnaire file ---- ingest ---- Questionnaire
evidence files/URLs --- ingest ---- Evidence documents
                                      |
                                      chunk
                                      |
                                      BM25 + overlap check
                                      |
                         no passage --+--> needs_input (model not called)
                                      |
                         passages ----+--> chat completion (JSON)
                                      |
                                      verbatim quote check
                                      answer-type check
                                      figure check
                                      |
                                      AnswerSet
                                      |
                                      CSV, XLSX, Markdown, or JSON
```

## Packages

| Module | Role |
| --- | --- |
| `esgq.ingest` | Questionnaire and evidence readers |
| `esgq.retrieve` | Chunking, BM25, and the evidence check |
| `esgq.llm` | The `LLMClient` protocol and the OpenAI-compatible HTTP client |
| `esgq.answer` | Prompt, JSON parsing, quote check, figure check |
| `esgq.export` | CSV, XLSX, Markdown, and JSON writers |
| `esgq.pipeline` | The functions callers should use |
| `esgq.cli` | The `esgq` command |
| `esgq.mcp_server` | The stdio MCP server |

## Model interface

`LLMClient` is a protocol with a `model` name and a `complete` method. `OpenAICompatibleClient` posts to `{base_url}/chat/completions`. A base URL without a path gets `/v1` appended. A URL that already ends in `/chat/completions` is trimmed back to the API root.

If the server rejects JSON response format with HTTP 400 or 422, the client retries once without that field. The prompt still asks for a JSON object.

Nothing in the client selects a hosted vendor. Tests use an in-memory client, not a network call.

## What is intentionally out of this version

- Embeddings and vector databases. The retriever interface is the `search_hits` function. A later retriever can sit beside BM25.
- OCR.
- A review UI. Exports are the review surface.
- Batching several questions into one model call. Separate calls keep citations tied to one question.
- Submitting anything to an external survey platform.
