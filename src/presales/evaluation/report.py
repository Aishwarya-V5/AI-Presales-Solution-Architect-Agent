"""Turn a saved evaluation result into a list of what went wrong, with expected and actual values."""

from __future__ import annotations

from typing import Any


def describe_problems(report: dict[str, Any]) -> list[str]:
    lines: list[str] = []
    for case, data in report["cases"].items():
        counts: dict[tuple[str, str, str, str], int] = {}
        for run in data["runs"]:
            for s in run:
                if s["outcome"] != "hit":
                    key = (s["item"], s["outcome"], s["expected"], s["actual"])
                    counts[key] = counts.get(key, 0) + 1
        if counts:
            lines.append(f"{case}:")
            for (item, outcome, expected, actual), n in sorted(counts.items()):
                lines.append(f"  {item} [{outcome}] x{n}: expected {expected}; got {actual}")
    return lines
