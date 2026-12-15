# MCP server

`esgq serve`, also available as `esgq-mcp`, runs a Model Context Protocol server on standard input and output. It exposes the same pipeline as the CLI.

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

Prefer `ESGQ_API_KEY` in the environment. The answer tool also accepts `api_key`, but that value can end up in client logs.

## Tools

### `ingest_questionnaire`

| Argument | Meaning |
| --- | --- |
| `path` | CSV, XLSX, DOCX, Markdown, or text file |

Returns the normalized questionnaire as JSON.

### `retrieve_evidence`

| Argument | Meaning |
| --- | --- |
| `questionnaire_path` | Questionnaire file |
| `evidence_paths` | Files or directories |
| `urls` | Optional public URLs |
| `top_k` | Optional, default 5 |
| `min_overlap` | Optional, default 0.2 |

Returns the same preview as `esgq retrieve`. It does not call a model.

### `answer_questionnaire`

Same path and retrieval arguments as `retrieve_evidence`, plus `base_url`, `model`, `api_key`, and `timeout`. Returns an answer set as JSON. Questions with no evidence are `needs_input`. Figures that are not in a verbatim quote are withheld.

### `export_answer_set`

| Argument | Meaning |
| --- | --- |
| `answers_json` | JSON from `answer_questionnaire` |
| `out_path` | Destination. `.csv`, `.xlsx`, `.md`, and `.json` are accepted. |

## Errors

A missing file, a refused URL, or a missing endpoint is a tool error. The server does not fill in a guessed answer when a tool fails.
