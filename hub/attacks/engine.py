"""Attack engine: transforms the `attacked` copy of GPS fields BEFORE detection.

`raw` readings are never mutated. Supported modes (master prompt Part 6):
JUMP, DRAG, REPLAY, JAM, RESET.
"""
from __future__ import annotations

import copy
import time
from dataclasses import dataclass, field
from typing import Any

from ..geometry import apply_offset
from .tracks import ReplayPlayer, list_tracks, load_track


@dataclass
class AttackState:
    mode: str = "IDLE"
    offset_n: float = 0.0
    offset_e: float = 0.0
    rate: float = 0.0
    jam_frozen: dict[str, Any] | None = None
    replay: ReplayPlayer | None = None
    replay_name: str | None = None
    last_frame_ts: float | None = None
    params: dict[str, Any] = field(default_factory=dict)


class AttackEngine:
    def __init__(self, settings, recordings_dir: str):
        self.settings = settings
        self.recordings_dir = recordings_dir
        self.state = AttackState()
        self.last_fix_anchor: tuple[float, float, float] | None = None

    def _fallback_anchor(self) -> tuple[float, float, float]:
        if self.last_fix_anchor is not None:
            return self.last_fix_anchor
        try:
            player = load_track(self.recordings_dir, "sample_track")
            r = player.rows[0]
            return float(r.lat), float(r.lon), float(r.alt if r.alt is not None else 12.0)
        except Exception:
            return 43.6964, 7.2688, 12.0

    # ---- command intake -------------------------------------------------

    def execute(self, cmd: str, params: dict[str, Any], has_fix: bool = True) -> tuple[bool, str]:
        s = self.state
        now = time.time()

        if cmd == "JUMP":
            dist_m = float(params.get("distance_m", self.settings.jump_offset_m))
            s.offset_n += dist_m
            s.mode = "JUMP"
            s.params = {"distance_m": dist_m}
            return True, f"jump applied +{dist_m:.1f} m"

        if cmd == "DRAG":
            s.rate = float(params.get("rate_mps", self.settings.drag_rate_mps))
            s.mode = "DRAG"
            s.params = {"rate_mps": s.rate}
            return True, f"drag armed at {s.rate:.2f} m/s"

        if cmd == "REPLAY":
            name = params.get("track") or (list_tracks(self.recordings_dir) or ["sample_track"])[0]
            try:
                s.replay = load_track(self.recordings_dir, name)
            except (OSError, ValueError) as exc:
                s.mode = "IDLE"
                return False, f"replay track '{name}' unavailable: {exc}"
            s.replay_name = name
            s.replay.start(now)
            s.mode = "REPLAY"
            s.params = {"track": name, "duration_s": round(s.replay.duration_s, 1)}
            return True, f"replaying '{name}'"

        if cmd == "JAM":
            s.mode = "JAM"
            s.jam_frozen = None
            s.params = {}
            return True, "jam armed; receiver fields will freeze"

        if cmd == "RESET":
            s.mode = "IDLE"
            s.offset_n = 0.0
            s.offset_e = 0.0
            s.rate = 0.0
            s.jam_frozen = None
            s.replay = None
            s.replay_name = None
            s.params = {}
            return True, "offsets cleared; live stream restored"

        return False, f"unknown command {cmd}"

    # ---- per-frame transformation --------------------------------------

    def apply(self, raw: dict[str, Any], now: float) -> tuple[dict[str, Any], dict[str, Any]]:
        """Return (attacked_frame, transform_meta). raw is not mutated."""
        attacked = copy.deepcopy(raw)
        s = self.state
        meta = {
            "mode": s.mode,
            "offset_n": s.offset_n,
            "offset_e": s.offset_e,
            "transformed": False,
        }

        if raw.get("fix", 0) and raw.get("lat") is not None and raw.get("lon") is not None:
            self.last_fix_anchor = (
                float(raw["lat"]),
                float(raw["lon"]),
                float(raw["alt"]) if raw.get("alt") is not None else 0.0,
            )

        # DRAG integration (metres, converted to degrees against base lat)
        if s.mode == "DRAG" and s.last_frame_ts is not None:
            dt = max(0.0, now - s.last_frame_ts)
            s.offset_n += s.rate * dt
            meta["transformed"] = True
            meta["dt"] = dt
        s.last_frame_ts = now

        if s.mode in ("JUMP", "DRAG"):
            if raw.get("fix", 0) and raw.get("lat") is not None and raw.get("lon") is not None:
                lat = float(raw["lat"])
                lon = float(raw["lon"])
            else:
                lat, lon, anchor_alt = self._fallback_anchor()
                attacked["fix"] = 1
                if attacked.get("alt") is None:
                    attacked["alt"] = anchor_alt
                if attacked.get("speed") is None:
                    attacked["speed"] = 0.0
                meta["transformed"] = True
            n, e = s.offset_n, s.offset_e
            if n or e:
                new_lat, new_lon = apply_offset(lat, lon, n, e)
                attacked["lat"] = new_lat
                attacked["lon"] = new_lon
                attacked["offset_m_north"] = n
                attacked["offset_m_east"] = e
                meta["transformed"] = True
            elif attacked.get("fix", 0) and not raw.get("fix", 0):
                attacked["lat"] = lat
                attacked["lon"] = lon

        elif s.mode == "REPLAY" and s.replay is not None:
            sample = s.replay.sample(now)
            attacked["fix"] = 1
            attacked["lat"] = sample["lat"]
            attacked["lon"] = sample["lon"]
            if "alt" in sample:
                attacked["alt"] = sample["alt"]
            if "speed" in sample:
                attacked["speed"] = sample["speed"]
            attacked["replay_label"] = sample.get("label", "TRACK")
            meta["transformed"] = True
            meta["track"] = s.replay_name

        elif s.mode == "JAM":
            if s.jam_frozen is None and raw.get("fix", 0):
                s.jam_frozen = {
                    "lat": raw.get("lat"),
                    "lon": raw.get("lon"),
                    "alt": raw.get("alt"),
                    "speed": raw.get("speed", 0.0),
                }
            if s.jam_frozen:
                attacked.update(s.jam_frozen)
            attacked["fix"] = 0
            attacked["sats"] = 0
            attacked["hdop"] = None
            attacked["snr"] = []
            meta["transformed"] = True

        return attacked, meta
