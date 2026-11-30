"""Provider-agnostic LLM interface (ADR 0003).

Pipeline code depends on `LLMClient` only. A provider is one small class that implements it.
"""

from __future__ import annotations

from typing import Any, Protocol


class LLMError(RuntimeError):
    """A provider failure (network, quota, bad response). Callers decide whether to retry."""


class LLMClient(Protocol):
    def generate_json(self, *, system: str, prompt: str, json_schema: dict[str, Any]) -> str:
        """Return the model's reply as JSON text that should follow `json_schema`.

        The text is untrusted: the caller must still parse and validate it.
        """
        ...
