"""What the model may return about a message, and the checks before code acts on it."""

from collections.abc import Collection
from dataclasses import dataclass
from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, BeforeValidator, ConfigDict

from src.modules.refunds.domain.refund_words import RefundReason


class Language(StrEnum):
    BANGLA = "bangla"
    ENGLISH = "english"
    # Bangla written in Latin letters, often mixed with English.
    BANGLISH = "banglish"


class IntentName(StrEnum):
    ORDER_LOOKUP = "order_lookup"
    CANCELLATION = "cancellation"
    ADDRESS_CHANGE = "address_change"
    REFUND_REQUEST = "refund_request"
    POLICY_QUESTION = "policy_question"
    HANDOVER = "handover"
    OTHER = "other"


def _empty_to_none(value: object) -> object:
    """Read a blank text as no value. Models use both for a field they have nothing for."""

    return None if isinstance(value, str) and not value.strip() else value


_OptionalText = Annotated[str | None, BeforeValidator(_empty_to_none)]


class Intent(BaseModel):
    """What the customer wants. The model only proposes it: code decides what happens."""

    model_config = ConfigDict(frozen=True, str_strip_whitespace=True)

    language: Language
    intent: IntentName
    order_id: _OptionalText = None
    new_address: _OptionalText = None
    refund_reason: Annotated[RefundReason | None, BeforeValidator(_empty_to_none)] = None
    # A short answer to a question, in the customer's language. Not yet checked for safety.
    policy_answer: _OptionalText = None
    # The message takes back something the customer asked for earlier.
    withdraws_previous_request: bool = False


@dataclass(frozen=True)
class CheckedIntent:
    """An intent that code may act on."""

    intent: Intent
    # The message names an order the customer does not have. It may belong to someone else,
    # and the reply must not tell the difference.
    is_order_not_found: bool


def check_intent(intent: Intent, customer_order_ids: Collection[str]) -> CheckedIntent:
    """Compare the order with the customer's own orders, and fill in a missing refund reason."""

    order_id = intent.order_id.upper() if intent.order_id else None
    refund_reason = intent.refund_reason

    if intent.intent == IntentName.REFUND_REQUEST and refund_reason is None:
        refund_reason = RefundReason.OTHER

    return CheckedIntent(
        intent=intent.model_copy(update={"order_id": order_id, "refund_reason": refund_reason}),
        is_order_not_found=order_id is not None and order_id not in customer_order_ids,
    )
