"""What the gap check produces: a question for the customer, with its reason and evidence."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, Field

from presales.schemas.requirements import Evidence


class Priority(StrEnum):
    CRITICAL = "critical"  # the solution cannot be sized without it
    IMPORTANT = "important"  # changes the design
    OPTIONAL = "optional"  # nice to know


class QuestionKind(StrEnum):
    CONFLICTING = "conflicting"  # sources disagree
    CROSS_CHECK = "cross_check"  # values contradict each other
    MISSING = "missing"  # not found in the documents
    INFERRED = "inferred"  # guessed; needs confirming


class Question(BaseModel):
    field: str
    kind: QuestionKind
    priority: Priority
    text: str
    why: str  # why the answer matters for the design
    evidence: list[Evidence] = Field(default_factory=list)
