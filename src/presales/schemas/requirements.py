"""The envelope that wraps every extracted fact (ADR 0009).

A bare value cannot say whether the customer stated it or the model guessed it. The envelope adds
status, confidence, and evidence, and enforces the rules that make that distinction trustworthy.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Any, Generic, TypeVar

from pydantic import BaseModel, Field, model_validator

T = TypeVar("T")


class Status(StrEnum):
    STATED = "stated"  # the customer wrote it; evidence is required
    INFERRED = "inferred"  # derived or guessed; must never be treated as stated
    MISSING = "missing"  # not found in the documents
    CONFLICTING = "conflicting"  # sources disagree; at least two pieces of evidence
    NEEDS_CONFIRMATION = "needs_confirmation"  # e.g. from the catalog, not yet approved


class NotStatedError(ValueError):
    """Raised when a value that was not stated by the customer is used as if it were."""


class Evidence(BaseModel):
    document: str
    location: str  # "p.14, table 3, row 7" or "BOQ!C12"
    # Customer text: stored in the database only, never written to logs.
    quote: str = Field(max_length=200)


class Extracted(BaseModel, Generic[T]):
    value: T | None = None
    unit: str | None = None
    status: Status
    confidence: float = Field(ge=0.0, le=1.0)
    evidence: list[Evidence] = Field(default_factory=list)
    note: str | None = None  # why it was inferred, or what conflicts

    @model_validator(mode="after")
    def _check_status_rules(self) -> Extracted[T]:
        if self.status is Status.MISSING and self.value is not None:
            raise ValueError("a missing field cannot carry a value")
        if self.status in (Status.STATED, Status.INFERRED) and self.value is None:
            raise ValueError(f"a {self.status.value} field needs a value")
        if self.status is Status.STATED and not self.evidence:
            raise ValueError("a stated field needs at least one piece of evidence")
        if self.status is Status.CONFLICTING and len(self.evidence) < 2:
            raise ValueError("a conflicting field needs at least two pieces of evidence")
        return self

    def stated_value(self) -> T:
        """The only way downstream code (BOM, sizing) should read a customer fact."""
        if self.status is not Status.STATED or self.value is None:
            raise NotStatedError(f"value is {self.status.value}, not stated")
        return self.value


def missing() -> Any:
    """Default for every field: nothing has been found yet."""
    return Extracted(status=Status.MISSING, confidence=0.0)
