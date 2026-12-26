"""A language model for tests. It replies from a script and uses no network."""

import json
from typing import Any

import httpx
from pydantic import SecretStr

from src.shared.infrastructure.language_models.chat_client import ChatClient

TEST_MODEL_KEY = "test-model-key"


class ScriptedModel:
    """Gives one scripted reply per call, and records the requests.

    An error in the script is raised as a network failure. A call beyond the end of the
    script fails the test.
    """

    def __init__(self, *script: httpx.Response | httpx.HTTPError) -> None:
        self._script = list(script)
        self.requests: list[httpx.Request] = []
        self.http_client = httpx.AsyncClient(transport=httpx.MockTransport(self._reply))

    def build_chat_client(self, **values: Any) -> ChatClient:
        defaults = {
            "http_client": self.http_client,
            "base_url": "http://model.test/v1",
            "model_name": "test/model",
            "api_key": SecretStr(TEST_MODEL_KEY),
        }

        return ChatClient(**defaults | values)

    def _reply(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        assert self._script, "the model was called more often than the script allows"
        reply = self._script.pop(0)

        if isinstance(reply, httpx.HTTPError):
            raise reply

        return reply


def build_model_reply(text: str | None, cost: float | None = 0.0001) -> httpx.Response:
    """Build a reply in the shape of the chat completions API."""

    usage = {"total_tokens": 100} | ({} if cost is None else {"cost": cost})

    return httpx.Response(200, json={"choices": [{"message": {"content": text}}], "usage": usage})


def build_judge_reply(verdict: str, quote: str) -> httpx.Response:
    return build_model_reply(json.dumps({"verdict": verdict, "quote": quote}))


def build_intent_reply(**values: Any) -> httpx.Response:
    return build_model_reply(json.dumps({"language": "english", "intent": "other"} | values))
