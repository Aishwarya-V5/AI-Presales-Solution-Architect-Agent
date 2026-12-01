import json
from collections.abc import Callable
from typing import Any

import httpx
import pytest

from presales.core.config import Settings
from presales.core.gemini import GeminiClient
from presales.core.llm import LLMError, LLMRequestError
from presales.core.llm_factory import build_llm_client

SCHEMA = {"type": "object", "properties": {"ok": {"type": "boolean"}}, "required": ["ok"]}
OK_BODY = {
    "candidates": [{"content": {"parts": [{"text": '{"ok": true}'}]}, "finishReason": "STOP"}],
    "usageMetadata": {"promptTokenCount": 10, "candidatesTokenCount": 5, "totalTokenCount": 15},
}


def make_client(
    handler: Callable[[httpx.Request], httpx.Response], sleeps: list[float] | None = None
) -> GeminiClient:
    record = sleeps if sleeps is not None else []
    return GeminiClient(
        "KEY123",
        "models/gemini-test",
        transport=httpx.MockTransport(handler),
        sleep=record.append,
    )


def call(client: GeminiClient) -> str:
    return client.generate_json(system="sys", prompt="hello", json_schema=SCHEMA)


def error_body(status: str, message: str) -> dict[str, Any]:
    return {"error": {"status": status, "message": message}}


def test_request_shape_and_key_in_header_only() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json=OK_BODY)

    assert call(make_client(handler)) == '{"ok": true}'
    req = seen[0]
    body = json.loads(req.content)
    assert req.url.path.endswith("/v1beta/models/gemini-test:generateContent")
    assert req.headers["x-goog-api-key"] == "KEY123"
    assert "KEY123" not in str(req.url)
    assert body["systemInstruction"]["parts"][0]["text"] == "sys"
    assert body["generationConfig"]["responseJsonSchema"] == SCHEMA
    assert body["generationConfig"]["temperature"] == 0


def test_retries_rate_limit_then_succeeds() -> None:
    replies = [httpx.Response(429, json=error_body("RESOURCE_EXHAUSTED", "slow down"))]
    replies.append(httpx.Response(200, json=OK_BODY))
    sleeps: list[float] = []
    client = make_client(lambda request: replies.pop(0), sleeps)
    assert call(client) == '{"ok": true}'
    assert sleeps == [1]


def test_gives_up_after_three_attempts() -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(503, json=error_body("UNAVAILABLE", "busy"))

    with pytest.raises(LLMRequestError) as info:
        call(make_client(handler))
    assert calls == 3 and info.value.status_code == 503


def test_schema_rejection_falls_back_to_prompt_schema() -> None:
    bodies: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        bodies.append(json.loads(request.content))
        if len(bodies) == 1:
            msg = "Invalid JSON payload received. Unknown name response_json_schema"
            return httpx.Response(400, json=error_body("INVALID_ARGUMENT", msg))
        return httpx.Response(200, json=OK_BODY)

    assert call(make_client(handler)) == '{"ok": true}'
    assert "responseJsonSchema" not in bodies[1]["generationConfig"]
    assert "JSON Schema" in bodies[1]["contents"][0]["parts"][0]["text"]


def test_other_400_errors_are_not_retried() -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(400, json=error_body("INVALID_ARGUMENT", "API key not valid."))

    with pytest.raises(LLMRequestError):
        call(make_client(handler))
    assert calls == 1


def test_truncated_reply_is_an_error() -> None:
    body = {"candidates": [{"content": {"parts": [{"text": "{"}]}, "finishReason": "MAX_TOKENS"}]}
    with pytest.raises(LLMError, match="truncated"):
        call(make_client(lambda request: httpx.Response(200, json=body)))


def test_blocked_prompt_is_an_error() -> None:
    body = {"promptFeedback": {"blockReason": "SAFETY"}}
    with pytest.raises(LLMError, match="SAFETY"):
        call(make_client(lambda request: httpx.Response(200, json=body)))


def test_network_errors_are_wrapped() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("boom", request=request)

    with pytest.raises(LLMError, match="network error"):
        call(make_client(handler))


def test_list_models_keeps_only_generate_content_models() -> None:
    body = {
        "models": [
            {"name": "models/gemini-b", "supportedGenerationMethods": ["generateContent"]},
            {"name": "models/embed-x", "supportedGenerationMethods": ["embedContent"]},
            {"name": "models/gemini-a", "supportedGenerationMethods": ["generateContent"]},
        ]
    }
    client = make_client(lambda request: httpx.Response(200, json=body))
    assert client.list_models() == ["gemini-a", "gemini-b"]


def test_factory_explains_what_is_missing() -> None:
    base: dict[str, Any] = {"_env_file": None, "postgres_password": "x"}
    with pytest.raises(LLMError, match="GEMINI_API_KEY"):
        build_llm_client(Settings(**base))
    with pytest.raises(LLMError, match="GEMINI_MODEL"):
        build_llm_client(Settings(**base, gemini_api_key="k"))
    client = build_llm_client(Settings(**base, gemini_api_key="k", gemini_model="m"))
    assert isinstance(client, GeminiClient)


def test_api_key_is_masked_in_settings_repr() -> None:
    s = Settings(_env_file=None, postgres_password="x", gemini_api_key="SECRETKEY")
    assert "SECRETKEY" not in repr(s)


def test_schema_rejection_is_remembered_for_later_calls() -> None:
    bodies: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        bodies.append(body)
        if "responseJsonSchema" in body["generationConfig"]:
            msg = "The specified schema produces a constraint that has too many states"
            return httpx.Response(400, json=error_body("INVALID_ARGUMENT", msg))
        return httpx.Response(200, json=OK_BODY)

    client = make_client(handler)  # one client, used for both calls
    call(client)
    call(client)
    assert len(bodies) == 3  # first call: rejected + fallback; second call: straight to fallback
