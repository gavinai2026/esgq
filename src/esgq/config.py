"""Language model settings from flags and the environment."""

import os
from dataclasses import dataclass

from esgq.errors import LLMError

MISSING_LLM = """No LLM endpoint is configured.
Set ESGQ_BASE_URL to an OpenAI-compatible server and ESGQ_MODEL to the model name.
Examples:
  Ollama:     ESGQ_BASE_URL=http://127.0.0.1:11434/v1 ESGQ_MODEL=llama3.1
  llama.cpp:  ESGQ_BASE_URL=http://127.0.0.1:8080/v1 ESGQ_MODEL=local
Set ESGQ_API_KEY only if that server requires a bearer token.
You can also pass --base-url and --model.
`esgq retrieve` previews evidence without calling a model."""


@dataclass(frozen=True)
class LLMSettings:
    """Connection details for one OpenAI-compatible chat endpoint."""

    base_url: str
    model: str
    api_key: str | None
    timeout: float


def _clean(value: str | None) -> str | None:
    if value is None:
        return None
    text = value.strip()
    return text or None


def resolve_llm_settings(
    *,
    base_url: str | None = None,
    model: str | None = None,
    api_key: str | None = None,
    timeout: float | None = None,
) -> LLMSettings:
    """Resolve endpoint settings. Flags win over environment variables."""

    resolved_base = _clean(base_url) or _clean(os.environ.get("ESGQ_BASE_URL"))
    resolved_model = _clean(model) or _clean(os.environ.get("ESGQ_MODEL"))
    resolved_key = _clean(api_key)
    if resolved_key is None:
        resolved_key = _clean(os.environ.get("ESGQ_API_KEY"))
    resolved_timeout = 120.0 if timeout is None else timeout
    if resolved_timeout <= 0:
        raise LLMError("The LLM timeout must be greater than 0 seconds.")
    if resolved_base is None or resolved_model is None:
        raise LLMError(MISSING_LLM)
    return LLMSettings(
        base_url=resolved_base,
        model=resolved_model,
        api_key=resolved_key,
        timeout=resolved_timeout,
    )
