"""Shared data contracts: sensor-frame validation and command envelopes.

Pure stdlib so tests never import FastAPI / pyserial / websockets.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any

MODES = ("JUMP", "DRAG", "REPLAY", "JAM", "RESET")
ACK_STATUSES = ("RECEIVED", "ARMED", "APPLIED", "FAILED")

_LAT_RANGE = (-90.0, 90.0)
_LON_RANGE = (-180.0, 180.0)


@dataclass
class FrameValidation:
    ok: bool
    errors: list[str] = field(default_factory=list)
    value: dict[str, Any] | None = None


def validate_sensor_frame(raw: dict[str, Any]) -> FrameValidation:
    """Validate one ESP32 JSON line. Structural problems -> rejected line;
    absent optional sensors -> reported as unavailable by detectors."""
    errors: list[str] = []
    if not isinstance(raw, dict):
        return FrameValidation(False, ["frame is not a JSON object"])

    lat = raw.get("lat")
    lon = raw.get("lon")
    fix = raw.get("fix", 0)

    if lat is not None:
        if not isinstance(lat, (int, float)) or not (_LAT_RANGE[0] <= lat <= _LAT_RANGE[1]):
            errors.append("lat out of range or non-numeric")
    if lon is not None:
        if not isinstance(lon, (int, float)) or not (_LON_RANGE[0] <= lon <= _LON_RANGE[1]):
            errors.append("lon out of range or non-numeric")
    if not isinstance(fix, int) or fix not in (0, 1, 2, 3):
        errors.append("fix must be int 0..3")

    for numeric in ("alt", "speed", "hdop"):
        v = raw.get(numeric)
        if v is not None and not isinstance(v, (int, float)):
            errors.append(f"{numeric} must be numeric when present")

    sats = raw.get("sats")
    if sats is not None and (not isinstance(sats, int) or sats < 0):
        errors.append("sats must be a non-negative int")

    if "snr" in raw and raw["snr"] is not None and not isinstance(raw["snr"], list):
        errors.append("snr must be a list when present")

    imu = raw.get("imu")
    if imu is not None and not isinstance(imu, dict):
        errors.append("imu must be an object when present")
    baro = raw.get("baro")
    if baro is not None and not isinstance(baro, dict):
        errors.append("baro must be an object when present")

    return FrameValidation(not errors, errors, raw if not errors else None)


@dataclass
class Command:
    cmd: str
    params: dict[str, Any]
    ts: float
    seq: int
    source: str  # "relay" | "lan"


def parse_command(envelope: dict[str, Any], source: str) -> Command | None:
    """Validate the command envelope; return None on failure (logged by caller)."""
    if not isinstance(envelope, dict):
        return None
    cmd = envelope.get("cmd")
    if cmd not in MODES:
        return None
    params = envelope.get("params") or {}
    if not isinstance(params, dict):
        return None
    seq = envelope.get("seq")
    if not isinstance(seq, int) or seq < 0:
        return None
    ts = envelope.get("ts")
    if not isinstance(ts, (int, float)):
        ts = time.time() * 1000.0
    return Command(cmd=cmd, params=params, ts=float(ts), seq=seq, source=source)


def make_ack(command: Command, status: str, detail: str = "") -> dict[str, Any]:
    if status not in ACK_STATUSES:
        raise ValueError(f"bad ack status {status}")
    return {
        "seq": command.seq,
        "cmd": command.cmd,
        "status": status,
        "detail": detail,
        "ts": time.time() * 1000.0,
    }
