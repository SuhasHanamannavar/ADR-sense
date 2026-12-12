"""Tiny thread-safe fan-out for dashboard WebSocket clients."""
from __future__ import annotations

import asyncio
import json
import threading


def _enqueue(q: asyncio.Queue, data: str) -> None:
    if q.full():
        try:
            q.get_nowait()
        except asyncio.QueueEmpty:
            pass
    q.put_nowait(data)


class WSBroker:
    def __init__(self):
        self._clients: dict[asyncio.Queue, asyncio.AbstractEventLoop] = {}
        self._lock = threading.Lock()

    def add(self) -> asyncio.Queue:
        loop = asyncio.get_running_loop()
        q: asyncio.Queue = asyncio.Queue(maxsize=64)
        with self._lock:
            self._clients[q] = loop
        return q

    def remove(self, q: asyncio.Queue) -> None:
        with self._lock:
            self._clients.pop(q, None)

    def broadcast(self, message: dict) -> None:
        data = json.dumps(message)
        with self._lock:
            clients = list(self._clients.items())
        for q, loop in clients:
            try:
                loop.call_soon_threadsafe(_enqueue, q, data)
            except RuntimeError:
                pass
