"""Build the configured LLM client. Fails early with a message that says what to fix."""

from __future__ import annotations

from presales.core.config import Settings
from presales.core.gemini import GeminiClient
from presales.core.llm import LLMClient, LLMError


def build_llm_client(settings: Settings) -> LLMClient:
    if settings.gemini_api_key is None:
        raise LLMError("GEMINI_API_KEY is not set in .env")
    if not settings.gemini_model:
        raise LLMError("GEMINI_MODEL is not set in .env; run: python scripts/check_gemini.py")
    return GeminiClient(
        settings.gemini_api_key.get_secret_value(),
        settings.gemini_model,
        timeout=settings.llm_timeout_seconds,
        max_output_tokens=settings.llm_max_output_tokens,
    )
