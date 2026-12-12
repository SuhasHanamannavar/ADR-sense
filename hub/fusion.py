"""Sensor fusion: six check results -> PROCEED / NOT TRUSTED / WARNING.

Missing data never causes WARNING; it marks the check unavailable and lowers
sigma (confidence). Hard evidence triggers WARNING; soft evidence triggers NOT TRUSTED.
"""
from __future__ import annotations

import time

WEIGHTS = {"nis": 0.25, "cusum": 0.25, "barometer": 0.12,
           "physics": 0.18, "signal": 0.10, "replay": 0.10}

ATTACK_BY_CHECK = {
    "nis": "JUMP", "cusum": "DRAG", "replay": "REPLAY",
    "signal": "JAM", "physics": "JUMP", "barometer": "ALT_SPOOF",
}


def fuse(results: dict, mode: str, dh: float, dr_timer: float) -> dict:
    hard, soft, reasons = [], [], []
    sigma_num = sigma_den = 0.0
    details = {}
    for name, r in results.items():
        w = WEIGHTS.get(name, 0.08)
        details[name] = {
            "available": r.available, "flag": r.flag, "warn": r.warn,
            "value": r.value, "threshold": r.threshold, "reason": r.reason,
            "detail": r.detail,
        }
        if not r.available:
            reasons.append(f"{r.label}: unavailable")
            continue
        sigma_den += w
        sigma_num += w * (0.5 if r.warn else (1.0 if not r.flag else 0.15))
        if r.flag:
            hard.append(name)
            reasons.append(f"{r.label}: {r.reason}")
        elif r.warn:
            soft.append(name)
            reasons.append(f"{r.label}: {r.reason}")

    if mode == "JAM" and "signal" not in hard:
        if dr_timer >= 2.0:
            hard.append("signal")
            reasons.insert(0, "Signal health: GNSS jamming active")
        else:
            soft.append("signal")
            reasons.insert(0, "Signal health: GNSS signal jammed / lost lock")

    state = "WARNING" if hard else ("NOT TRUSTED" if soft else "PROCEED")

    attack_type = "NONE"
    if mode not in ("IDLE", ""):
        attack_type = mode
    else:
        for name in hard or soft:
            if name in ATTACK_BY_CHECK:
                attack_type = ATTACK_BY_CHECK[name]
                break

    sigma = round(sigma_num / sigma_den, 3) if sigma_den > 0 else 0.0
    nis_r = results.get("nis")
    cusum_r = results.get("cusum")
    return {
        "state": state,
        "attack_type": attack_type,
        "nis": nis_r.value if nis_r else 0.0,
        "nis_threshold": nis_r.threshold if nis_r else None,
        "cusum": cusum_r.value if cusum_r else 0.0,
        "dh": round(dh, 2),
        "dr_timer": round(dr_timer, 2),
        "sigma": sigma,
        "reasons": reasons[:6],
        "checks": details,
        "ts": time.time() * 1000.0,
    }
