"""Primary command channel: outbound subscription to Supabase Realtime broadcast.

No inbound port, no public IP. Fallback LAN path lives in server.py.
If SUPABASE_URL / SUPABASE_ANON_KEY are absent, status stays offline and the
hub relies on the LAN fallback; nothing is fabricated.
"""
from __future__ import annotations

import asyncio
import json
import threading
import time

from .protocol import parse_command

CMD_TOPIC = "realtime:gnss-guard-commands"
ACK_TOPIC = "realtime:gnss-guard-acks"


class RelayClient:
    def __init__(self, settings, on_command, on_status):
        self.settings = settings
        self.on_command = on_command
        self.on_status = on_status
        self._stop = threading.Event()
        self._loop: asyncio.AbstractEventLoop | None = None
        self.thread = threading.Thread(target=self._run_thread, daemon=True)

    def start(self):
        self.thread.start()

    def stop(self):
        self._stop.set()
        if self._loop:
            self._loop.call_soon_threadsafe(self._loop.stop)

    def publish_ack(self, ack: dict) -> None:
        if not self.settings.relay_configured or not self._loop:
            return
        self._loop.call_soon_threadsafe(self._queue_ack, ack)

    def _queue_ack(self, ack):
        if hasattr(self, "_ack_queue"):
            self._ack_queue.put_nowait(ack)

    def _run_thread(self):
        if not self.settings.relay_configured:
            self.on_status("offline", "SUPABASE_URL / SUPABASE_ANON_KEY not configured")
            return
        self._loop = asyncio.new_event_loop()
        self._ack_queue: asyncio.Queue = asyncio.Queue()
        try:
            self._loop.run_until_complete(self._pump())
        except Exception:
            self.on_status("offline", "relay connection error")
        finally:
            self._loop.close()

    async def _pump(self):
        import websockets
        base = self.settings.supabase_url.rstrip("/")
        url = f"{base}/realtime/v1/websocket?apikey={self.settings.supabase_anon_key}&vsn=1.0.0"
        while not self._stop.is_set():
            try:
                async with websockets.connect(url, ping_interval=20, ping_timeout=20) as ws:
                    self.on_status("connected", "subscribed to commands")
                    await ws.send(json.dumps({
                        "event": "phx_join", "topic": CMD_TOPIC,
                        "payload": {"config": {"broadcast": {"self": True, "private": False}}},
                        "ref": "join-cmd"}))
                    await ws.send(json.dumps({
                        "event": "phx_join", "topic": ACK_TOPIC,
                        "payload": {"config": {"broadcast": {"self": False, "private": False}}},
                        "ref": "join-ack"}))
                    last = time.time()
                    while not self._stop.is_set():
                        msg = await asyncio.wait_for(ws.recv(), timeout=1.0)
                        data = json.loads(msg)
                        if data.get("event") == "broadcast":
                            payload = data.get("payload", {})
                            if data.get("topic") == CMD_TOPIC and payload.get("event") == "cmd":
                                self.on_command(payload.get("payload", {}))
                        if time.time() - last > 20:
                            await ws.send(json.dumps({"event": "heartbeat", "topic": "phoenix", "payload": {}, "ref": "hb"}))
                            last = time.time()
                        while not self._ack_queue.empty():
                            ack = self._ack_queue.get_nowait()
                            await ws.send(json.dumps({
                                "event": "broadcast", "topic": ACK_TOPIC,
                                "payload": {"event": "ack", "payload": ack}, "ref": f"ack-{ack.get('seq')}"}))
            except asyncio.TimeoutError:
                continue
            except Exception:
                self.on_status("offline", "relay dropped; reconnecting")
                await asyncio.sleep(2.0)
