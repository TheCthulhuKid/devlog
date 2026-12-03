import pytest
from pydantic import ValidationError

from devlog.tags import Tag


def test_a_tag_with_an_unknown_type_is_rejected():
    with pytest.raises(ValidationError):
        Tag(reason="Adds a retry to the fetch.", type="feature")
