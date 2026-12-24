"""Checks that every way of writing one phone number gives the same customer."""

import pytest

from src.shared.domain.errors import InvalidRequestError
from src.shared.domain.phone_numbers import normalise_phone_number


@pytest.mark.parametrize(
    "raw_phone_number", ["+8801716252221", "8801716252221", "01716252221", "01716-252221"]
)
def test_known_formats_give_one_number(raw_phone_number: str) -> None:
    assert normalise_phone_number(raw_phone_number) == "+8801716252221"


@pytest.mark.parametrize("raw_phone_number", ["12345", "", "02716252221", "017162522210"])
def test_other_numbers_are_refused(raw_phone_number: str) -> None:
    with pytest.raises(InvalidRequestError):
        normalise_phone_number(raw_phone_number)
