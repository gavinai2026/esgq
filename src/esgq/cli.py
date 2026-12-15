"""Command line interface."""

import json
import logging
from collections.abc import Callable
from pathlib import Path
from typing import Annotated

import typer

from esgq import __version__
from esgq.config import resolve_llm_settings
from esgq.errors import ESGQError
from esgq.export.writers import export_answers, progress_line, summary
from esgq.ingest.questionnaire import load_questionnaire
from esgq.llm.openai_compat import OpenAICompatibleClient
from esgq.models import Answer, AnswerSet, Questionnaire
from esgq.pipeline import answer_questionnaire, preview_retrieval
from esgq.retrieve.select import DEFAULT_MIN_OVERLAP, DEFAULT_TOP_K

app = typer.Typer(
    name="esgq",
    help="Draft cited answers to supplier ESG questionnaires from source documents.",
    no_args_is_help=True,
    add_completion=False,
)


def version_callback(value: bool) -> None:
    if value:
        typer.echo(__version__)
        raise typer.Exit()


@app.callback()
def main_callback(
    version: Annotated[
        bool,
        typer.Option("--version", callback=version_callback, is_eager=True, help="Print the version and exit."),
    ] = False,
) -> None:
    """Draft cited answers from source documents. Figures without a citation are withheld."""


@app.command()
def ingest(
    questionnaire: Annotated[
        Path,
        typer.Argument(exists=True, dir_okay=False, readable=True, help="CSV, XLSX, DOCX, Markdown, or text file."),
    ],
    out: Annotated[
        Path | None,
        typer.Option("--out", "-o", help="Write normalized JSON here. Defaults to stdout."),
    ] = None,
) -> None:
    """Normalize a questionnaire to JSON."""

    _guard(lambda: _ingest(questionnaire, out))


@app.command()
def retrieve(
    questionnaire: Annotated[Path, typer.Argument(exists=True, dir_okay=False, readable=True)],
    evidence: Annotated[
        list[Path] | None,
        typer.Option(
            "--evidence",
            "-e",
            exists=True,
            readable=True,
            help="Evidence file or directory. Repeat to add more.",
        ),
    ] = None,
    url: Annotated[list[str] | None, typer.Option("--url", help="Public evidence URL. Repeat to add more.")] = None,
    out: Annotated[Path | None, typer.Option("--out", "-o", help="Write the preview to a file.")] = None,
    top_k: Annotated[int, typer.Option("--top-k", help="Passages to show per question.")] = DEFAULT_TOP_K,
    min_overlap: Annotated[
        float,
        typer.Option("--min-overlap", help="Minimum term overlap before a passage can support an answer."),
    ] = DEFAULT_MIN_OVERLAP,
    verbose: Annotated[bool, typer.Option("--verbose", help="Log more detail.")] = False,
) -> None:
    """Show which evidence would be used. Does not call a model."""

    _configure_logging(verbose)
    _guard(
        lambda: _retrieve(
            questionnaire,
            evidence or [],
            url or [],
            out,
            top_k,
            min_overlap,
        )
    )


@app.command()
def answer(
    questionnaire: Annotated[Path, typer.Argument(exists=True, dir_okay=False, readable=True)],
    out: Annotated[Path, typer.Option("--out", "-o", help="CSV, XLSX, Markdown, or JSON output.")],
    evidence: Annotated[
        list[Path] | None,
        typer.Option(
            "--evidence",
            "-e",
            exists=True,
            readable=True,
            help="Evidence file or directory. Repeat to add more.",
        ),
    ] = None,
    url: Annotated[list[str] | None, typer.Option("--url", help="Public evidence URL. Repeat to add more.")] = None,
    base_url: Annotated[
        str | None,
        typer.Option("--base-url", help="OpenAI-compatible API root. Or set ESGQ_BASE_URL."),
    ] = None,
    model: Annotated[str | None, typer.Option("--model", help="Model name. Or set ESGQ_MODEL.")] = None,
    api_key: Annotated[
        str | None,
        typer.Option("--api-key", help="Bearer token. Prefer ESGQ_API_KEY so it stays out of shell history."),
    ] = None,
    timeout: Annotated[float, typer.Option("--timeout", help="LLM request timeout in seconds.")] = 120,
    top_k: Annotated[int, typer.Option("--top-k", help="Passages sent to the model per question.")] = DEFAULT_TOP_K,
    min_overlap: Annotated[float, typer.Option("--min-overlap")] = DEFAULT_MIN_OVERLAP,
    strict: Annotated[bool, typer.Option("--strict", help="Exit with status 3 when any question needs input.")] = False,
    quiet: Annotated[bool, typer.Option("--quiet", help="Print only the summary.")] = False,
    verbose: Annotated[bool, typer.Option("--verbose")] = False,
) -> None:
    """Draft cited answers. A question with no evidence returns needs_input."""

    _configure_logging(verbose)
    _guard(
        lambda: _answer(
            questionnaire,
            out,
            evidence or [],
            url or [],
            base_url,
            model,
            api_key,
            timeout,
            top_k,
            min_overlap,
            strict,
            quiet,
        )
    )


