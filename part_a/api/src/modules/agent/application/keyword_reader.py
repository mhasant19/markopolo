"""Reads a message by simple rules, for when no model can be reached.

The rules only know questions about an order. Everything else goes to a human, so while the
models are down no order changes and no money moves.
"""

import re

from src.modules.agent.application.intent import Intent, IntentName, Language

_BANGLA_LETTER = re.compile(r"[\u0980-\u09FF]")
_ORDER_ID = re.compile(r"\bORD-\d+", re.IGNORECASE)
_WORD = re.compile(r"[a-z]+")

# Common words that English does not have.
_BANGLISH_WORDS = frozenset(
    "ami amar amake apni apnar apnara ki keno kobe kothay kothai koto kon korbo korte koren korun "
    "chai hobe hoyeche ache asbe nai taka ferot jonno theke moddhe ekta".split()
)
_STATUS_WORDS = frozenset("status where when track tracking kobe kothay kothai".split())
# "কোথা" stops before the last letter, which can be typed in two ways.
_BANGLA_STATUS_WORDS = ("কবে", "কোথা", "স্ট্যাটাস", "অবস্থা")


def read_by_keywords(text: str) -> Intent:
    """Return an order lookup or a handover, and never an intent that changes something."""

    order_id = _ORDER_ID.search(text)
    asks_for_status = not _STATUS_WORDS.isdisjoint(_find_latin_words(text)) or any(
        word in text for word in _BANGLA_STATUS_WORDS
    )

    return Intent(
        language=detect_language(text),
        intent=IntentName.ORDER_LOOKUP if order_id or asks_for_status else IntentName.HANDOVER,
        order_id=order_id.group() if order_id else None,
    )


def detect_language(text: str) -> Language:
    if _BANGLA_LETTER.search(text):
        return Language.BANGLA

    if not _BANGLISH_WORDS.isdisjoint(_find_latin_words(text)):
        return Language.BANGLISH

    return Language.ENGLISH


def _find_latin_words(text: str) -> set[str]:
    return set(_WORD.findall(text.lower()))
