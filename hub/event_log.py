"""Persisted JSONL event log plus an in-memory ring buffer for the UI."""
from __future__ import annotations

import json
import os
import time
from collections import deque


class EventLog:
    def __init__(self, path: str, capacity: int = 40):
        self.path = path
        self.ring: deque = deque(maxlen=capacity)
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)

    def add(self, kind: str, **data) -> dict:
        event = {"ts": time.time() * 1000.0, "kind": kind, **data}
        self.ring.append(event)
        try:
            with open(self.path, "a") as fh:
                fh.write(json.dumps(event) + "\n")
        except OSError:
            pass
        return event

    def recent(self) -> list:
        return list(self.ring)
