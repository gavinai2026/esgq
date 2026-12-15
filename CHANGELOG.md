# Changelog

The format is based on Keep a Changelog, and this project uses semantic versioning.

## 0.1.0 - 2026-12-14

First release of the library, CLI, and MCP server.

- Read questionnaires from CSV, XLSX, DOCX, Markdown, and plain text.
- Read evidence from PDF, DOCX, Markdown, HTML, text, CSV, XLSX, and public URLs.
- Draft one answer per question through any OpenAI-compatible chat endpoint, including local servers.
- Require a verbatim citation. Return `needs_input` when no passage matches, and withhold drafts that introduce figures the citation does not contain.
- Export CSV, XLSX, Markdown, and JSON.
- Ship a fictional sample company and sample questionnaires.
