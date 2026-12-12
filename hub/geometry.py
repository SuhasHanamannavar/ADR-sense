"""Geography and atmosphere helpers (pure stdlib)."""
from __future__ import annotations

import math

EARTH_M_PER_DEG_LAT = 111320.0


def meters_to_degrees(d_north_m: float, d_east_m: float, lat0_deg: float) -> tuple[float, float]:
    """Convert local-metre offsets to (dlat, dlon) in degrees at latitude lat0."""
    dlat = d_north_m / EARTH_M_PER_DEG_LAT
    dlon = d_east_m / (EARTH_M_PER_DEG_LAT * math.cos(math.radians(lat0_deg)))
    return dlat, dlon


def apply_offset(lat: float, lon: float, d_north_m: float, d_east_m: float) -> tuple[float, float]:
    dlat, dlon = meters_to_degrees(d_north_m, d_east_m, lat)
    return lat + dlat, lon + dlon


def enu_offset_m(lat0: float, lon0: float, lat: float, lon: float) -> tuple[float, float]:
    """East-North-Up planar offset in metres relative to a first fix."""
    dlat = math.radians(lat - lat0)
    dlon = math.radians(lon - lon0)
    north = dlat * EARTH_M_PER_DEG_LAT
    east = dlon * EARTH_M_PER_DEG_LAT * math.cos(math.radians(lat0))
    return east, north


def haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def pressure_to_altitude_m(p_hpa: float, sea_hpa: float = 1013.25) -> float:
    """International Standard Atmosphere barometric altitude."""
    if p_hpa <= 0:
        raise ValueError("pressure must be positive")
    return 44330.0 * (1.0 - (p_hpa / sea_hpa) ** (1.0 / 5.255))


def nmea_checksum(sentence: str) -> str:
    """XOR checksum between '$' and '*' for optional MITM mode."""
    body = sentence[1:].split("*")[0]
    c = 0
    for ch in body:
        c ^= ord(ch)
    return f"{c:02X}"
