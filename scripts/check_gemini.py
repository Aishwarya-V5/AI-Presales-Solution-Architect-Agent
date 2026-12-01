"""Check the Gemini setup: key, network, available models, one tiny structured call.

Usage (repo root, venv active):  python scripts/check_gemini.py
"""

from __future__ import annotations

import sys

from presales.core.config import get_settings
from presales.core.gemini import GeminiClient
from presales.core.llm import LLMError
from presales.core.logging import configure_logging


def main() -> int:
    settings = get_settings()
    configure_logging("WARNING", json_output=False)
    if settings.gemini_api_key is None:
        print("GEMINI_API_KEY is not set in .env")
        return 1

    client = GeminiClient(
        settings.gemini_api_key.get_secret_value(),
        settings.gemini_model,
        timeout=settings.llm_timeout_seconds,
    )
    try:
        models = client.list_models()
    except LLMError as exc:
        print(f"Could not list models: {exc}")
        return 1
    print(f"Key and network OK. {len(models)} models support generateContent.")
    print("Flash and Pro models you can choose for GEMINI_MODEL:")
    for name in [m for m in models if "flash" in m or "pro" in m][:25]:
        print(f"  {name}")

    if not settings.gemini_model:
        print("\nSet GEMINI_MODEL in .env to one of the names above, then run this again.")
        return 0

    schema = {"type": "object", "properties": {"ok": {"type": "boolean"}}, "required": ["ok"]}
    try:
        reply = client.generate_json(
            system="Reply with JSON only.", prompt='Return {"ok": true}.', json_schema=schema
        )
    except LLMError as exc:
        print(f"\nModel call failed: {exc}")
        return 1
    print(f"\nModel call OK with {settings.gemini_model}. Reply: {reply.strip()[:200]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
