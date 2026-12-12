import math
from hub.geometry import (meters_to_degrees, apply_offset, enu_offset_m,
                          haversine_m, pressure_to_altitude_m, nmea_checksum)


def test_fifty_meter_north_offset():
    dlat, dlon = meters_to_degrees(50.0, 0.0, 43.0)
    assert abs(dlat - 50 / 111320.0) < 1e-12
    assert dlon == 0.0


def test_east_offset_grows_with_latitude():
    _, dlon0 = meters_to_degrees(0.0, 50.0, 0.0)
    _, dlon45 = meters_to_degrees(0.0, 50.0, 45.0)
    assert dlon45 > dlon0
    assert abs(dlon45 - dlon0 / math.cos(math.radians(45))) < 1e-9


def test_apply_offset_roundtrip_distance():
    lat, lon = 43.6964, 7.2688
    nlat, nlon = apply_offset(lat, lon, 50.0, 0.0)
    assert abs(haversine_m(lat, lon, nlat, nlon) - 50.0) < 1.0


def test_pressure_altitude_sea_level():
    assert abs(pressure_to_altitude_m(1013.25)) < 1.0


def test_nmea_checksum_xor_vector():
    # ord('A') ^ ord(',') ^ ord('B') = 65 ^ 44 ^ 66 = 0x2F
    assert nmea_checksum("$A,B") == "2F"


def test_enu_offset_matches_apply_offset():
    lat0, lon0 = 12.9716, 77.5946
    lat1, lon1 = apply_offset(lat0, lon0, 50.0, -25.0)
    east, north = enu_offset_m(lat0, lon0, lat1, lon1)
    assert abs(north - 50.0) < 0.01
    assert abs(east - (-25.0)) < 0.05
