"""The 12 events the client sent as examples, in the order of their file."""

import json
from pathlib import Path
from typing import Any

_EVENTS_FILE = Path(__file__).parents[3] / "task" / "data" / "events.jsonl"

SAMPLE_EVENTS: list[dict[str, Any]] = [
    json.loads(line)
    for line in _EVENTS_FILE.read_text(encoding="utf-8").splitlines()
    if line.strip()
]
