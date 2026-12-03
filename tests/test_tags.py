import pytest
from pydantic import ValidationError

from miskatonic_log.tags import CommitType, Tag, type_from_subject


def test_a_tag_with_an_unknown_type_is_rejected():
    with pytest.raises(ValidationError):
        Tag(reason="Adds a retry to the fetch.", type="feature")


def test_the_type_is_read_from_a_conventional_subject():
    assert type_from_subject("fix(inbox)!: keep a note's line breaks") is CommitType.FIX
    assert type_from_subject("Merge pull request #45 from octocat/release") is None
