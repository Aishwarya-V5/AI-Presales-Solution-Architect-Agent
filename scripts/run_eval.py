"""Evaluate extraction quality: every case in data/eval/, several runs each, scored against its key.

Usage (repo root, venv active):
    python scripts/run_eval.py
    python scripts/run_eval.py --runs 5 --only abc_enterprises
Takes a few minutes: each run is one model call. Only synthetic documents in data/eval/ are used.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from presales.core.config import get_settings
from presales.core.llm import LLMError
from presales.core.llm_factory import build_llm_client
from presales.core.logging import configure_logging
from presales.evaluation.cases import load_cases
from presales.evaluation.runner import run_case
from presales.evaluation.scoring import format_summary, summarize

EVAL_DIR = Path("data/eval")
RESULTS_DIR = EVAL_DIR / "results"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--pause", type=float, default=3.0, help="seconds between model calls")
    parser.add_argument("--only", help="run just this case name")
    args = parser.parse_args()

    settings = get_settings()
    configure_logging("WARNING", settings.log_json)
    try:
        llm = build_llm_client(settings)
    except LLMError as exc:
        print(f"Cannot start: {exc}")
        return 1

    cases = [c for c in load_cases(EVAL_DIR) if args.only in (None, c.name)]
    if not cases:
        print("No matching cases in data/eval/")
        return 1

    cases_report: dict[str, Any] = {}
    all_runs = []
    for case in cases:
        print(f"Running {case.name} ...", flush=True)
        result = run_case(case, llm, runs=args.runs, pause_seconds=args.pause)
        summary = summarize(result.runs)
        print(format_summary(case.name, summary, result.failures))
        all_runs.extend(result.runs)
        cases_report[case.name] = {
            "failures": result.failures,
            "hit_rate": summary.hit_rate,
            "totals": dict(summary.totals),
            "runs": [
                [s.__dict__ | {"outcome": s.outcome.value} for s in run] for run in result.runs
            ],
        }

    overall = summarize(all_runs)
    print(
        f"\nOVERALL ({settings.gemini_model}): hit rate {overall.hit_rate:.0%}, "
        f"invention {overall.totals['invention']}, wrong value {overall.totals['wrong_value']}, "
        f"wrong status {overall.totals['wrong_status']}, miss {overall.totals['miss']}"
    )

    report = {
        "when": datetime.now(UTC).isoformat(timespec="seconds"),
        "model": settings.gemini_model,
        "runs": args.runs,
        "cases": cases_report,
    }
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%d_%H%M%S")
    out = RESULTS_DIR / f"{stamp}_{settings.gemini_model}.json"
    out.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"Saved {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
