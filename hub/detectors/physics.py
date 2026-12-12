"""CHECK 4 - physics gates: impossible speed / acceleration / teleport."""
from __future__ import annotations
from ..geometry import enu_offset_m, haversine_m
from .base import CheckResult, Detector


class PhysicsDetector(Detector):
    name = "physics"
    label = "Physics gates"

    def __init__(self):
        self.origin = None
        self.prev = None
        self.prev_speed = 0.0

    def reset(self) -> None:
        self.origin = None
        self.prev = None
        self.prev_speed = 0.0

    def update(self, attacked, raw, now, dt, settings):
        if not attacked.get("fix", 0):
            return CheckResult(self.name, self.label, False, reason="no fix; physics coasting")
        lat, lon = float(attacked["lat"]), float(attacked["lon"])
        if self.origin is None:
            self.origin = (lat, lon)
            self.prev = (lat, lon, now)
            return CheckResult(self.name, self.label, True, value=0.0, reason="primed")
        prev_lat, prev_lon, prev_t = self.prev
        dist = haversine_m(prev_lat, prev_lon, lat, lon)
        ddt = max(now - prev_t, 1e-3) if now > prev_t else max(dt, 1e-3)
        speed = dist / ddt
        accel = abs(speed - self.prev_speed) / ddt
        self.prev_speed = speed
        self.prev = (lat, lon, now)

        reasons = []
        flag = False
        if speed > settings.phys_max_speed_mps:
            flag = True
            reasons.append(f"speed {speed:.1f} m/s exceeds {settings.phys_max_speed_mps}")
        if accel > settings.phys_max_accel_mps2:
            flag = True
            reasons.append(f"acceleration {accel:.1f} m/s^2 exceeds limit")
        if dist > settings.phys_teleport_m:
            flag = True
            reasons.append(f"teleport {dist:.1f} m between fixes")
        warn = (not flag) and speed > 0.7 * settings.phys_max_speed_mps
        value = max(speed, accel, dist / max(dt, 0.2) * 0.1)
        return CheckResult(self.name, self.label, True, flag, warn, round(speed, 2),
                           settings.phys_max_speed_mps, "; ".join(reasons) or "motion physically plausible",
                           {"speed_mps": round(speed, 2), "accel_mps2": round(accel, 2),
                            "step_m": round(dist, 2)})
