"""Configuration: environment-driven, documented, all defaults explicit."""
from __future__ import annotations

import os
from dataclasses import dataclass, field


def _float(name: str, default: float) -> float:
    try:
        return float(os.environ.get(name, default))
    except (TypeError, ValueError):
        return default


def _int(name: str, default: int) -> int:
    try:
        return int(os.environ.get(name, default))
    except (TypeError, ValueError):
        return default


@dataclass
class Settings:
    # Relay (Supabase Realtime)
    supabase_url: str = field(default_factory=lambda: os.environ.get("SUPABASE_URL", ""))
    supabase_anon_key: str = field(default_factory=lambda: os.environ.get("SUPABASE_ANON_KEY", ""))
    relay_enabled: bool = field(default_factory=lambda: os.environ.get("RELAY_ENABLED", "true").lower() == "true")

    # Serial
    serial_port: str = field(default_factory=lambda: os.environ.get("SERIAL_PORT", ""))
    serial_baud: int = field(default_factory=lambda: _int("SERIAL_BAUD", 115200))
    serial_timeout: float = field(default_factory=lambda: _float("SERIAL_TIMEOUT", 1.0))
    serial_reconnect_delay: float = field(default_factory=lambda: _float("SERIAL_RECONNECT_DELAY", 2.0))

    # HTTP / WebSocket
    http_host: str = field(default_factory=lambda: os.environ.get("HTTP_HOST", "0.0.0.0"))
    http_port: int = field(default_factory=lambda: _int("HTTP_PORT", 8000))

    # Attacks
    jump_offset_m: float = field(default_factory=lambda: _float("JUMP_OFFSET_M", 50.0))
    drag_rate_mps: float = field(default_factory=lambda: _float("DRAG_RATE_MPS", 0.5))
    replay_repo: str = field(default_factory=lambda: os.environ.get("REPLAY_REPO", "recordings"))

    # Detectors
    nis_threshold: float = field(default_factory=lambda: _float("NIS_THRESHOLD", 7.815))  # chi2 df=2, ~97.5%
    cusum_k: float = field(default_factory=lambda: _float("CUSUM_K", 0.5))
    cusum_h: float = field(default_factory=lambda: _float("CUSUM_H", 6.0))
    baro_alt_delta_m: float = field(default_factory=lambda: _float("BARO_ALT_DELTA_M", 25.0))
    phys_max_speed_mps: float = field(default_factory=lambda: _float("PHYS_MAX_SPEED_MPS", 25.0))
    phys_max_accel_mps2: float = field(default_factory=lambda: _float("PHYS_MAX_ACCEL_MPS2", 20.0))
    phys_teleport_m: float = field(default_factory=lambda: _float("PHYS_TELEPORT_M", 40.0))
    replay_suspicion_limit: int = field(default_factory=lambda: _int("REPLAY_SUSPICION_LIMIT", 8))

    @property
    def relay_configured(self) -> bool:
        return bool(self.supabase_url and self.supabase_anon_key) and self.relay_enabled


def load() -> Settings:
    try:
        from dotenv import load_dotenv

        load_dotenv()
    except ImportError:
        pass
    return Settings()
