"""A scripted LLM for tests and offline development. Replies come from a fixed list."""

from __future__ import annotations

from typing import Any

from presales.core.llm import LLMError


class FakeLLM:
    def __init__(self, replies: list[str]) -> None:
        self._replies = list(replies)
        self.prompts: list[str] = []  # every prompt received, so tests can inspect retries

    def generate_json(self, *, system: str, prompt: str, json_schema: dict[str, Any]) -> str:
        self.prompts.append(prompt)
        if not self._replies:
            raise LLMError("FakeLLM has no more scripted replies")
        return self._replies.pop(0)
