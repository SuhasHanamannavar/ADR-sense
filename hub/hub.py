"""hub.py - sole serial owner, attack engine, six detectors, fusion, broadcast,
relay subscriber, LAN fallback. Entry point: python -m hub.hub"""
from __future__ import annotations

import threading
import time

from .config import load
from .event_log import EventLog
from .fusion import fuse
from .protocol import parse_command, make_ack
from .relay_client import RelayClient
from .serial_reader import SerialReader
from .ws_broker import WSBroker
from .attacks.engine import AttackEngine
from .detectors.nis import NISDetector
from .detectors.cusum import CUSUMDetector
from .detectors.barometer import BarometerDetector
from .detectors.physics import PhysicsDetector
from .detectors.signal_health import SignalHealthDetector
from .detectors.replay_check import ReplayDetector


class Hub:
    def __init__(self):
        self.settings = load()
        self.engine = AttackEngine(self.settings, self.settings.replay_repo)
        self.nis = NISDetector()
        self.checks = {
            "nis": self.nis,
            "cusum": CUSUMDetector(self.nis),
            "barometer": BarometerDetector(),
            "physics": PhysicsDetector(),
            "signal": SignalHealthDetector(),
            "replay": ReplayDetector(),
        }
        self.broker = WSBroker()
        self.log = EventLog("data/events.jsonl")
        self.reader = SerialReader(self.settings, self.on_frame, self._serial_status)
        self.relay = RelayClient(self.settings, self.on_relay_command, self._relay_status, self.status_dict)
        self.status = {"serial": "disconnected", "serial_detail": "no device yet",
                       "relay": "offline", "relay_detail": ""}
        self.last_raw_fix_ts: float | None = None
        self.last_raw_has_fix: bool = False
        self.jam_start: float | None = None
        self.previous_state = "BOOT"
        self.previous_mode = "IDLE"
        self.last_frame_ts: float | None = None
        self.last_frame: dict | None = None
        self.verdict_seq = 0
        self.pending_applied: dict[int, tuple] = {}
        self.lock = threading.Lock()

    def start(self):
        self.reader.start()
        self.relay.start()

    def stop(self):
        self.reader.stop()
        self.relay.stop()

    def _serial_status(self, state: str, detail: str):
        self.status["serial"] = state
        self.status["serial_detail"] = detail
        self.log.add("serial", state=state, detail=detail)
        msg = {"type": "status", "status": self.status_dict()}
        self.broker.broadcast(msg)
        self.relay.publish_telemetry(msg)

    def _relay_status(self, state: str, detail: str):
        self.status["relay"] = state
        self.status["relay_detail"] = detail
        msg = {"type": "status", "status": self.status_dict()}
        self.broker.broadcast(msg)
        self.relay.publish_telemetry(msg)

    # ---- commands -----------------------------------------------------

    def handle_command(self, cmd, source: str) -> dict:
        with self.lock:
            has_fix = True if self.last_frame_ts is None else self.last_raw_has_fix
            ok, detail = self.engine.execute(cmd.cmd, cmd.params, has_fix=has_fix)
            self.relay.publish_ack(make_ack(cmd, "RECEIVED", f"{source} queue ok"))
            if ok:
                self._maybe_reset_detectors(cmd.cmd)
                self.log.add("command", cmd=cmd.cmd, source=source, detail=detail, seq=cmd.seq)
                if cmd.cmd == "RESET":
                    self.pending_applied.clear()
                    ack = make_ack(cmd, "APPLIED", detail)
                    self.relay.publish_ack(ack)
                    return ack
                self.relay.publish_ack(make_ack(cmd, "ARMED", detail))
                self.pending_applied[cmd.seq] = (cmd, detail)
                return make_ack(cmd, "ARMED", detail)
            self.relay.publish_ack(make_ack(cmd, "FAILED", detail))
            self.log.add("command_failed", cmd=cmd.cmd, detail=detail, seq=cmd.seq)
            return make_ack(cmd, "FAILED", detail)

    def _maybe_reset_detectors(self, cmd: str):
        if cmd != "RESET":
            return
        for d in self.checks.values():
            d.reset()
        self.jam_start = None

    def on_relay_command(self, envelope: dict):
        cmd = parse_command(envelope, "relay")
        if cmd:
            self.handle_command(cmd, "relay")
        else:
            self.log.add("command_invalid", envelope=envelope)

    def handle_lan_command(self, envelope: dict) -> dict:
        cmd = parse_command(envelope, "lan")
        if not cmd:
            return {"status": "FAILED", "detail": "invalid command envelope"}
        return self.handle_command(cmd, "lan")

    # ---- frames --------------------------------------------------------

    def on_frame(self, raw: dict, now: float):
        with self.lock:
            dt = 0.0 if self.last_frame_ts is None else max(0.0, now - self.last_frame_ts)
            self.last_frame_ts = now
            self.last_raw_has_fix = bool(raw.get("fix", 0))
            if self.last_raw_has_fix:
                self.last_raw_fix_ts = now

            attacked, meta = self.engine.apply(raw, now)
            results = {name: d.update(attacked, raw, now, dt, self.settings)
                       for name, d in self.checks.items()}

            dh = 0.0 if self.last_raw_fix_ts is None else now - self.last_raw_fix_ts
            if self.engine.state.mode == "JAM":
                if self.jam_start is None:
                    self.jam_start = now
                dr_timer = now - self.jam_start
            else:
                self.jam_start = None
                dr_timer = 0.0

            verdict = fuse(results, self.engine.state.mode, dh, dr_timer)

            if verdict["state"] != self.previous_state:
                self.log.add("state", state=verdict["state"], reasons=verdict["reasons"])
                ev_msg = {"type": "event", "event":
                          {"kind": "state", "state": verdict["state"],
                           "reasons": verdict["reasons"], "ts": verdict["ts"]}}
                self.broker.broadcast(ev_msg)
                self.relay.publish_telemetry(ev_msg)
                self.previous_state = verdict["state"]
            mode = self.engine.state.mode
            if mode != self.previous_mode:
                self.log.add("mode", mode=mode)
                ev_msg = {"type": "event", "event":
                          {"kind": "mode", "mode": mode, "ts": time.time() * 1000.0}}
                self.broker.broadcast(ev_msg)
                self.relay.publish_telemetry(ev_msg)
                self.previous_mode = mode

            if meta.get("transformed") and self.pending_applied:
                for seq, (cmd_obj, detail) in list(self.pending_applied.items()):
                    self.relay.publish_ack(make_ack(cmd_obj, "APPLIED", detail))
                    self.pending_applied.pop(seq)

            frame_msg = {"type": "frame", "raw": raw, "attacked": attacked,
                         "verdict": verdict, "attack_meta": meta,
                         "status": self.status_dict()}
            self.last_frame = frame_msg
            self.broker.broadcast(frame_msg)
            self.relay.publish_telemetry(frame_msg)

            # verdict back-channel to ESP32 (same sole serial owner)
            self.verdict_seq += 1
            self.reader.write_line({
                "verdict": verdict["state"], "attack_type": verdict["attack_type"],
                "nis": verdict["nis"], "cusum": verdict["cusum"], "dh": verdict["dh"],
                "dr_timer": verdict["dr_timer"], "sigma": verdict["sigma"],
                "reasons": verdict["reasons"], "seq": self.verdict_seq,
            })

    def status_dict(self) -> dict:
        return {**self.status, "mode": self.engine.state.mode,
                "uptime": time.time(), "previous_state": self.previous_state}


def main():
    hub = Hub()
    hub.start()
    import uvicorn
    from .server import create_app
    uvicorn.run(create_app(hub), host=hub.settings.http_host, port=hub.settings.http_port,
                log_level="info")


if __name__ == "__main__":
    main()
