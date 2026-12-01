"""Check that evidence quotes really appear in the source text.

A model can write a plausible quote that is not in the document. Downgrading such a field costs
no extra LLM call and keeps invented evidence out of the requirements.
"""

from __future__ import annotations

from typing import Any

from presales.schemas.requirements import Status

NOTE = "evidence quote not found in the source text; unverified"


def _norm(text: str) -> str:
    return " ".join(text.split()).casefold()


def _is_envelope(node: Any) -> bool:
    return isinstance(node, dict) and {"status", "confidence", "evidence"} <= node.keys()


def _walk(node: Any, path: str, found: list[tuple[str, dict[str, Any]]]) -> None:
    if _is_envelope(node):
        found.append((path, node))
    elif isinstance(node, dict):
        for key, child in node.items():
            _walk(child, f"{path}.{key}" if path else key, found)
    elif isinstance(node, list):
        for i, child in enumerate(node):
            _walk(child, f"{path}[{i}]", found)


def verify_quotes(data: dict[str, Any], source_text: str) -> list[str]:
    """Fix `data` (a dumped requirements dict) in place. Returns one flag per changed field."""
    haystack = _norm(source_text)
    envelopes: list[tuple[str, dict[str, Any]]] = []
    _walk(data, "", envelopes)

    flags: list[str] = []
    for path, env in envelopes:
        good = [e for e in env["evidence"] if _norm(e["quote"]) and _norm(e["quote"]) in haystack]
        bad_count = len(env["evidence"]) - len(good)
        if bad_count == 0:
            continue
        env["evidence"] = good
        if env["status"] == Status.STATED.value and not good:
            env["status"] = Status.INFERRED.value
            env["confidence"] = min(env["confidence"], 0.4)
            env["note"] = NOTE
        elif env["status"] == Status.CONFLICTING.value and len(good) < 2:
            env["status"] = Status.MISSING.value
            env["value"] = None
            env["confidence"] = 0.0
            env["note"] = NOTE
        flags.append(f"{path}: {bad_count} quote(s) not found in the document")
    return flags


def prune_empty_entries(data: dict[str, Any]) -> int:
    """Drop workload and dataset rows where nothing was found (count/servers and data both missing).

    Models sometimes list every type in the schema as an empty row. Such rows carry no information.
    """
    removed = 0
    for key, first in (("workloads", "count"), ("datasets", "servers")):
        rows = data.get(key, [])
        kept = [
            row
            for row in rows
            if not (
                row[first]["status"] == Status.MISSING.value
                and row["data_tb"]["status"] == Status.MISSING.value
            )
        ]
        removed += len(rows) - len(kept)
        data[key] = kept
    return removed
