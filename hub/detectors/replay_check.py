"""CHECK 6 - replay check: IMU says stationary while GPS says moving."""
from __future__ import annotations
import math
from .base import CheckResult, Detector


class ReplayDetector(Detector):
    name = "replay"
    label = "Replay · IMU vs GPS motion"

    def __init__(self):
        self.suspicion = 0
        self.rest_g: float | None = None

    def reset(self) -> None:
        self.suspicion = 0
        self.rest_g = None

    def update(self, attacked, raw, now, dt, settings):
        imu = attacked.get("imu")
        speed = attacked.get("speed") or 0.0
        if not isinstance(imu, dict):
            return CheckResult(self.name, self.label, False, reason="IMU unavailable")
        try:
            ax, ay, az = float(imu.get("ax", 0)), float(imu.get("ay", 0)), float(imu.get("az", 9.80665))
            gx, gy, gz = (float(imu.get(k, 0)) for k in ("gx", "gy", "gz"))
        except (TypeError, ValueError):
            return CheckResult(self.name, self.label, False, reason="IMU fields unreadable")
        accel_norm = math.sqrt(ax * ax + ay * ay + az * az)
        gyro = math.sqrt(gx * gx + gy * gy + gz * gz)
        if self.rest_g is None and 8.5 <= accel_norm <= 11.0 and gyro < 0.08:
            self.rest_g = accel_norm
        ref_g = self.rest_g if self.rest_g is not None else 9.80665
        accel_dyn = abs(accel_norm - ref_g)
        stationary = accel_dyn < 0.35 and gyro < 0.08
        gps_moving = speed >= 0.35
        if stationary and gps_moving:
            self.suspicion += 1
        elif self.suspicion > 0:
            self.suspicion -= 1
        limit = settings.replay_suspicion_limit
        flag = self.suspicion >= limit
        warn = (not flag) and self.suspicion >= max(2, limit // 2)
        return CheckResult(self.name, self.label, True, flag, warn, float(self.suspicion), float(limit),
                           "IMU stationary while GPS reports motion" if flag else
                           ("motion disagreement accumulating" if warn else "IMU and GPS agree"),
                           {"stationary_imu": stationary, "gps_speed": round(speed, 2)})
