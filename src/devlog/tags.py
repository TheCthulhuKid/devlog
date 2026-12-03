"""Tags a commit with its type: the contract, and the type read from a subject without a model."""

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field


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
