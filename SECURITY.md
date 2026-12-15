# Security policy

## Supported versions

| Version | Status |
| --- | --- |
| 0.1.x | Supported while it is the current release line |

## What to know before you report a bug

esgq sends question text and evidence excerpts to the language model endpoint you configure. That is expected. A report about "my documents were sent to my own model server" is not a vulnerability.

esgq does not run its own telemetry.

Do not include API keys, customer data, or real questionnaire answers in a public issue.

## Reporting a vulnerability

This repository does not yet publish a private security contact. Until it does, do not open a public issue for an undisclosed vulnerability, and do not include exploit details in a pull request.

Maintainers should add one of the following before the first public release, and then replace this section:

- A GitHub private vulnerability report, once the repository is public and that feature is enabled
- An email address that is monitored

Please allow time for a response before any public write-up. A reasonable first wait is 90 days, unless the issue is already being exploited.

## Scope

In scope:

- The Python package, CLI, and MCP server in this repository
- Path handling, URL fetching, and cases where the tool presents fabricated figures as cited answers

Out of scope:

- A model that misreads a real quotation. The citation is there so a person can check it. See `docs/grounding.md`.
- The security of a third-party model server you choose to call
- Vulnerabilities in dependencies that do not affect this package's behavior, unless you can show a path through esgq
