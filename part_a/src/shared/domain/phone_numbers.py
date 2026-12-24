"""One format for phone numbers, so that a customer is always the same customer."""

import re

from src.shared.domain.errors import InvalidRequestError


def normalise_phone_number(raw_phone_number: str) -> str:
    """Return a Bangladeshi mobile number as +8801XXXXXXXXX, however it was written.

    Phones in the orders table are stored in this format, so the result matches them directly.
    """

    digits = re.sub(r"[^0-9]", "", raw_phone_number)

    if digits.startswith("880"):
        national_number = digits.removeprefix("880")
    else:
        national_number = digits.removeprefix("0")

    if len(national_number) != 10 or not national_number.startswith("1"):
        raise InvalidRequestError("The phone number is not a Bangladeshi mobile number")

    return f"+880{national_number}"
