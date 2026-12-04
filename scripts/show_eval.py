"""Show what went wrong in a saved evaluation run, with expected and actual values. No model calls.

Usage (repo root, venv active):
    python scripts/show_eval.py                 # the most recent result
    python scripts/show_eval.py data/eval/results/<file>.json
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from presales.evaluation.report import describe_problems

RESULTS_DIR = Path("data/eval/results")


def main() -> int:
    if len(sys.argv) > 1:
        path = Path(sys.argv[1])
    else:
        files = sorted(RESULTS_DIR.glob("*.json"))
        if not files:
            print("No saved results in data/eval/results/. Run scripts/run_eval.py first.")
            return 1
        path = files[-1]
    report = json.loads(path.read_text(encoding="utf-8"))
    print(f"{path.name}  (model {report['model']}, {report['runs']} runs per case)\n")
    lines = describe_problems(report)
    print("\n".join(lines) if lines else "No problems: every item was a hit.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
