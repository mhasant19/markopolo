"""Checks an answer the model wrote before a customer may see it.

ponytail: the check is a simple pattern. It can miss unusual wording, such as "a couple of
years", and it can flag a correct answer, which then goes to a human. A model that compares
the answer with the policy would be the next step up.
"""

import re
import unicodedata
from collections.abc import Collection

_BANGLA_DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")

# English, then Banglish, then Bangla. The Banglish "at" (8) is left out: it is an English word.
_NUMBER_WORDS = {
    1: "a an one ek এক",
    2: "two dui দুই",
    3: "three tin তিন",
    4: "four char চার",
    5: "five pach panch পাঁচ",
    6: "six choy chhoy ছয়",
    7: "seven sat shat সাত",
    8: "eight aat আট",
    9: "nine noy নয়",
    10: "ten dosh das দশ",
    12: "twelve baro বারো",
    14: "fourteen choddo চৌদ্দ",
    15: "fifteen ponero পনেরো",
    20: "twenty bish বিশ",
    24: "twenty-four chobbish চব্বিশ",
    30: "thirty trish tirish ত্রিশ",
}

# The Banglish and Bangla words may carry a case ending, as in "7 diner" and "৭ দিনের".
_TIME_WORDS = {
    "hour": r"(?:hours?|hrs?|ghonta(?:r|y)?)\b|ঘণ্টা|ঘন্টা",
    "day": r"(?:days?|din(?:er|e)?)\b|দিন|(?:কর্ম|কার্য)?দিবস",
    "week": r"(?:weeks?|sh?opt[ao]ho?(?:r|er|e)?)\b|সপ্তাহ",
    "month": r"(?:months?|mash?(?:er|e)?)\b|মাস",
    "year": r"(?:years?|yrs?|bo(?:ch|chh|s)or(?:er|e)?)\b|বছর",
}


def _normalise(text: str) -> str:
    """Give every letter one spelling, and write Bangla digits as ordinary ones."""

    return unicodedata.normalize("NFC", text).translate(_BANGLA_DIGITS).lower()


_NUMBER_BY_WORD = {
    _normalise(word): float(number)
    for number, words in _NUMBER_WORDS.items()
    for word in words.split()
}

# The longest words come first, so that "twenty-four" is not read as "twenty".
_NUMBER = r"\d+(?:\.\d+)?|" + "|".join(
    re.escape(word) for word in sorted(_NUMBER_BY_WORD, key=len, reverse=True)
)
_TIME_WORD = "|".join(f"(?P<{unit}>{_normalise(pattern)})" for unit, pattern in _TIME_WORDS.items())
# One number or a range, then optionally "working", then a time word: "5-7 working days".
_DURATION = re.compile(
    rf"(?<![\w.])(?:(?P<low>{_NUMBER})\s*(?:-|–|—|to|or|and|theke|ba|থেকে|বা)\s*)?"
    rf"(?P<high>{_NUMBER})[\s)\-]*(?:(?:working|business)[\s\-]*)?(?:{_TIME_WORD})"
)

_ORDER_NUMBER = re.compile(r"\bord[\s\-]*(\d+)")
# Digits that may be split by spaces, dots, brackets or dashes.
_LONG_DIGIT_RUN = re.compile(r"\d(?:[\s().\-]*\d){8,}")


def is_policy_answer_safe(
    answer: str, *, policy_text: str, customer_order_ids: Collection[str], customer_phone: str
) -> bool:
    """Return whether the answer holds no order, phone or duration that it should not.

    `customer_phone` is in the stored format, +8801XXXXXXXXX.
    """

    answer = _normalise(answer)

    return (
        _find_order_ids(answer) <= set(customer_order_ids)
        and _find_phone_numbers(answer) <= _list_spellings(customer_phone)
        and _find_durations(answer) <= _find_durations(_normalise(policy_text))
    )


def _find_order_ids(text: str) -> set[str]:
    return {f"ORD-{number}" for number in _ORDER_NUMBER.findall(text)}


def _find_phone_numbers(text: str) -> set[str]:
    """Return every run of 9 digits or more, wherever in the world the number is from."""

    return {re.sub(r"\D", "", run) for run in _LONG_DIGIT_RUN.findall(text)}


def _list_spellings(phone: str) -> set[str]:
    national_number = phone.removeprefix("+880")

    return {national_number, f"0{national_number}", f"880{national_number}"}


def _find_durations(text: str) -> set[tuple[float, str]]:
    """Return each duration as a number and a unit. A range gives both of its ends."""

    return {
        (_read_number(number), match.lastgroup)
        for match in _DURATION.finditer(text)
        for number in (match["low"], match["high"])
        if number is not None
    }


def _read_number(number: str) -> float:
    return _NUMBER_BY_WORD[number] if number in _NUMBER_BY_WORD else float(number)
