"""Extract backup requirements from document text with an LLM.

Flow: prompt -> JSON -> validate against the schema (one retry with the error) -> verify quotes.
Only counts and field names are logged, never document text (logging policy).
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from pydantic import ValidationError

from presales.core.llm import LLMClient
from presales.core.logging import get_logger
from presales.extraction.verify import prune_empty_entries, verify_quotes
from presales.schemas.backup import EXPECTED_UNITS, BackupRequirements

log = get_logger(__name__)

_UNIT_LINES = "\n".join(
    f"- {name}: unit must be exactly {unit!r}" for name, unit in EXPECTED_UNITS.items()
)

SYSTEM_PROMPT = f"""You extract customer requirements for a backup and disaster-recovery solution \
from the text of an RFP or BOQ. Follow these rules exactly.

1. Use only information in the document. Never fill a value from outside knowledge.
2. status "stated": the document says it explicitly. Every stated field needs at least one evidence \
item: the document name, a location (section, page, table, or row), and a quote copied verbatim \
from the document (at most 200 characters).
3. status "inferred": you derived it by calculation or judgement. Explain in "note" and keep \
confidence at 0.5 or lower.
4. status "conflicting": two places in the document disagree. Set value to null and give one \
evidence item for each place.
5. status "missing": the document does not say. Set value to null, confidence to 0, no evidence.
6. Convert units before writing values (1 TB = 1000 GB). Units:
{_UNIT_LINES}
7. "workloads" are machines: VMware VM, Hyper-V VM, physical Windows, physical Linux. Their counts \
add up to the server count. "datasets" are data held ON those machines (file shares, databases): \
their servers are already counted in workloads, so never add them to workload counts.
8. Reply with JSON only, matching the provided schema."""


class ExtractionError(RuntimeError):
    """The model could not produce valid requirements within the allowed attempts."""


@dataclass(frozen=True)
class ExtractionResult:
    requirements: BackupRequirements
    attempts: int
    flagged: list[str]  # fields changed because their quotes were not in the document
    pruned: int = 0  # empty workload/dataset rows removed


def _strip_fences(text: str) -> str:
    text = text.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1] if "\n" in text else ""
        text = text.rsplit("```", 1)[0]
    return text.strip()


def _build_prompt(document_name: str, text: str, previous_error: str | None) -> str:
    prompt = (
        f"Document name: {document_name}\n\n--- DOCUMENT START ---\n{text}\n--- DOCUMENT END ---"
    )
    if previous_error:
        prompt += (
            "\n\nYour previous reply was rejected for this reason:\n"
            f"{previous_error[:2000]}\nReturn corrected JSON only."
        )
    return prompt


def extract_backup_requirements(
    text: str,
    llm: LLMClient,
    *,
    document_name: str = "document",
    max_attempts: int = 2,
) -> ExtractionResult:
    schema = BackupRequirements.model_json_schema()
    error: str | None = None

    for attempt in range(1, max_attempts + 1):
        prompt = _build_prompt(document_name, text, error)
        raw = llm.generate_json(system=SYSTEM_PROMPT, prompt=prompt, json_schema=schema)
        try:
            requirements = BackupRequirements.model_validate(json.loads(_strip_fences(raw)))
        except (json.JSONDecodeError, ValidationError) as exc:
            error = str(exc)
            log.warning(
                "extraction_attempt_rejected", attempt=attempt, error_type=type(exc).__name__
            )
            continue

        data: dict[str, Any] = requirements.model_dump(mode="json")
        pruned = prune_empty_entries(data)
        flagged = verify_quotes(data, text)
        verified = BackupRequirements.model_validate(data)  # re-check the rules after fixes
        log.info(
            "extraction_done",
            attempts=attempt,
            document_chars=len(text),
            flagged=len(flagged),
            pruned=pruned,
            missing=len(verified.missing_fields()),
        )
        return ExtractionResult(
            requirements=verified, attempts=attempt, flagged=flagged, pruned=pruned
        )

    raise ExtractionError(f"no valid requirements after {max_attempts} attempts")
