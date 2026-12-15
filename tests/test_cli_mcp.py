"""CLI and MCP entry points."""

import asyncio
import json
from pathlib import Path

from typer.testing import CliRunner

from esgq.cli import app
from esgq.mcp_server import build_server
from tests.support import ScriptedLLM, draft

runner = CliRunner()
QUOTE = "Gross Scope 1 greenhouse gas emissions in 2024 were 4,280 tCO2e."


def _files(tmp_path: Path) -> tuple[Path, Path, Path]:
    questionnaire = tmp_path / "questions.csv"
    questionnaire.write_text(
        "id,question,answer_type\n"
        "C6.1,What were gross Scope 1 greenhouse gas emissions in 2024?,number\n"
        "BIO,Has a biodiversity impact assessment been completed?,yes_no\n",
        encoding="utf-8",
    )
    evidence = tmp_path / "docs"
    evidence.mkdir()
    (evidence / "ghg.md").write_text(QUOTE + "\n", encoding="utf-8")
    return questionnaire, evidence, tmp_path / "answers.json"


def test_version_ingest_and_retrieve(tmp_path: Path) -> None:
    questionnaire, evidence, _out = _files(tmp_path)
    version = runner.invoke(app, ["--version"])
    assert version.exit_code == 0
    assert version.stdout.strip() == "0.1.0"

    ingested = runner.invoke(app, ["ingest", str(questionnaire)])
    assert ingested.exit_code == 0
    payload = json.loads(ingested.stdout)
    assert payload["questions"][0]["id"] == "C6.1"

    preview = runner.invoke(app, ["retrieve", str(questionnaire), "--evidence", str(evidence)])
    assert preview.exit_code == 0
    assert "would not be called" in preview.stdout
    assert "4,280" in preview.stdout


def test_answer_requires_an_endpoint(tmp_path: Path, monkeypatch: object) -> None:
    questionnaire, evidence, out = _files(tmp_path)
    patch = monkeypatch
    patch.delenv("ESGQ_BASE_URL", raising=False)  # type: ignore[attr-defined]
    patch.delenv("ESGQ_MODEL", raising=False)  # type: ignore[attr-defined]
    patch.delenv("ESGQ_API_KEY", raising=False)  # type: ignore[attr-defined]
    result = runner.invoke(
        app,
        ["answer", str(questionnaire), "--evidence", str(evidence), "--out", str(out)],
    )
    assert result.exit_code == 1
    assert "ESGQ_BASE_URL" in result.stderr
    assert not out.exists()


def test_answer_with_a_scripted_model(tmp_path: Path, monkeypatch: object) -> None:
    questionnaire, evidence, out = _files(tmp_path)
    llm = ScriptedLLM(draft(answer="4,280 tCO2e", citations=[{"id": "e1", "quote": QUOTE}]))
    monkeypatch.setattr("esgq.cli.build_llm", lambda **_kwargs: llm)  # type: ignore[attr-defined]
    result = runner.invoke(
        app,
        ["answer", str(questionnaire), "--evidence", str(evidence), "--out", str(out), "--strict"],
    )
    assert result.exit_code == 3
    saved = json.loads(out.read_text(encoding="utf-8"))
    by_id = {item["question_id"]: item for item in saved["answers"]}
    assert by_id["C6.1"]["status"] == "answered"
    assert by_id["C6.1"]["answer"] == "4,280 tCO2e"
    assert by_id["BIO"]["status"] == "needs_input"
    assert by_id["BIO"]["answer"] is None
    assert len(llm.calls) == 1


def test_mcp_tools_ingest(tmp_path: Path) -> None:
    questionnaire, _evidence, _out = _files(tmp_path)
    server = build_server()
    tools = asyncio.run(server.list_tools())  # type: ignore[attr-defined]
    names = sorted(tool.name for tool in tools)
    assert names == [
        "answer_questionnaire",
        "export_answer_set",
        "ingest_questionnaire",
        "retrieve_evidence",
    ]
    result = asyncio.run(
        server.call_tool("ingest_questionnaire", {"path": str(questionnaire)})  # type: ignore[attr-defined]
    )
    assert result.is_error is False
    text = result.content[0].text
    assert "C6.1" in text
