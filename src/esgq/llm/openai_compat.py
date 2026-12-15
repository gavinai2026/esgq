"""Chat client for any server that speaks the OpenAI chat completions API.

This includes hosted gateways and local servers such as Ollama and llama.cpp.
The caller supplies the base URL and model name. Nothing here selects a vendor.
"""

from urllib.parse import urlparse

import httpx

from esgq.errors import LLMError
from esgq.llm.messages import ChatMessage

_MAX_TOKENS = 800


def normalize_base_url(base_url: str) -> str:
    """Return a base URL that ends at the `/v1` API root, without a trailing slash."""

    text = base_url.strip().rstrip("/")
    if not text:
        raise LLMError("The LLM base URL is empty.")
    suffix = "/chat/completions"
    if text.endswith(suffix):
        text = text[: -len(suffix)]
    parsed = urlparse(text)
    if parsed.scheme not in {"http", "https"}:
        raise LLMError("The LLM base URL must start with http:// or https://.")
    if parsed.netloc == "":
        raise LLMError("The LLM base URL is missing a host.")
    if parsed.path in ("", "/"):
        text = f"{text}/v1"
    return text


class OpenAICompatibleClient:
    """POST `{base_url}/chat/completions` and return the assistant text."""

    def __init__(
        self,
        *,
        base_url: str,
        model: str,
        api_key: str | None = None,
        timeout: float = 120.0,
        http: httpx.Client | None = None,
    ) -> None:
        self.base_url = normalize_base_url(base_url)
        self._model = model.strip()
        if not self._model:
            raise LLMError("The model name is empty.")
        self.api_key = api_key.strip() if api_key and api_key.strip() else None
        self.timeout = timeout
        self._http = http if http is not None else httpx.Client(timeout=timeout)
        self._owns_client = http is None

    @property
    def model(self) -> str:
        return self._model

    def close(self) -> None:
        if self._owns_client:
            self._http.close()

    def __enter__(self) -> "OpenAICompatibleClient":
        return self

    def __exit__(self, *_exc: object) -> None:
        self.close()

    def complete(
        self,
        messages: list[ChatMessage],
        *,
        temperature: float = 0.0,
        json_mode: bool = False,
    ) -> str:
        try:
            return self._post(messages, temperature=temperature, json_mode=json_mode)
        except httpx.HTTPStatusError as exc:
            if json_mode and exc.response.status_code in {400, 422}:
                try:
                    return self._post(messages, temperature=temperature, json_mode=False)
                except httpx.HTTPStatusError as retry_exc:
                    raise self._from_status(retry_exc) from retry_exc
            raise self._from_status(exc) from exc
        except httpx.TimeoutException as exc:
            raise LLMError(f"The LLM request timed out after {self.timeout:g} seconds.") from exc
        except httpx.HTTPError as exc:
            raise LLMError(f"Could not reach the LLM endpoint at {self.base_url}.") from exc

    def _post(
        self,
        messages: list[ChatMessage],
        *,
        temperature: float,
        json_mode: bool,
    ) -> str:
        payload: dict[str, object] = {
            "model": self._model,
            "messages": list(messages),
            "temperature": temperature,
            "max_tokens": _MAX_TOKENS,
        }
        if json_mode:
            payload["response_format"] = {"type": "json_object"}
        headers = {"Content-Type": "application/json"}
        if self.api_key is not None:
            headers["Authorization"] = f"Bearer {self.api_key}"
        response = self._http.post(
            f"{self.base_url}/chat/completions",
            json=payload,
            headers=headers,
        )
        response.raise_for_status()
        return _message_text(response.json())

    def _from_status(self, exc: httpx.HTTPStatusError) -> LLMError:
        body = self._redact(exc.response.text)
        detail = f" HTTP body: {body}" if body else ""
        return LLMError(f"The LLM request failed with HTTP {exc.response.status_code}.{detail}")

    def _redact(self, text: str) -> str:
        cleaned = " ".join(text.split())
        if self.api_key:
            cleaned = cleaned.replace(self.api_key, "[redacted]")
        if len(cleaned) > 300:
            return cleaned[:300] + "..."
        return cleaned


def _message_text(payload: object) -> str:
    if not isinstance(payload, dict):
        raise LLMError("The LLM response was not a JSON object.")
    choices = payload.get("choices")
    if not isinstance(choices, list) or not choices:
        raise LLMError("The LLM response did not include any choices.")
    first = choices[0]
    if not isinstance(first, dict):
        raise LLMError("The LLM response choice was not an object.")
    message = first.get("message")
    if not isinstance(message, dict):
        raise LLMError("The LLM response did not include a message.")
    content = message.get("content")
    text = _coerce_content(content)
    if text.strip() == "":
        raise LLMError("The LLM response did not include message text.")
    return text


def _coerce_content(content: object) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for item in content:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict):
                part = item.get("text")
                if isinstance(part, str):
                    parts.append(part)
        return "".join(parts)
    if isinstance(content, dict):
        nested = content.get("text")
        if isinstance(nested, str):
            return nested
    return ""
