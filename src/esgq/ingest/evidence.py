"""Load evidence from local files and optional public URLs."""

import csv
import io
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol
from urllib.parse import urlparse

import httpx
from bs4 import BeautifulSoup
from docx import Document
from openpyxl import load_workbook
from pypdf import PdfReader

from esgq.errors import IngestError
from esgq.ingest.paths import display_path
from esgq.ingest.textutil import clean_text, decode_bytes
from esgq.models import EvidenceDocument, PageText

FILE_SUFFIXES = {".pdf", ".docx", ".md", ".markdown", ".html", ".htm", ".txt", ".csv", ".xlsx"}
MAX_FILE_BYTES = 20_000_000
MAX_URL_BYTES = 5_000_000
USER_AGENT = "esgq/0.1"


@dataclass(frozen=True)
class FetchResponse:
    """Bytes fetched from one URL."""

    url: str
    content: bytes
    content_type: str


class Fetcher(Protocol):
    """Something that can download a public URL."""

    def fetch(self, url: str) -> FetchResponse:
        """Return the response body."""


@dataclass
class EvidenceBundle:
    """Documents that were read, plus warnings that did not stop the run."""

    documents: list[EvidenceDocument]
    warnings: list[str]


class UrlFetcher:
    """Download http and https URLs. JavaScript is not executed."""

    def __init__(self, client: httpx.Client | None = None) -> None:
        self._client = client or httpx.Client(
            timeout=30,
            follow_redirects=True,
            headers={"User-Agent": USER_AGENT},
        )
        self._owns = client is None

    def close(self) -> None:
        if self._owns:
            self._client.close()

    def __enter__(self) -> "UrlFetcher":
        return self

    def __exit__(self, *_exc: object) -> None:
        self.close()

    def fetch(self, url: str) -> FetchResponse:
        parsed = urlparse(url)
        if parsed.scheme not in {"http", "https"}:
            raise IngestError(f"Only http and https URLs are supported: {url}")
        try:
            response = self._client.get(url)
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise IngestError(f"Could not fetch {url}.") from exc
        content = response.content
        if len(content) > MAX_URL_BYTES:
            raise IngestError(f"{url} is larger than {MAX_URL_BYTES} bytes.")
        content_type = response.headers.get("content-type", "")
        return FetchResponse(url=str(response.url), content=content, content_type=content_type)


def load_evidence(
    paths: list[Path] | None = None,
    urls: list[str] | None = None,
    *,
    fetcher: Fetcher | None = None,
) -> EvidenceBundle:
    """Read every supported file under the given paths, then any URLs."""

    documents: list[EvidenceDocument] = []
    warnings: list[str] = []
    seen: set[str] = set()
    for path in paths or []:
        for file_path in _iter_files(path):
            document, warning = _read_file(file_path)
            if warning:
                warnings.append(warning)
            if document is None or document.source in seen:
                continue
            seen.add(document.source)
            documents.append(document)
    if urls:
        own_fetcher = fetcher is None
        active = fetcher if fetcher is not None else UrlFetcher()
        try:
            for url in urls:
                document = _read_url(url, active)
                if document.source in seen:
                    continue
                seen.add(document.source)
                documents.append(document)
        finally:
            if own_fetcher and isinstance(active, UrlFetcher):
                active.close()
    if not documents:
        warnings.append("No evidence documents were found.")
    return EvidenceBundle(documents=documents, warnings=warnings)


def _iter_files(path: Path) -> list[Path]:
    source = path.expanduser()
    if not source.exists():
        raise IngestError(f"Evidence path not found: {path}")
    if source.is_file():
        return [source]
    if not source.is_dir():
        raise IngestError(f"Evidence path is not a file or directory: {path}")
    files: list[Path] = []
    for candidate in sorted(source.rglob("*")):
        if not candidate.is_file():
            continue
        if any(part.startswith(".") for part in candidate.relative_to(source).parts):
            continue
        if candidate.suffix.lower() not in FILE_SUFFIXES:
            continue
        files.append(candidate)
    return files


