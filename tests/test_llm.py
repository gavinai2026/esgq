"""OpenAI-compatible client against a fake transport."""

import json

import httpx
import pytest

from esgq.errors import LLMError
from esgq.llm.openai_compat import OpenAICompatibleClient, normalize_base_url


def _client(handler: httpx.MockTransport, **kwargs: object) -> OpenAICompatibleClient:
    http = httpx.Client(transport=handler)
    return OpenAICompatibleClient(
        base_url=str(kwargs.get("base_url", "http://127.0.0.1:11434")),
        model=str(kwargs.get("model", "local-model")),
        api_key=kwargs.get("api_key") if isinstance(kwargs.get("api_key"), str) else None,
        http=http,
    )


def test_local_server_without_an_api_key() -> None:
    seen: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["path"] = request.url.path
        seen["auth"] = request.headers.get("authorization")
        seen["body"] = json.loads(request.content.decode())
        return httpx.Response(200, json={"choices": [{"message": {"content": "ok"}}]})

    client = _client(httpx.MockTransport(handler))
    try:
        assert client.complete([{"role": "user", "content": "hi"}]) == "ok"
    finally:
        client.close()
    assert seen["path"] == "/v1/chat/completions"
    assert seen["auth"] is None
    body = seen["body"]
    assert isinstance(body, dict)
    assert body["model"] == "local-model"


def test_json_mode_falls_back_when_the_server_rejects_it() -> None:
    calls: list[dict[str, object]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode())
        calls.append(body)
        if "response_format" in body:
            return httpx.Response(400, json={"error": "unsupported"})
        return httpx.Response(200, json={"choices": [{"message": {"content": [{"type": "text", "text": "{ }"}]}}]})

    client = _client(httpx.MockTransport(handler), base_url="http://127.0.0.1:8080/v1")
    try:
        assert client.complete([{"role": "user", "content": "hi"}], json_mode=True) == "{ }"
    finally:
        client.close()
    assert "response_format" in calls[0]
    assert "response_format" not in calls[1]


def test_error_redacts_the_api_key() -> None:
    secret = "super-secret-token"

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(401, text=f"bad key {secret}")

    client = _client(httpx.MockTransport(handler), api_key=secret)
    try:
        with pytest.raises(LLMError) as caught:
            client.complete([{"role": "user", "content": "hi"}])
    finally:
        client.close()
    message = str(caught.value)
    assert secret not in message
    assert "[redacted]" in message
    assert "401" in message


def test_base_url_normalization() -> None:
    assert normalize_base_url("http://127.0.0.1:11434") == "http://127.0.0.1:11434/v1"
    assert normalize_base_url("http://127.0.0.1:11434/v1/") == "http://127.0.0.1:11434/v1"
    assert normalize_base_url("http://127.0.0.1:8080/v1/chat/completions") == "http://127.0.0.1:8080/v1"
    with pytest.raises(LLMError):
        normalize_base_url("ftp://example.test/v1")
