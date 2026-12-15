# Configuration

esgq reads the endpoint from flags or from the environment. Flags win.

| Name | Flag | Required |
| --- | --- | --- |
| `ESGQ_BASE_URL` | `--base-url` | Yes, for `esgq answer` and the MCP answer tool |
| `ESGQ_MODEL` | `--model` | Yes, for those same commands |
| `ESGQ_API_KEY` | `--api-key` | No |

`esgq retrieve` and `esgq ingest` do not need an endpoint.

There is no default host. A URL with no path, such as `http://127.0.0.1:11434`, is treated as `http://127.0.0.1:11434/v1`. You can also pass a root that already ends in `/v1`.

`--timeout` is the chat request timeout in seconds. The default is 120. URL fetches use a separate 30 second timeout.

## Retrieval knobs

| Flag | Default | Meaning |
| --- | --- | --- |
| `--top-k` | 5 | Passages considered per question. Maximum 20. |
| `--min-overlap` | 0.2 | Minimum share of content terms for the usual evidence check. |

Lower `--min-overlap` when the preview shows relevant passages marked "below threshold". Raise it when unrelated passages are being sent to the model.

## Data leaving the machine

The question and the eligible passages are posted to `ESGQ_BASE_URL`. That includes numbers from your inventory. Choose an endpoint you are willing to send that text to. esgq does not phone home and does not add its own analytics.

Do not put API keys, customer secrets, or credentials inside questionnaire files or evidence files. The model sees that text, and exports can quote it.

## Exit status

| Code | Meaning |
| --- | --- |
| 0 | The command finished. Some answers may still be `needs_input`. |
| 1 | The command could not run: a bad file, a missing endpoint, or a failed request. |
| 3 | `esgq answer --strict`, and at least one question needs input. The output file is still written. |
