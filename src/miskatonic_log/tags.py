"""Tags a commit with its type: the contract, and the type read from a subject without a model."""

import re
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field

_SUBJECT = re.compile(r"(?P<type>\w+)(\([^)]*\))?!?: ")


class CommitType(StrEnum):
    FEAT = "feat"
    FIX = "fix"
    REFACTOR = "refactor"
    TEST = "test"
    DOCS = "docs"
    CHORE = "chore"
    CI = "ci"


class Tag(BaseModel):
    """What one commit is: its type, and the reason for choosing it."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    reason: str = Field(min_length=1)
    type: CommitType


def type_from_subject(subject: str) -> CommitType | None:
    """Return the type a Conventional Commits `subject` starts with, or None if it names none."""
    match = _SUBJECT.match(subject)
    if match is None or match["type"] not in CommitType:
        return None
    return CommitType(match["type"])
