"""CHECK 3 - barometric vs GPS altitude (altitude-spoofing check)."""
from __future__ import annotations
from ..geometry import pressure_to_altitude_m
from .base import CheckResult, Detector


class BarometerDetector(Detector):
    name = "barometer"
    label = "Barometer · altitude agreement"

    def __init__(self):
        self.baseline: list[float] = []
        self.available = False

    def reset(self) -> None:
        self.baseline = []

    def update(self, attacked, raw, now, dt, settings):
        baro = attacked.get("baro")
        gps_alt = attacked.get("alt")
        if not isinstance(baro, dict) or "pressure_hpa" not in baro or gps_alt is None:
            return CheckResult(self.name, self.label, False, reason="barometer or GPS altitude unavailable")
        try:
            baro_alt = pressure_to_altitude_m(float(baro["pressure_hpa"]))
        except (TypeError, ValueError):
            return CheckResult(self.name, self.label, False, reason="pressure unreadable")
        if len(self.baseline) < 20 and attacked.get("fix", 0):
            self.baseline.append(float(gps_alt) - baro_alt)
        offset = sorted(self.baseline)[len(self.baseline) // 2] if self.baseline else (float(gps_alt) - baro_alt)
        raw_gap = float(gps_alt) - baro_alt
        delta = raw_gap - offset
        thr = settings.baro_alt_delta_m
        flag = abs(delta) > thr
        warn = (not flag) and abs(delta) > 0.6 * thr
        return CheckResult(self.name, self.label, True, flag, warn, round(delta, 2), thr,
                           "GPS altitude disagrees with pressure altitude" if flag else
                           ("moderate altitude gap" if warn else "altitude sources agree"),
                           {"gps_alt": gps_alt, "baro_alt": round(baro_alt, 2),
                            "baseline_offset": round(offset, 2), "raw_gap": round(raw_gap, 2)})
