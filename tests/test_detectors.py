from hub.config import Settings
from hub.detectors.nis import NISDetector
from hub.detectors.cusum import CUSUMDetector
from hub.detectors.barometer import BarometerDetector
from hub.detectors.physics import PhysicsDetector
from hub.detectors.signal_health import SignalHealthDetector
from hub.detectors.replay_check import ReplayDetector


def frame(**kw):
    f = {"fix": 1, "lat": 43.69640, "lon": 7.26880, "alt": 12.0, "speed": 0.0,
         "sats": 9, "hdop": 1.1,
         "imu": {"ax": 0.0, "ay": 0.0, "az": 9.81, "gx": 0, "gy": 0, "gz": 0},
         "baro": {"pressure_hpa": 1013.2}}
    f.update(kw); return f


def test_nis_seeds_without_flag():
    d = NISDetector(); s = Settings()
    r = d.update(frame(), frame(), 0.0, 0.1, s)
    assert r.available and not r.flag


def test_cusum_accumulates_on_high_nis():
    s = Settings(); s.cusum_k = 0.1; s.cusum_h = 2.0
    nis = NISDetector(); c = CUSUMDetector(nis)
    flag = False
    for _ in range(20):
        nis.nis = 12.0
        r = c.update(frame(), frame(), 0.0, 0.1, s)
        flag = r.flag
    assert flag and r.value >= s.cusum_h


def test_baro_altitude_gap_flags():
    s = Settings(); s.baro_alt_delta_m = 25.0
    d = BarometerDetector()
    for _ in range(20):
        r = d.update(frame(alt=12.0), frame(), 0.0, 0.1, s)
    r = d.update(frame(alt=90.0, baro={"pressure_hpa": 1013.2}), frame(alt=12.0), 0.0, 0.1, s)
    assert r.flag


def test_physics_teleport_flags():
    s = Settings(); s.phys_teleport_m = 40.0; s.phys_max_speed_mps = 25.0
    d = PhysicsDetector()
    d.update(frame(lat=43.69640, lon=7.26880), frame(), 0.0, 0.1, s)
    r = d.update(frame(lat=43.69730, lon=7.26880), frame(), 1.0, 0.5, s)
    assert r.flag


def test_signal_drop_flags():
    s = Settings(); d = SignalHealthDetector()
    for _ in range(5):
        d.update(frame(sats=9, hdop=1.1), frame(), 0.0, 0.2, s)
    r = d.update(frame(sats=3, hdop=1.1), frame(), 0.0, 0.2, s)
    assert r.flag


def test_replay_mismatch_flags():
    s = Settings(); s.replay_suspicion_limit = 5
    d = ReplayDetector()
    mismatched = frame(speed=1.2, imu={"ax": 0.0, "ay": 0.0, "az": 9.81, "gx": 0, "gy": 0, "gz": 0})
    r = None
    for _ in range(8):
        r = d.update(mismatched, mismatched, 0.0, 0.2, s)
    assert r.flag


def test_baro_calibrates_local_geoid_and_qnh_offset():
    s = Settings(); s.baro_alt_delta_m = 25.0
    d = BarometerDetector()
    # Real elevation ~900m with local pressure offset: 60m static offset shouldn't flag
    for _ in range(20):
        r = d.update(frame(alt=900.0, baro={"pressure_hpa": 916.0}), frame(), 0.0, 0.1, s)
    assert not r.flag
    # Sudden 40m altitude spoof should still flag
    r = d.update(frame(alt=940.0, baro={"pressure_hpa": 916.0}), frame(), 0.0, 0.1, s)
    assert r.flag


def test_replay_detects_stationary_tilted_imu():
    s = Settings(); s.replay_suspicion_limit = 5
    d = ReplayDetector()
    # Tilted desk orientation: gravity split across X and Z (norm still ~9.81)
    tilted = frame(speed=1.5, imu={"ax": 4.9, "ay": 0.0, "az": 8.49, "gx": 0, "gy": 0, "gz": 0})
    r = None
    for _ in range(6):
        r = d.update(tilted, tilted, 0.0, 0.2, s)
    assert r.flag


def test_nis_does_not_reseed_on_zero_dt():
    s = Settings()
    d = NISDetector()
    d.update(frame(lat=43.69640, lon=7.26880), frame(), 1.0, 0.0, s)
    r = d.update(frame(lat=43.69700, lon=7.26880), frame(), 1.0, 0.0, s)
    assert r.flag
