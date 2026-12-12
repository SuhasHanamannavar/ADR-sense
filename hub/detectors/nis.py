"""CHECK 1 — NIS (Normalized Innovation Squared).

2-D constant-velocity Kalman filter in local ENU metres; innovation
chi-square statistic against a configurable threshold. Catches JUMP-like
sudden position inconsistencies.
"""
from __future__ import annotations

import math

from ..geometry import enu_offset_m
from .base import CheckResult, Detector


class NISDetector(Detector):
    name = "nis"
    label = "NIS · Kalman innovation"

    def __init__(self):
        self.origin: tuple[float, float] | None = None
        self.x = [0.0, 0.0, 0.0, 0.0]
        self.P = [[25.0, 0, 0, 0], [0, 25.0, 0, 0], [0, 0, 9.0, 0], [0, 0, 0, 9.0]]
        self.available = False
        self.nis = 0.0

    def reset(self) -> None:
        self.origin = None
        self.x = [0.0, 0.0, 0.0, 0.0]
        self.P = [[25.0, 0, 0, 0], [0, 25.0, 0, 0], [0, 0, 9.0, 0], [0, 0, 0, 9.0]]
        self.available = False
        self.nis = 0.0

    @staticmethod
    def _mat_mul(A, B):
        n, m, p = len(A), len(B), len(B[0])
        out = [[0.0] * p for _ in range(n)]
        for i in range(n):
            for k in range(m):
                if A[i][k]:
                    for j in range(p):
                        out[i][j] += A[i][k] * B[k][j]
        return out

    @staticmethod
    def _vec(A, v):
        return [sum(A[i][j] * v[j] for j in range(len(v))) for i in range(len(A))]

    def update(self, attacked, raw, now, dt, settings):
        threshold = settings.nis_threshold
        if not attacked.get("fix", 0):
            return CheckResult(
                self.name, self.label, available=False, value=self.nis,
                threshold=threshold, reason="no GNSS fix; filter coasting",
            )

        lat, lon = float(attacked["lat"]), float(attacked["lon"])
        if self.origin is None:
            self.origin = (lat, lon)
        e, n = enu_offset_m(self.origin[0], self.origin[1], lat, lon)

        if not self.available:
            # first fix: seed filter at measurement
            self.x = [e, n, 0.0, 0.0]
            self.available = True
            self.nis = 0.0
            return CheckResult(self.name, self.label, True, False, False, 0.0, threshold,
                               "filter seeded", {"e": e, "n": n})
        dt = max(dt, 1e-3)

        F = [[1, 0, dt, 0], [0, 1, 0, dt], [0, 0, 1, 0], [0, 0, 0, 1]]
        q = 0.5
        Q = [
            [q * dt**3 / 3, 0, q * dt**2 / 2, 0],
            [0, q * dt**3 / 3, 0, q * dt**2 / 2],
            [q * dt**2 / 2, 0, q * dt, 0],
            [0, q * dt**2 / 2, 0, q * dt],
        ]
        self.x = self._vec(F, self.x)
        FT = [[F[j][i] for j in range(4)] for i in range(4)]
        FPFt = self._mat_mul(self._mat_mul(F, self.P), FT)
        self.P = [[FPFt[i][j] + Q[i][j] for j in range(4)] for i in range(4)]

        H = [[1, 0, 0, 0], [0, 1, 0, 0]]
        R = [[9.0, 0.0], [0.0, 9.0]]
        HPHt = [[sum(H[i][k] * self.P[k][j] * H[0][j] if False else 0 for j in range(4)) for j in range(2)] for i in range(2)]
        # S = H P H^T + R (2x2)
        S = [[0.0, 0.0], [0.0, 0.0]]
        for i in range(2):
            for j in range(2):
                s = 0.0
                for k in range(4):
                    for m in range(4):
                        s += H[i][k] * self.P[k][m] * H[j][m]
                S[i][j] = s + R[i][j]

        z = [e, n]
        hx = [self.x[0], self.x[1]]
        nu = [z[0] - hx[0], z[1] - hx[1]]
        det = S[0][0] * S[1][1] - S[0][1] * S[1][0]
        if abs(det) < 1e-12:
            det = 1e-12
        Sinv = [[S[1][1] / det, -S[0][1] / det], [-S[1][0] / det, S[0][0] / det]]
        nis = nu[0] * (Sinv[0][0] * nu[0] + Sinv[0][1] * nu[1]) + \
              nu[1] * (Sinv[1][0] * nu[0] + Sinv[1][1] * nu[1])
        self.nis = nis

        # Kalman gain K = P H^T S^-1 (4x2)
        PHt = [[self.P[i][0], self.P[i][1]] for i in range(4)]
        K = [[PHt[i][k] * Sinv[k][j] for k in range(2) for j in range(2)] for i in range(4)]
        # simpler explicit K rows
        K = []
        for i in range(4):
            row = [0.0, 0.0]
            for j in range(2):
                row[j] = PHt[i][0] * Sinv[0][j] + PHt[i][1] * Sinv[1][j]
            K.append(row)
        for i in range(4):
            self.x[i] += K[i][0] * nu[0] + K[i][1] * nu[1]
        IKH = [[1.0 if i == j else 0.0 for j in range(4)] for i in range(4)]
        for i in range(4):
            for j in range(4):
                s = 0.0
                for k in range(2):
                    s += K[i][k] * H[k][j]
                IKH[i][j] -= s
        newP = [[0.0] * 4 for _ in range(4)]
        for i in range(4):
            for j in range(4):
                newP[i][j] = sum(IKH[i][k] * self.P[k][j] for k in range(4))
        self.P = newP

        flag = nis > threshold
        warn = (not flag) and nis > 0.6 * threshold
        reason = "innovation exceeds chi-square threshold" if flag else (
            "innovation elevated" if warn else "innovation within threshold")
        return CheckResult(self.name, self.label, True, flag, warn, round(nis, 4), threshold,
                           reason, {"nu_north": round(nu[1], 2), "nu_east": round(nu[0], 2)})
