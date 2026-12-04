"""Turn extracted requirements into prioritized clarification questions.

Wording and ordering come from rules in code, so the same input always gives the same questions.
Customer text appears only inside questions built from evidence quotes (stored data, never logged).
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from presales.gaps.backup_rules import RULES, WORKLOADS_RULE, FieldRule
from presales.gaps.models import Priority, Question, QuestionKind
from presales.schemas.backup import BackupRequirements
from presales.schemas.requirements import Evidence, Extracted, Status

_PRIORITY_RANK = {Priority.CRITICAL: 0, Priority.IMPORTANT: 1, Priority.OPTIONAL: 2}
_KIND_RANK = {
    QuestionKind.CONFLICTING: 0,
    QuestionKind.CROSS_CHECK: 1,
    QuestionKind.MISSING: 2,
    QuestionKind.INFERRED: 3,
}
_COUNT_UNITS = {"servers", "sites"}  # "the number of sites is 2", not "2 sites"


def _quote(e: Evidence) -> str:
    return f'"{e.quote}" ({e.document}, {e.location})'


def _show(field: Extracted[Any]) -> str:
    if isinstance(field.value, bool):
        return "yes" if field.value else "no"
    if field.unit and field.unit not in _COUNT_UNITS:
        return f"{field.value} {field.unit}"
    return str(field.value)


def _question_for(name: str, field: Extracted[Any], rule: FieldRule) -> Question | None:
    if field.status is Status.MISSING:
        return Question(
            field=name,
            kind=QuestionKind.MISSING,
            priority=rule.priority,
            text=rule.question,
            why=rule.why,
        )
    if field.status is Status.CONFLICTING:
        quotes = "; ".join(_quote(e) for e in field.evidence)
        return Question(
            field=name,
            kind=QuestionKind.CONFLICTING,
            priority=rule.priority,
            text=f"The documents give different values for {rule.label}: {quotes}. Which is correct?",
            why=rule.why,
            evidence=field.evidence,
        )
    if field.status in (Status.INFERRED, Status.NEEDS_CONFIRMATION):
        reason = f" ({field.note})" if field.note else ""
        return Question(
            field=name,
            kind=QuestionKind.INFERRED,
            priority=rule.priority,
            text=f"We assumed {rule.label} is {_show(field)}{reason}. Please confirm.",
            why=rule.why,
            evidence=field.evidence,
        )
    return None  # stated: nothing to ask


# --- checks across several fields ---------------------------------------------------------------


def _workloads_vs_server_count(req: BackupRequirements) -> Question | None:
    total_field = req.server_count
    counts = [w.count for w in req.workloads]
    if total_field.status is not Status.STATED or not counts:
        return None
    if any(c.status is not Status.STATED for c in counts):
        return None
    summed = sum(c.stated_value() for c in counts)
    stated = total_field.stated_value()
    if summed == stated:
        return None
    evidence = [*total_field.evidence, *(e for c in counts for e in c.evidence)]
    return Question(
        field="server_count",
        kind=QuestionKind.CROSS_CHECK,
        priority=Priority.CRITICAL,
        text=f"The workload counts add up to {summed} servers, but the total is given as {stated}. "
        "Which is correct?",
        why=RULES["server_count"].why,
        evidence=evidence,
    )


def _datasets_vs_total(req: BackupRequirements) -> Question | None:
    total_field = req.total_data_tb
    sizes = [d.data_tb for d in req.datasets]
    if total_field.status is not Status.STATED or not sizes:
        return None
    if any(s.status is not Status.STATED for s in sizes):
        return None
    summed = sum(s.stated_value() for s in sizes)
    total = total_field.stated_value()
    if summed <= total:
        return None
    return Question(
        field="total_data_tb",
        kind=QuestionKind.CROSS_CHECK,
        priority=Priority.IMPORTANT,
        text=f"The data sets add up to {summed:g} TB, which is more than the stated total of "
        f"{total:g} TB. Which figure is correct?",
        why=RULES["total_data_tb"].why,
        evidence=[*total_field.evidence, *(e for s in sizes for e in s.evidence)],
    )


CROSS_CHECKS: list[Callable[[BackupRequirements], Question | None]] = [
    _workloads_vs_server_count,
    _datasets_vs_total,
]


# --- public API ---------------------------------------------------------------------------------


def generate_questions(req: BackupRequirements) -> list[Question]:
    """Questions for the customer, most important first. Deterministic."""
    found: list[Question] = []

    if not req.workloads:
        found.append(
            Question(
                field="workloads",
                kind=QuestionKind.MISSING,
                priority=WORKLOADS_RULE.priority,
                text=WORKLOADS_RULE.question,
                why=WORKLOADS_RULE.why,
            )
        )
    for workload in req.workloads:
        if workload.count.status is Status.MISSING:
            found.append(
                Question(
                    field="workloads",
                    kind=QuestionKind.MISSING,
                    priority=Priority.CRITICAL,
                    text=f"How many {workload.type.value.replace('_', ' ')} servers are there?",
                    why=WORKLOADS_RULE.why,
                )
            )

    for name, field in req.extracted_fields().items():
        question = _question_for(name, field, RULES[name])
        if question is not None:
            found.append(question)

    for check in CROSS_CHECKS:
        question = check(req)
        if question is not None:
            found.append(question)

    order = {id(q): i for i, q in enumerate(found)}  # keeps rule order within the same rank
    return sorted(
        found, key=lambda q: (_PRIORITY_RANK[q.priority], _KIND_RANK[q.kind], order[id(q)])
    )


def to_markdown(questions: list[Question], customer: str = "the customer") -> str:
    """The question list as text to paste into an email."""
    lines = [f"# Clarification questions for {customer}", ""]
    number = 1
    for priority in Priority:
        group = [q for q in questions if q.priority is priority]
        if not group:
            continue
        lines += [f"## {priority.value.capitalize()}", ""]
        for q in group:
            lines += [f"{number}. {q.text}", f"   *Why we ask:* {q.why}", ""]
            number += 1
    if number == 1:
        lines.append("No open questions.")
    return "\n".join(lines).rstrip() + "\n"
