"""MCP server that exposes the same operations as the CLI."""

from pathlib import Path

from esgq.config import resolve_llm_settings
from esgq.export.writers import export_answers, summary
from esgq.ingest.questionnaire import load_questionnaire
from esgq.llm.openai_compat import OpenAICompatibleClient
from esgq.models import AnswerSet
from esgq.pipeline import answer_questionnaire, preview_retrieval
from esgq.retrieve.select import DEFAULT_MIN_OVERLAP, DEFAULT_TOP_K


def build_server() -> object:
    """Create the MCP server. Imported lazily so the CLI does not require it at startup."""

    from mcp.server.mcpserver import MCPServer

    server = MCPServer(
        "esgq",
        instructions=(
            "Draft cited answers to supplier ESG questionnaires from local evidence. "
            "Never invent figures. If evidence is missing, the status is needs_input."
        ),
    )

    @server.tool(structured_output=False)
    def ingest_questionnaire(path: str) -> str:
        """Load a questionnaire from CSV, XLSX, DOCX, Markdown, or text. Returns normalized JSON."""

        return load_questionnaire(path_from(path)).model_dump_json(indent=2)

    @server.tool(structured_output=False)
    def retrieve_evidence(
        questionnaire_path: str,
        evidence_paths: list[str],
        urls: list[str] | None = None,
        top_k: int = DEFAULT_TOP_K,
        min_overlap: float = DEFAULT_MIN_OVERLAP,
    ) -> str:
        """Show which evidence passages match each question. Does not call a model."""

        return preview_retrieval(
            path_from(questionnaire_path),
            evidence_paths,
            urls=urls or [],
            top_k=top_k,
            min_overlap=min_overlap,
        )

    @server.tool(name="answer_questionnaire", structured_output=False)
    def answer_questionnaire_tool(
        questionnaire_path: str,
        evidence_paths: list[str],
        urls: list[str] | None = None,
        base_url: str | None = None,
        model: str | None = None,
        api_key: str | None = None,
        timeout: float = 120,
        top_k: int = DEFAULT_TOP_K,
        min_overlap: float = DEFAULT_MIN_OVERLAP,
    ) -> str:
        """Draft cited answers as JSON.

        Prefer the ESGQ_API_KEY environment variable over the api_key argument.
        A question with no evidence returns status needs_input and does not invent figures.
        """

        settings = resolve_llm_settings(
            base_url=base_url,
            model=model,
            api_key=api_key,
            timeout=timeout,
        )
        client = OpenAICompatibleClient(
            base_url=settings.base_url,
            model=settings.model,
            api_key=settings.api_key,
            timeout=settings.timeout,
        )
        try:
            result = answer_questionnaire(
                path_from(questionnaire_path),
                evidence_paths,
                urls=urls or [],
                llm=client,
                top_k=top_k,
                min_overlap=min_overlap,
            )
        finally:
            client.close()
        return result.model_dump_json(indent=2)

    @server.tool(structured_output=False)
    def export_answer_set(answers_json: str, out_path: str) -> str:
        """Write an answer set JSON string to CSV, XLSX, Markdown, or JSON, based on the file extension."""

        answer_set = AnswerSet.model_validate_json(answers_json)
        destination = path_from(out_path)
        export_answers(answer_set, destination)
        return f"{summary(answer_set)} Wrote {destination}."

    return server


def path_from(value: str) -> Path:
    return Path(value)


def main() -> None:
    """Serve on stdio until the client disconnects."""

    server = build_server()
    run = getattr(server, "run", None)
    if run is None:
        raise RuntimeError("The MCP server object has no run method.")
    run(transport="stdio")
