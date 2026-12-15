# Questionnaire format

esgq reads CSV, XLSX, DOCX, Markdown, and plain text into one schema.

Each question has:

| Field | Meaning |
| --- | --- |
| `id` | Stable id. Generated as `q001` when the file has none. |
| `text` | The question. |
| `section` | Optional grouping. |
| `guidance` | Instructions that travel with the question. |
| `answer_type` | `text`, `number`, `yes_no`, `choice`, `multi_choice`, `date`, or `percent`. |
| `unit` | Optional unit, such as `tCO2e`. |
| `choices` | Allowed values for `choice` and `multi_choice`. |
| `required` | Defaults to true. |
| `framework` | Free label such as `CDP-style` or `custom`. |
| `topic` | Free label such as `climate`. |
| `parent_id` | Optional parent question id. |

`esgq schema questions` prints the JSON Schema.

## CSV and XLSX

The header row must include a question column. These names are accepted, in any case, with spaces or underscores:

- id: `id`, `question_id`, `qid`, `code`
- text: `question`, `question_text`, `text`, `prompt`
- section: `section`, `category`, `theme`, `group`
- guidance: `guidance`, `help`, `help_text`, `instructions`, `hint`
- answer type: `answer_type`, `type`, `response_type`
- choices: `choices`, `options`, `allowed_values`
- plus `unit`, `required`, `framework`, `standard`, `topic`, `parent_id`

Choices are split on `|` or `;`. Required accepts yes/no, true/false, and 1/0. A CSV may use commas, semicolons, or tabs. Comment lines that start with `#` are skipped. `# title:` and `# framework:` set the document title and default framework.

In a workbook, a sheet named Questions, Questionnaire, or Survey is preferred. Otherwise the first sheet with a question column is used.

If the file name contains `cdp`, `ecovadis`, `esrs`, or `csrd`, that style is the default framework when a row does not set one. A value in the file wins.

## DOCX

A table with a question header is read like a spreadsheet. If any such table exists, paragraph text is not also parsed.

Otherwise headings become sections, and these lines become questions:

- `1. What is the reporting year?`
- `Q1. What is the reporting year?`
- `C6.1 What were gross Scope 1 emissions?`
- a heading or line that ends with `?`

Lines under a question are guidance, unless they are fields:

```text
Type: number
Unit: tCO2e
Guidance: Do not include offsets.
Choices: Market-based | Location-based
Required: yes
```

## Markdown and plain text

The same rules as DOCX paragraphs apply. A Markdown table with a question header is read as a table. A leading `Title:` or `Framework:` line sets document metadata.

```text
Title: Customer sustainability survey
Framework: custom

# Climate

Q1. What were gross Scope 1 greenhouse gas emissions in 2024?
Type: number
Unit: tCO2e
```
