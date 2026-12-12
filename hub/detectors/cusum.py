"""CHECK 2 - CUSUM on innovations. Core project feature: catches slow DRAG."""
from __future__ import annotations
from .base import CheckResult, Detector


class CUSUMDetector(Detector):
    name = "cusum"
    label = "CUSUM · innovation drift"

    def __init__(self, nis_detector):
        self.nis = nis_detector
        self.c = 0.0
        self.target = 2.0  # chi-square df=2 mean

    def reset(self) -> None:
        self.c = 0.0

    def update(self, attacked, raw, now, dt, settings):
        h, k = settings.cusum_h, settings.cusum_k
        if not attacked.get("fix", 0):
            return CheckResult(self.name, self.label, False, value=self.c, threshold=h,
                               reason="no GNSS fix; CUSUM holding")
        nis = self.nis.nis if hasattr(self.nis, "nis") else 0.0
        self.c = max(0.0, self.c + max(0.0, nis - self.target) - k)
        flag = self.c >= h
        warn = (not flag) and self.c >= 0.5 * h
        reason = "sustained innovation drift above threshold" if flag else (
            "innovation accumulating" if warn else "within control limit")
        return CheckResult(self.name, self.label, True, flag, warn, round(self.c, 4), h,
                           reason, {"k": k, "accumulating": self.c > 0})