@app.command()
def schema(
    kind: Annotated[str, typer.Argument(help="questions or answers")],
) -> None:
    """Print the JSON Schema for the questionnaire or the answer set."""

    _guard(lambda: _schema(kind))


@app.command()
def serve() -> None:
    """Run the MCP server on standard input and output."""

    from esgq.mcp_server import main as serve_main

    serve_main()


def build_llm(
    *,
    base_url: str | None,
    model: str | None,
    api_key: str | None,
    timeout: float,
) -> OpenAICompatibleClient:
    """Build the chat client from flags and environment variables."""

    settings = resolve_llm_settings(base_url=base_url, model=model, api_key=api_key, timeout=timeout)
    return OpenAICompatibleClient(
        base_url=settings.base_url,
        model=settings.model,
        api_key=settings.api_key,
        timeout=settings.timeout,
    )


def main() -> None:
    app()


def _ingest(questionnaire: Path, out: Path | None) -> None:
    loaded = load_questionnaire(questionnaire)
    payload = loaded.model_dump_json(indent=2) + "\n"
    if out is None:
        typer.echo(payload, nl=False)
        return
    out.expanduser().write_text(payload, encoding="utf-8")
    typer.echo(f"Wrote {len(loaded.questions)} questions to {out}")


def _retrieve(
    questionnaire: Path,
    evidence: list[Path],
    urls: list[str],
    out: Path | None,
    top_k: int,
    min_overlap: float,
) -> None:
    text = preview_retrieval(questionnaire, evidence, urls=urls, top_k=top_k, min_overlap=min_overlap)
    if out is None:
        typer.echo(text, nl=False)
        return
    out.expanduser().write_text(text, encoding="utf-8")
    typer.echo(f"Wrote retrieval preview to {out}")


def _answer(
    questionnaire: Path,
    out: Path,
    evidence: list[Path],
    urls: list[str],
    base_url: str | None,
    model: str | None,
    api_key: str | None,
    timeout: float,
    top_k: int,
    min_overlap: float,
    strict: bool,
    quiet: bool,
) -> None:
    client = build_llm(base_url=base_url, model=model, api_key=api_key, timeout=timeout)
    try:
        result = answer_questionnaire(
            questionnaire,
            evidence,
            urls=urls,
            llm=client,
            top_k=top_k,
            min_overlap=min_overlap,
            on_answer=None if quiet else _print_progress,
        )
    finally:
        client.close()
    for warning in result.warnings:
        typer.echo(f"warning: {warning}", err=True)
    export_answers(result, out)
    typer.echo(f"{summary(result)} Wrote {out}.")
    if strict and any(item.status.value == "needs_input" for item in result.answers):
        raise typer.Exit(3)


def _schema(kind: str) -> None:
    key = kind.strip().lower().replace("-", "_")
    if key in {"questions", "question", "questionnaire"}:
        model: type[Questionnaire] | type[AnswerSet] = Questionnaire
    elif key in {"answers", "answer", "answer_set"}:
        model = AnswerSet
    else:
        raise ESGQError("Schema kind must be 'questions' or 'answers'.")
    typer.echo(json.dumps(model.model_json_schema(), indent=2))


def _print_progress(answer: Answer) -> None:
    typer.echo(progress_line(answer))


def _configure_logging(verbose: bool) -> None:
    logging.basicConfig(
        level=logging.INFO if verbose else logging.WARNING,
        format="%(levelname)s %(message)s",
        force=True,
    )


def _guard(action: Callable[[], None]) -> None:
    try:
        action()
    except ESGQError as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(1) from exc