def _read_file(path: Path) -> tuple[EvidenceDocument | None, str | None]:
    shown = display_path(path)
    size = path.stat().st_size
    if size > MAX_FILE_BYTES:
        raise IngestError(f"{shown} is larger than {MAX_FILE_BYTES} bytes.")
    suffix = path.suffix.lower()
    if suffix not in FILE_SUFFIXES:
        raise IngestError(
            f"Unsupported evidence format '{suffix or path.name}'. Use PDF, DOCX, Markdown, HTML, text, CSV, or XLSX."
        )
    if suffix == ".pdf":
        return _pdf_file(path, shown)
    if suffix == ".docx":
        text = _docx_text(path)
    elif suffix in {".html", ".htm"}:
        text = _html_text(path.read_bytes())
    elif suffix == ".csv":
        text = _csv_text(decode_bytes(path.read_bytes(), source=shown))
    elif suffix == ".xlsx":
        text = _xlsx_text(path)
    else:
        text = decode_bytes(path.read_bytes(), source=shown)
    cleaned = clean_text(text)
    if cleaned == "":
        return None, f"No text extracted from {shown}."
    return (
        EvidenceDocument(source=shown, title=_title_from_text(cleaned, path.stem), text=cleaned, kind="file"),
        None,
    )


def _pdf_file(path: Path, shown: str) -> tuple[EvidenceDocument | None, str | None]:
    pages = _pdf_pages(path.read_bytes(), shown)
    if not pages:
        return None, (f"No text extracted from {shown}. It may be a scanned file. esgq does not OCR in this version.")
    text = "\n\n".join(page.text for page in pages)
    return (
        EvidenceDocument(
            source=shown,
            title=path.stem,
            text=text,
            kind="file",
            pages=pages,
        ),
        None,
    )


def _pdf_pages(data: bytes, shown: str) -> list[PageText]:
    try:
        reader = PdfReader(io.BytesIO(data))
    except Exception as exc:
        raise IngestError(f"Could not read PDF {shown}.") from exc
    if reader.is_encrypted:
        try:
            reader.decrypt("")
        except Exception as exc:
            raise IngestError(f"{shown} is an encrypted PDF. esgq cannot read it.") from exc
    pages: list[PageText] = []
    for number, page in enumerate(reader.pages, start=1):
        extracted = page.extract_text() or ""
        cleaned = clean_text(extracted)
        if cleaned:
            pages.append(PageText(number=number, text=cleaned))
    return pages


def _docx_text(path: Path) -> str:
    document = Document(str(path))
    parts = [paragraph.text for paragraph in document.paragraphs]
    for table in document.tables:
        for row in table.rows:
            cells = [cell.text.strip() for cell in row.cells]
            if any(cells):
                parts.append(" | ".join(cells))
    return "\n".join(parts)


def _html_text(data: bytes) -> str:
    soup = BeautifulSoup(data, "html.parser")
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()
    return soup.get_text("\n")


def _csv_text(text: str) -> str:
    try:
        dialect = csv.Sniffer().sniff(text[:4096], delimiters=",;\t")
    except csv.Error:
        dialect = csv.excel
    rows = csv.reader(io.StringIO(text), dialect)
    lines: list[str] = []
    for row in rows:
        if any(cell.strip() for cell in row):
            lines.append(" | ".join(cell.strip() for cell in row))
    return "\n".join(lines)


def _xlsx_text(path: Path) -> str:
    workbook = load_workbook(path, data_only=True, read_only=True)
    parts: list[str] = []
    try:
        for sheet in workbook.worksheets:
            parts.append(f"# {sheet.title}")
            for row in sheet.iter_rows(values_only=True):
                cells = ["" if cell is None else str(cell).strip() for cell in row]
                if any(cells):
                    parts.append(" | ".join(cells))
    finally:
        workbook.close()
    return "\n".join(parts)


def _read_url(url: str, fetcher: Fetcher) -> EvidenceDocument:
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"}:
        raise IngestError(f"Only http and https URLs are supported: {url}")
    fetched = fetcher.fetch(url)
    content_type = fetched.content_type.split(";", 1)[0].strip().lower()
    path = urlparse(fetched.url).path.lower()
    if "pdf" in content_type or path.endswith(".pdf"):
        pages = _pdf_pages(fetched.content, fetched.url)
        if not pages:
            raise IngestError(f"No text extracted from {fetched.url}.")
        return EvidenceDocument(
            source=fetched.url,
            title=Path(path).stem or fetched.url,
            text="\n\n".join(page.text for page in pages),
            kind="url",
            pages=pages,
        )
    if "html" in content_type or path.endswith((".html", ".htm")):
        text = clean_text(_html_text(fetched.content))
    else:
        text = clean_text(decode_bytes(fetched.content, source=fetched.url))
    if text == "":
        raise IngestError(f"No text extracted from {fetched.url}.")
    return EvidenceDocument(
        source=fetched.url,
        title=_title_from_text(text, fetched.url),
        text=text,
        kind="url",
    )


def _title_from_text(text: str, fallback: str) -> str:
    first = text.splitlines()[0].strip("# ").strip()
    if first and len(first) <= 120:
        return first
    return fallback
