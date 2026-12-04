"""Run extraction on an evaluation case several times and score every run."""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass

from presales.core.llm import LLMClient, LLMError
from presales.core.logging import get_logger
from presales.evaluation.cases import EvalCase
from presales.evaluation.scoring import Score, score_requirements
from presales.extraction.backup import ExtractionError, extract_backup_requirements

log = get_logger(__name__)


@dataclass(frozen=True)
class CaseResult:
    name: str
    runs: list[list[Score]]
    failures: int


def run_case(
    case: EvalCase,
    llm: LLMClient,
    *,
    runs: int = 3,
    pause_seconds: float = 0.0,
    sleep: Callable[[float], None] = time.sleep,
) -> CaseResult:
    scored: list[list[Score]] = []
    failures = 0
    for i in range(runs):
        if i > 0 and pause_seconds:
            sleep(pause_seconds)  # stay inside free-tier rate limits
        try:
            result = extract_backup_requirements(case.text, llm, document_name=case.name)
        except (LLMError, ExtractionError) as exc:
            failures += 1
            log.warning("eval_run_failed", case=case.name, run=i + 1, error_type=type(exc).__name__)
            continue
        scored.append(score_requirements(result.requirements, case.key))
    return CaseResult(case.name, scored, failures)
