"""CHECK 5 - signal health: abrupt sats / HDOP / SNR degradation."""
from __future__ import annotations
from collections import deque
from .base import CheckResult, Detector


class SignalHealthDetector(Detector):
    name = "signal"
    label = "Signal health"

    def __init__(self, window: int = 30):
        self.sats = deque(maxlen=window)
        self.hdop = deque(maxlen=window)
        self.snr = deque(maxlen=window)

    def reset(self) -> None:
        self.sats.clear(); self.hdop.clear(); self.snr.clear()

    @staticmethod
    def _median(d):
        if not d: return None
        s = sorted(d); return s[len(s) // 2]

    def update(self, attacked, raw, now, dt, settings):
        sats = attacked.get("sats")
        hdop = attacked.get("hdop")
        snr = attacked.get("snr")
        available = sats is not None
        if not available:
            return CheckResult(self.name, self.label, False, reason="satellite metadata unavailable")
        self.sats.append(sats)
        if isinstance(hdop, (int, float)): self.hdop.append(hdop)
        if isinstance(snr, list) and snr:
            self.snr.append(sum(snr) / len(snr))

        reasons = []; flag = False
        base_sats = self._median(list(self.sats)[:-1]) if len(self.sats) > 1 else None
        if base_sats is not None and sats <= base_sats - 3:
            flag = True; reasons.append(f"sats dropped {base_sats} -> {sats}")
        base_hdop = self._median(list(self.hdop)[:-1]) if len(self.hdop) > 1 else None
        if base_hdop and isinstance(hdop, (int, float)) and hdop > 2.0 * base_hdop:
            reasons.append(f"HDOP degraded {base_hdop:.1f} -> {hdop:.1f}")
            flag = True
        base_snr = self._median(list(self.snr)[:-1]) if len(self.snr) > 1 else None
        cur_snr = self.snr[-1] if self.snr else None
        if base_snr is not None and cur_snr is not None and cur_snr < base_snr - 6.0:
            reasons.append(f"SNR mean dropped {base_snr:.0f} -> {cur_snr:.0f} dB")
            flag = True
        warn = (not flag) and bool(reasons)
        value = float(sats)
        return CheckResult(self.name, self.label, True, flag, warn, value, None,
                           "; ".join(reasons) or "signal metrics stable",
                           {"hdop": hdop, "snr_mean": round(cur_snr, 1) if cur_snr else None})
