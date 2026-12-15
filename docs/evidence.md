# Evidence

Evidence is the only source esgq is allowed to use. If a fact is not in these files or URLs, the answer is `needs_input`.

## Local files

`--evidence` accepts a file or a directory. Directories are walked recursively. Hidden files and directories are skipped. These suffixes are read:

| Suffix | Treatment |
| --- | --- |
| `.pdf` | Text per page, so citations can include a page number. No OCR. |
| `.docx` | Paragraphs and table cells. |
| `.md`, `.markdown`, `.txt` | UTF-8, with a Windows-1252 fallback. |
| `.html`, `.htm` | Visible text. `script`, `style`, and `noscript` tags are dropped. |
| `.csv` | Rows joined into lines. |
| `.xlsx` | Each sheet, cells joined into lines. |

Files larger than 20 MB are rejected. A PDF or page with no extractable text is skipped with a warning.

## URLs

`--url` fetches `http` and `https` only. The client does not run JavaScript. Responses larger than 5 MB are rejected. HTML and PDF are detected from the content type or the path. Anything else is decoded as text.

The user agent is `esgq/0.1`.

## How text is cut up

Documents are split into passages of about 900 characters, with a short overlap. PDF pages are split on their own so a citation does not point at the wrong page. The model sees those passages, not the whole file, and must quote a contiguous span from one of them.

## What not to put in the folder

Do not rely on a README inside the evidence directory to "explain" missing topics. esgq will retrieve that README like any other Markdown file. If you want a question to come back as `needs_input`, the words that identify it should be absent, not discussed.

The sample pack repeats a fictional banner in each file so a citation from the sample cannot be mistaken for a real disclosure.
