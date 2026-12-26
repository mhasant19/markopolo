"""Calls a language model through the OpenAI-style chat completions API."""

import asyncio
import time
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

import httpx
from pydantic import BaseModel, Field, SecretStr, ValidationError

from src.config.constants import MODEL_CALL_TIMEOUT_SECONDS
from src.shared.infrastructure.logging.application_logger import application_logger


@dataclass(frozen=True, kw_only=True)
class ChatResult:
    """What one call gave back."""

    # None when the model was unavailable. An empty text is a reply, just not a useful one.
    reply_text: str | None
    # None when the provider did not report it. That is not the same as a cost of zero.
    cost_usd: Decimal | None
    latency_ms: int


class _Message(BaseModel):
    content: str | None = None


class _Choice(BaseModel):
    message: _Message
    # OpenRouter puts an error here when the provider broke off in the middle of a reply.
    error: Any = None


class _Usage(BaseModel):
    # In US dollars. OpenRouter reports it, but it is not part of the common API.
    cost: Decimal | None = None


class _ChatCompletion(BaseModel):
    """The parts of a reply that are used. The rest is ignored."""

    choices: list[_Choice] = Field(min_length=1)
    usage: _Usage | None = None


class ChatClient:
    """Sends requests to one model. It holds no request data, so all requests can share it."""

    def __init__(
        self,
        *,
        http_client: httpx.AsyncClient,
        base_url: str,
        model_name: str,
        api_key: SecretStr,
        timeout_seconds: float = MODEL_CALL_TIMEOUT_SECONDS,
    ) -> None:
        self.model_name = model_name
        self._http_client = http_client
        # Built here so that a malformed address stops the app from starting.
        self._url = httpx.URL(f"{base_url.rstrip('/')}/chat/completions")
        self._api_key = api_key
        self._timeout_seconds = timeout_seconds

    async def ask_for_json(self, *, system_prompt: str, user_prompt: str) -> ChatResult:
        """Send one request. A failure is logged and told by the result, never raised."""

        started_at = time.monotonic()

        try:
            # The timeout of httpx is for each wait on the network. A provider that keeps
            # sending a few bytes would never reach it, so the whole call has a limit here.
            async with asyncio.timeout(self._timeout_seconds):
                completion = await self._send(system_prompt, user_prompt)
        except (TimeoutError, httpx.HTTPError, _NoReplyError) as error:
            application_logger.warning(
                "The model is unavailable",
                model=self.model_name,
                reason=str(error) or type(error).__name__,
            )

            return ChatResult(
                reply_text=None, cost_usd=None, latency_ms=_milliseconds_since(started_at)
            )

        chat_result = ChatResult(
            reply_text=completion.choices[0].message.content or "",
            cost_usd=completion.usage.cost if completion.usage else None,
            latency_ms=_milliseconds_since(started_at),
        )
        # The audit adds the calls for a message together. Only this tells the models apart.
        application_logger.info(
            "The model answered",
            model=self.model_name,
            latency_ms=chat_result.latency_ms,
            cost_usd=None if chat_result.cost_usd is None else str(chat_result.cost_usd),
        )

        return chat_result

    async def _send(self, system_prompt: str, user_prompt: str) -> _ChatCompletion:
        response = await self._http_client.post(
            self._url,
            headers={"Authorization": f"Bearer {self._api_key.get_secret_value()}"},
            json={
                "model": self.model_name,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                "response_format": {"type": "json_object"},
            },
            timeout=self._timeout_seconds,
        )

        if response.status_code != httpx.codes.OK:
            raise _NoReplyError(f"status {response.status_code}")

        return _parse_completion(response.content)


class _NoReplyError(Exception):
    """The provider was reached, but no reply of the model came. Never leaves this file."""


def _parse_completion(body: bytes) -> _ChatCompletion:
    """Read a body sent with status 200.

    OpenRouter also uses status 200 for a failure that happens after it accepted the request.
    The body then holds an error in place of the reply, or next to half of one.
    """

    try:
        completion = _ChatCompletion.model_validate_json(body)
    except ValidationError as error:
        raise _NoReplyError("the body holds no model reply") from error

    if completion.choices[0].error is not None:
        raise _NoReplyError("the provider broke off the reply")

    return completion


def _milliseconds_since(started_at: float) -> int:
    return round((time.monotonic() - started_at) * 1000)
