"""Gemini client over the native REST API (ADR 0003 amendment).

The native endpoint is used instead of the OpenAI-compatibility layer because schema enforcement has
been unreliable there. Privacy: prompts and replies are never logged, only sizes and status codes.
"""

from __future__ import annotations

import json
import time
from collections.abc import Callable
from typing import Any

import httpx

from presales.core.llm import LLMError, LLMRequestError
from presales.core.logging import get_logger

log = get_logger(__name__)

BASE_URL = "https://generativelanguage.googleapis.com/v1beta/"
RETRYABLE_STATUS = {429, 500, 503, 504}
_SCHEMA_WORDS = ("schema", "response_format", "responseformat", "response_mime_type")


class GeminiClient:
    def __init__(
        self,
        api_key: str,
        model: str,
        *,
        timeout: float = 120.0,
        max_output_tokens: int = 16384,
        max_attempts: int = 3,
        transport: httpx.BaseTransport | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._model = model.removeprefix("models/")
        self._max_output_tokens = max_output_tokens
        self._max_attempts = max_attempts
        self._use_schema = True  # switched off for good once Google rejects the schema
        self._sleep = sleep
        # The key travels in a header, never in the URL, so it cannot appear in request logs.
        self._http = httpx.Client(
            base_url=BASE_URL,
            timeout=timeout,
            headers={"x-goog-api-key": api_key},
            transport=transport,
        )

    # --- public API -------------------------------------------------------------------------

    def generate_json(self, *, system: str, prompt: str, json_schema: dict[str, Any]) -> str:
        url = f"models/{self._model}:generateContent"
        try:
            data = self._send(
                "POST", url, self._body(system, prompt, json_schema, self._use_schema)
            )
        except LLMRequestError as exc:
            if exc.status_code != 400 or not any(w in exc.message.lower() for w in _SCHEMA_WORDS):
                raise
            # Google rejected the schema format. Fall back to JSON mode with the schema in the prompt.
            log.warning("gemini_schema_rejected", message=exc.message[:200])
            self._use_schema = False
            data = self._send("POST", url, self._body(system, prompt, json_schema, False))
        return self._reply_text(data)

    def list_models(self) -> list[str]:
        """Names of models that support generateContent, for choosing GEMINI_MODEL."""
        names: list[str] = []
        token: str | None = None
        for _ in range(5):  # at most five pages
            params = {"pageSize": "100", **({"pageToken": token} if token else {})}
            data = self._send("GET", "models", None, params)
            for model in data.get("models", []):
                if "generateContent" in model.get("supportedGenerationMethods", []):
                    names.append(str(model["name"]).removeprefix("models/"))
            token = data.get("nextPageToken")
            if not token:
                break
        return sorted(names)

    # --- internals --------------------------------------------------------------------------

    def _body(
        self, system: str, prompt: str, schema: dict[str, Any], use_schema: bool
    ) -> dict[str, Any]:
        text = prompt
        config: dict[str, Any] = {
            "temperature": 0,
            "maxOutputTokens": self._max_output_tokens,
            "responseMimeType": "application/json",
        }
        if use_schema:
            config["responseJsonSchema"] = schema
        else:
            text += "\n\nReturn JSON that matches this JSON Schema:\n" + json.dumps(schema)
        return {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": text}]}],
            "generationConfig": config,
        }

    def _send(
        self,
        method: str,
        url: str,
        body: dict[str, Any] | None,
        params: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        for attempt in range(1, self._max_attempts + 1):
            started = time.monotonic()
            try:
                resp = self._http.request(method, url, json=body, params=params)
            except httpx.TransportError as exc:
                if attempt == self._max_attempts:
                    raise LLMError(f"network error: {type(exc).__name__}") from exc
                self._sleep(2 ** (attempt - 1))
                continue
            log.info(
                "gemini_call",
                model=self._model,
                status=resp.status_code,
                attempt=attempt,
                duration_ms=int((time.monotonic() - started) * 1000),
                **_usage(resp),
            )
            if resp.status_code in RETRYABLE_STATUS and attempt < self._max_attempts:
                self._sleep(2 ** (attempt - 1))
                continue
            if resp.status_code >= 400:
                raise _request_error(resp)
            result: dict[str, Any] = resp.json()
            return result
        raise LLMError("unreachable")  # pragma: no cover

    @staticmethod
    def _reply_text(data: dict[str, Any]) -> str:
        candidates = data.get("candidates") or []
        if not candidates:
            reason = data.get("promptFeedback", {}).get("blockReason", "no candidates returned")
            raise LLMError(f"no reply: {reason}")
        candidate = candidates[0]
        finish = candidate.get("finishReason")
        if finish == "MAX_TOKENS":
            raise LLMError("reply truncated (MAX_TOKENS); raise LLM_MAX_OUTPUT_TOKENS")
        if finish not in (None, "STOP"):
            raise LLMError(f"generation stopped: {finish}")
        parts = candidate.get("content", {}).get("parts", [])
        text = "".join(p.get("text", "") for p in parts if not p.get("thought"))
        if not text.strip():
            raise LLMError("empty reply")
        return text


def _usage(resp: httpx.Response) -> dict[str, int]:
    """Token counts only (cost tracking). Never any text."""
    try:
        usage = resp.json().get("usageMetadata", {})
    except ValueError:
        return {}
    return {
        key: int(usage[key])
        for key in ("promptTokenCount", "candidatesTokenCount", "totalTokenCount")
        if key in usage
    }


def _request_error(resp: httpx.Response) -> LLMRequestError:
    try:
        err = resp.json().get("error", {})
    except ValueError:
        err = {}
    return LLMRequestError(
        resp.status_code, str(err.get("status", "")), str(err.get("message", ""))[:500]
    )
