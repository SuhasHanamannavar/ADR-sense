from hub.config import Settings
from hub.attacks.engine import AttackEngine


def engine():
    return AttackEngine(Settings(), "recordings")


def base_frame():
    return {"fix": 1, "lat": 43.69640, "lon": 7.26880, "alt": 12.0,
            "speed": 0.0, "sats": 9, "hdop": 1.1,
            "imu": {"ax": 0, "ay": 0, "az": 9.81},
            "baro": {"pressure_hpa": 1013.2}}


def test_jump_shifts_position_raw_untouched():
    e = engine()
    ok, _ = e.execute("JUMP", {"distance_m": 50.0})
    assert ok
    raw = base_frame()
    attacked, meta = e.apply(raw, 1000.0)
    assert meta["transformed"]
    assert attacked["lat"] > raw["lat"]
    assert raw["lat"] == 43.69640


def test_reset_clears_offset():
    e = engine()
    e.execute("JUMP", {"distance_m": 50.0})
    e.execute("RESET", {})
    raw = base_frame()
    attacked, _ = e.apply(raw, 1001.0)
    assert attacked["lat"] == raw["lat"]


def test_drag_integrates_rate():
    e = engine()
    e.execute("DRAG", {"rate_mps": 0.5})
    e.apply(base_frame(), 10.0)
    e.apply(base_frame(), 11.0)
    assert abs(e.state.offset_n - 0.5) < 1e-6
    e.apply(base_frame(), 12.0)
    assert abs(e.state.offset_n - 1.0) < 1e-6


def test_jam_freezes_and_zeroes_fix():
    e = engine()
    e.execute("JAM", {})
    raw = base_frame()
    attacked, _ = e.apply(raw, 20.0)
    assert attacked["fix"] == 0 and attacked["sats"] == 0
    assert raw["fix"] == 1


def test_replay_replaces_gps_keeps_imu():
    e = engine()
    ok, detail = e.execute("REPLAY", {"track": "sample_track"})
    assert ok, detail
    raw = base_frame()
    attacked, _ = e.apply(raw, 30.0)
    assert "replay_label" in attacked
    assert attacked["imu"] == raw["imu"]
    assert attacked["baro"] == raw["baro"]
