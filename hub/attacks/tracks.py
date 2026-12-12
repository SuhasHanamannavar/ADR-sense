"""Labelled replay-track CSV loader. REPLAY replaces GPS fields only;
IMU and barometer readings always stay live (master prompt Part 6.3)."""
from __future__ import annotations

import csv
import os
from dataclasses import dataclass


@dataclass
class TrackRow:
    ts: float
    lat: float
    lon: float
    alt: float | None
    speed: float | None
    label: str = "TRACK"


class ReplayPlayer:
    def __init__(self, rows: list[TrackRow], name: str, loop: bool = True):
        if not rows:
            raise ValueError("replay track has no rows")
        self.rows = rows
        self.name = name
        self.loop = loop
        self.started_at: float | None = None
        self.index = 0

    def start(self, now: float) -> None:
        self.started_at = now
        self.index = 0

    def sample(self, now: float) -> dict:
        assert self.started_at is not None
        elapsed = max(0.0, now - self.started_at)
        period = self.rows[-1].ts
        if self.loop:
            elapsed = elapsed % (period if period > 0 else 1.0)
        elif elapsed >= period:
            elapsed = period

        target = 0
        for i, row in enumerate(self.rows):
            if row.ts <= elapsed:
                target = i
            else:
                break
        row = self.rows[target]
        out = {"lat": row.lat, "lon": row.lon, "label": row.label}
        if row.alt is not None:
            out["alt"] = row.alt
        if row.speed is not None:
            out["speed"] = row.speed
        return out

    @property
    def duration_s(self) -> float:
        return self.rows[-1].ts if self.rows else 0.0


def list_tracks(recordings_dir: str) -> list[str]:
    if not os.path.isdir(recordings_dir):
        return []
    return sorted(f[:-4] for f in os.listdir(recordings_dir) if f.endswith(".csv"))


def load_track(recordings_dir: str, name: str) -> ReplayPlayer:
    path = os.path.join(recordings_dir, f"{name}.csv")
    rows: list[TrackRow] = []
    with open(path, newline="") as fh:
        reader = csv.DictReader(fh)
        for r in reader:
            try:
                rows.append(
                    TrackRow(
                        ts=float(r["ts"]),
                        lat=float(r["lat"]),
                        lon=float(r["lon"]),
                        alt=float(r["alt"]) if r.get("alt") not in (None, "") else None,
                        speed=float(r["speed"]) if r.get("speed") not in (None, "") else None,
                        label=(r.get("label") or "TRACK").strip(),
                    )
                )
            except (KeyError, ValueError):
                continue
    return ReplayPlayer(rows, name)
