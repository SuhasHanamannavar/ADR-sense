"""CHECK 2 - CUSUM on innovations and uncorroborated drift. Core project feature: catches slow DRAG."""
from __future__ import annotations
import math
from .base import CheckResult, Detector


class CUSUMDetector(Detector):
    name = "cusum"
    label = "CUSUM · innovation drift"

    def __init__(self, nis_detector):
        self.nis = nis_detector
        self.c = 0.0
        self.nis_c = 0.0
        self.drift_c = 0.0
        self.rest_g: float | None = None
        self.target = 2.0  # chi-square df=2 mean

    def reset(self) -> None:
        self.c = 0.0
        self.nis_c = 0.0
        self.drift_c = 0.0
        self.rest_g = None

    def update(self, attacked, raw, now, dt, settings):
        h, k = settings.cusum_h, settings.cusum_k
        if not attacked.get("fix", 0):
            return CheckResult(self.name, self.label, False, value=round(self.c, 4), threshold=h,
                               reason="no GNSS fix; CUSUM holding")
        nis = self.nis.nis if hasattr(self.nis, "nis") else 0.0
        self.nis_c = max(0.0, self.nis_c + max(0.0, nis - self.target) - k)

        if dt > 0 and hasattr(self.nis, "x") and getattr(self.nis, "available", False):
            kf_speed = math.hypot(self.nis.x[2], self.nis.x[3])
            expected_speed = None
            imu = attacked.get("imu")
            if isinstance(imu, dict):
                try:
                    ax = float(imu.get("ax", 0.0))
                    ay = float(imu.get("ay", 0.0))
                    az = float(imu.get("az", 9.80665))
                    gx = float(imu.get("gx", 0.0))
                    gy = float(imu.get("gy", 0.0))
                    gz = float(imu.get("gz", 0.0))
                    accel_norm = math.sqrt(ax * ax + ay * ay + az * az)
                    gyro = math.sqrt(gx * gx + gy * gy + gz * gz)
                    if self.rest_g is None and 8.5 <= accel_norm <= 11.0 and gyro < 0.08:
                        self.rest_g = accel_norm
                    ref_g = self.rest_g if self.rest_g is not None else 9.80665
                    accel_dyn = abs(accel_norm - ref_g)
                    if accel_dyn < 0.35 and gyro < 0.08:
                        expected_speed = 0.0
                except (TypeError, ValueError):
                    pass
            if expected_speed is None and attacked.get("speed") is not None:
                try:
                    expected_speed = float(attacked["speed"])
                except (TypeError, ValueError):
                    expected_speed = None
            if expected_speed is not None:
                v_excess = max(0.0, kf_speed - expected_speed - 0.12)
                self.drift_c = max(0.0, self.drift_c + (v_excess - 0.08) * dt * 1.5)

        self.c = max(self.nis_c, self.drift_c)
        flag = self.c >= h
        warn = (not flag) and self.c >= 0.5 * h
        reason = "sustained innovation drift above threshold" if flag else (
            "innovation accumulating" if warn else "within control limit")
        return CheckResult(self.name, self.label, True, flag, warn, round(self.c, 4), h,
                           reason, {"k": k, "accumulating": self.c > 0})
