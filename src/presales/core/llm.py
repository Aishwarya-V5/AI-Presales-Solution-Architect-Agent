"""Provider-agnostic LLM interface (ADR 0003).

Pipeline code depends on `LLMClient` only. A provider is one small class that implements it.
"""

from __future__ import annotations

from typing import Any, Protocol


class LLMError(RuntimeError):
    """A provider failure (network, quota, bad response). Callers decide whether to retry."""


class LLMRequestError(LLMError):
    """The provider answered with an HTTP error."""

    def __init__(self, status_code: int, status: str, message: str) -> None:
        super().__init__(f"HTTP {status_code} {status}: {message}")
        self.status_code = status_code
        self.message = message


class LLMClient(Protocol):
    def generate_json(self, *, system: str, prompt: str, json_schema: dict[str, Any]) -> str:
        """Return the model's reply as JSON text that should follow `json_schema`.

        The text is untrusted: the caller must still parse and validate it.
        """
        ...
