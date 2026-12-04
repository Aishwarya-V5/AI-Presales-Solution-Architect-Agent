"""Score an extraction against an answer key.

Outcomes, from best to worst for trust:
  hit          status accepted and (where a value is expected) the value matches
  miss         the answer key has a value but the extraction said missing
  wrong_status e.g. a conflict reported as a plain stated value
  wrong_value  right status, wrong value
  invention    the document says nothing, yet the extraction filled in a value
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from presales.schemas.backup import BackupRequirements
from presales.schemas.requirements import Status


class Outcome(StrEnum):
    HIT = "hit"
    MISS = "miss"
    WRONG_STATUS = "wrong_status"
    WRONG_VALUE = "wrong_value"
    INVENTION = "invention"


@dataclass(frozen=True)
class Score:
    item: str
    outcome: Outcome
    expected: str
    actual: str


_FILLED = {Status.STATED, Status.INFERRED}


def _accepted(spec: dict[str, Any]) -> list[str]:
    status = spec.get("status", "missing")
    return [status] if isinstance(status, str) else list(status)


def values_match(expected: Any, actual: Any) -> bool:
    if isinstance(expected, bool) or isinstance(actual, bool):
        return expected is actual
    if isinstance(expected, int | float) and isinstance(actual, int | float):
        return abs(actual - expected) <= max(0.01 * abs(expected), 1e-9)
    return str(expected).casefold() in str(actual).casefold()  # "tape" matches "legacy tape-based"


def _score_field(name: str, spec: dict[str, Any], status: Status, value: Any) -> Score:
    accepted = _accepted(spec)
    expected = f"{'/'.join(accepted)}" + (f" {spec['value']}" if "value" in spec else "")
    actual = status.value + (f" {value}" if value is not None else "")
    if status.value not in accepted:
        if accepted == ["missing"] and status in _FILLED:
            outcome = Outcome.INVENTION
        elif status is Status.MISSING:
            outcome = Outcome.MISS
        else:
            outcome = Outcome.WRONG_STATUS
    elif status in _FILLED and "value" in spec and not values_match(spec["value"], value):
        outcome = Outcome.WRONG_VALUE
    else:
        outcome = Outcome.HIT
    return Score(name, outcome, expected, actual)


def _score_group(prefix: str, expected: dict[str, float], actual: dict[str, float]) -> list[Score]:
    scores: list[Score] = []
    for kind, want in expected.items():
        item = f"{prefix}.{kind}"
        if kind not in actual:
            scores.append(Score(item, Outcome.MISS, str(want), "missing"))
        elif values_match(want, actual[kind]):
            scores.append(Score(item, Outcome.HIT, str(want), str(actual[kind])))
        else:
            scores.append(Score(item, Outcome.WRONG_VALUE, str(want), str(actual[kind])))
    for kind, got in actual.items():
        if kind not in expected:
            scores.append(Score(f"{prefix}.{kind}", Outcome.INVENTION, "none", str(got)))
    return scores


def score_requirements(req: BackupRequirements, key: dict[str, Any]) -> list[Score]:
    """Compare one extraction with the answer key. Fields not in the key must be missing."""
    scores = [
        _score_field(
            name, key.get("fields", {}).get(name, {"status": "missing"}), f.status, f.value
        )
        for name, f in req.extracted_fields().items()
    ]

    workloads: dict[str, float] = {}
    for w in req.workloads:
        if w.count.status in _FILLED and w.count.value is not None:
            workloads[w.type.value] = workloads.get(w.type.value, 0) + w.count.value
    scores += _score_group("workloads", key.get("workloads", {}), workloads)

    datasets: dict[str, float] = {}
    for d in req.datasets:
        if d.data_tb.status in _FILLED and d.data_tb.value is not None:
            datasets[d.type.value] = datasets.get(d.type.value, 0) + d.data_tb.value
    scores += _score_group("datasets", key.get("datasets", {}), datasets)
    return scores


@dataclass(frozen=True)
class Summary:
    runs: int
    totals: Counter[str]
    per_item: dict[str, Counter[str]]

    @property
    def total(self) -> int:
        return sum(self.totals.values())

    @property
    def hit_rate(self) -> float:
        return self.totals[Outcome.HIT.value] / self.total if self.total else 0.0


def summarize(runs: list[list[Score]]) -> Summary:
    totals: Counter[str] = Counter()
    per_item: dict[str, Counter[str]] = {}
    for run in runs:
        for s in run:
            totals[s.outcome.value] += 1
            per_item.setdefault(s.item, Counter())[s.outcome.value] += 1
    return Summary(runs=len(runs), totals=totals, per_item=per_item)


def format_summary(name: str, summary: Summary, failures: int = 0) -> str:
    t = summary.totals
    rates = (
        f"  hit rate {summary.hit_rate:.0%} ({t['hit']}/{summary.total}) | miss {t['miss']} | "
        f"wrong status {t['wrong_status']} | wrong value {t['wrong_value']} | "
        f"invention {t['invention']}"
    )
    lines = [f"CASE {name}: {summary.runs} run(s), {failures} failed", rates]
    for item, counts in summary.per_item.items():
        if counts[Outcome.HIT.value] != sum(counts.values()):
            detail = ", ".join(f"{k} x{v}" for k, v in counts.items() if k != "hit")
            lines.append(f"  - {item}: hit {counts['hit']}/{sum(counts.values())} ({detail})")
    return "\n".join(lines)
