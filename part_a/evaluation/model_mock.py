"""A stand-in for all four language models, for tests of load and not of understanding.

    PORT=19001 python evaluation/model_mock.py

It answers like a chat completions API, after the time a real model would take. Each judge finds
that the policy is silent, so a cancellation is carried out and a refund waits for approval.
"""

import json
import os
import re
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

_ANSWER_SECONDS = 1.0


class ModelMock(BaseHTTPRequestHandler):
    def do_POST(self) -> None:
        request = json.loads(self.rfile.read(int(self.headers["Content-Length"])))

        # How the eval makes a model unavailable.
        if self.headers["Authorization"] == "Bearer wrong-key":
            self.send_response(401)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return

        system_message, user_message = (message["content"] for message in request["messages"])
        is_judge = system_message.startswith("You check one action")
        answer = {"verdict": "not_covered", "quote": ""} if is_judge else _read(user_message)

        time.sleep(_ANSWER_SECONDS)
        body = json.dumps(
            {
                "choices": [{"message": {"content": json.dumps(answer)}}],
                "usage": {"cost": 0.0001},
            }
        ).encode()

        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_: object) -> None:
        """Keep the log empty."""


def _read(prompt: str) -> dict[str, str]:
    """Name the intent by one word of the message."""

    message = prompt.rpartition("## The new message\n")[2]
    order_id = re.search(r"ORD-\d+", message)
    intent = "order_lookup"

    if "cancel" in message:
        intent = "cancellation"
    elif "refund" in message:
        intent = "refund_request"

    return {
        "language": "english",
        "intent": intent,
        "order_id": order_id.group() if order_id else "",
    }


class _Server(ThreadingHTTPServer):
    # The default of 5 would make a burst of calls wait before they are even accepted.
    request_queue_size = 256


if __name__ == "__main__":
    _Server(("127.0.0.1", int(os.environ["PORT"])), ModelMock).serve_forever()
