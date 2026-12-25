"""The shape of a customer message as it is sent to the webhook."""

from typing import Annotated

from pydantic import AfterValidator, AwareDatetime, BaseModel, Field

from src.config.constants import EVENT_ID_MAX_CHARACTERS, MESSAGE_MAX_CHARACTERS


def _refuse_null_characters(text: str) -> str:
    """PostgreSQL cannot store this character, so the message could not be recorded."""

    if "\x00" in text:
        raise ValueError("must not contain a null character")

    return text


_StorableText = Annotated[str, AfterValidator(_refuse_null_characters)]


class WebhookRequest(BaseModel):
    """One line of `events.jsonl`."""

    event_id: Annotated[_StorableText, Field(min_length=1, max_length=EVENT_ID_MAX_CHARACTERS)]
    tenant: str
    # `from` cannot be the name of a field in Python.
    raw_phone: Annotated[str, Field(alias="from")]
    # The upper limit leaves room for the next seq in the database column.
    seq: Annotated[int, Field(strict=True, ge=1, lt=2**31 - 1)]
    sent_at: AwareDatetime
    text: Annotated[_StorableText, Field(min_length=1, max_length=MESSAGE_MAX_CHARACTERS)]
