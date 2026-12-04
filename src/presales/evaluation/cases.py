"""Evaluation cases: a document and its answer key side by side in data/eval/."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class EvalCase:
    name: str
    text: str
    key: dict[str, Any]


def load_cases(directory: Path) -> list[EvalCase]:
    cases: list[EvalCase] = []
    for doc in sorted(directory.glob("*.txt")):
        key_file = doc.with_suffix(".expected.json")
        if not key_file.exists():
            raise FileNotFoundError(f"{doc.name} has no answer key ({key_file.name})")
        cases.append(
            EvalCase(
                name=doc.stem,
                text=doc.read_text(encoding="utf-8"),
                key=json.loads(key_file.read_text(encoding="utf-8")),
            )
        )
    return cases
