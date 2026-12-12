import asyncio
import json
import threading

from hub.hub import Hub
from hub.protocol import validate_sensor_frame
from hub.ws_broker import WSBroker


def test_hub_end_to_end_jump_and_reset():
    hub = Hub()
    sent_verdicts = []
    hub.reader.write_line = lambda obj: sent_verdicts.append(obj) or True

    raw = {
        "ts": 1.0, "fix": 1, "lat": 12.97160, "lon": 77.59460, "alt": 920.0,
        "speed": 0.0, "sats": 9, "hdop": 1.0,
        "imu": {"ax": 0.0, "ay": 0.0, "az": 9.81, "gx": 0.0, "gy": 0.0, "gz": 0.0},
        "baro": {"pressure_hpa": 910.0, "temp_c": 26.0},
    }
    assert validate_sensor_frame(raw).ok

    hub.on_frame(raw, 100.0)
    hub.on_frame(raw, 100.2)
    assert hub.last_frame["verdict"]["state"] == "PROCEED"

    ack = hub.handle_lan_command({"cmd": "JUMP", "params": {"distance_m": 50.0}, "seq": 1})
    assert ack["status"] == "ARMED"
    hub.on_frame(raw, 100.4)
    assert hub.last_frame["verdict"]["state"] == "WARNING"
    assert hub.last_frame["verdict"]["attack_type"] == "JUMP"
    assert sent_verdicts[-1]["verdict"] == "WARNING"

    reset_ack = hub.handle_lan_command({"cmd": "RESET", "params": {}, "seq": 2})
    assert reset_ack["status"] == "APPLIED"
    hub.on_frame(raw, 100.6)
    assert hub.last_frame["verdict"]["state"] == "PROCEED"


def test_hub_no_fix_allows_attacks_while_raw_stays_untouched():
    hub = Hub()
    hub.reader.write_line = lambda obj: True
    raw = {
        "ts": 1.0, "fix": 0, "lat": None, "lon": None, "alt": None, "speed": None, "sats": 0,
        "imu": {"ax": -8.66, "ay": -0.2, "az": 5.8, "gx": 0.0, "gy": -0.04, "gz": 0.0},
        "baro": {"pressure_hpa": 918.3, "temp_c": 26.5},
    }
    assert validate_sensor_frame(raw).ok
    hub.on_frame(raw, 100.0)
    v = hub.last_frame["verdict"]
    assert v["state"] == "PROCEED"
    assert not v["checks"]["nis"]["available"]
    assert not v["checks"]["barometer"]["available"]
    assert not v["checks"]["replay"]["available"]

    assert hub.handle_lan_command({"cmd": "JUMP", "params": {"distance_m": 50.0}, "seq": 1})["status"] == "ARMED"
    hub.on_frame(raw, 100.2)
    assert hub.last_frame["raw"]["fix"] == 0
    assert hub.last_frame["verdict"]["state"] == "WARNING"
    assert hub.last_frame["verdict"]["attack_type"] == "JUMP"

    assert hub.handle_lan_command({"cmd": "RESET", "params": {}, "seq": 2})["status"] == "APPLIED"
    hub.on_frame(raw, 100.4)
    assert hub.last_frame["verdict"]["state"] == "PROCEED"

    assert hub.handle_lan_command({"cmd": "DRAG", "params": {"rate_mps": 0.5}, "seq": 3})["status"] == "ARMED"
    hub.on_frame(raw, 100.6)
    assert hub.last_frame["verdict"]["state"] == "WARNING"
    assert hub.last_frame["verdict"]["attack_type"] == "DRAG"

    assert hub.handle_lan_command({"cmd": "JAM", "params": {}, "seq": 4})["status"] == "ARMED"
    hub.on_frame(raw, 100.8)
    assert hub.last_frame["verdict"]["state"] == "NOT TRUSTED"
    hub.on_frame(raw, 103.0)
    assert hub.last_frame["verdict"]["state"] == "WARNING"


def test_hub_drag_trips_cusum():
    hub = Hub()
    hub.reader.write_line = lambda obj: True
    raw = {
        "ts": 1.0, "fix": 1, "lat": 12.97160, "lon": 77.59460, "alt": 920.0,
        "speed": 0.0, "sats": 9, "hdop": 1.0,
        "imu": {"ax": 0.0, "ay": 0.0, "az": 9.81, "gx": 0.0, "gy": 0.0, "gz": 0.0},
        "baro": {"pressure_hpa": 910.0, "temp_c": 26.0},
    }
    t = 100.0
    for _ in range(15):
        hub.on_frame(raw, t)
        t += 0.5
    assert hub.last_frame["verdict"]["state"] == "PROCEED"
    hub.handle_lan_command({"cmd": "DRAG", "params": {"rate_mps": 1.0}, "seq": 1})
    for _ in range(60):
        hub.on_frame(raw, t)
        t += 0.5
        if hub.last_frame["verdict"]["checks"]["cusum"]["flag"]:
            break
    assert hub.last_frame["verdict"]["checks"]["cusum"]["flag"]
    assert hub.last_frame["verdict"]["state"] == "WARNING"


def test_ws_broker_cross_thread_delivery():
    async def run():
        broker = WSBroker()
        q = broker.add()
        t = threading.Thread(target=lambda: broker.broadcast({"type": "frame", "ok": True}))
        t.start()
        t.join()
        msg = json.loads(await asyncio.wait_for(q.get(), timeout=1.0))
        broker.remove(q)
        assert msg == {"type": "frame", "ok": True}

    asyncio.run(run())


def test_hub_replay_works_even_without_gps_antenna_fix():
    hub = Hub()
    hub.reader.write_line = lambda obj: True
    raw = {
        "ts": 1.0, "fix": 0, "lat": None, "lon": None, "alt": None, "speed": None, "sats": 0,
        "imu": {"ax": -8.66, "ay": -0.2, "az": 5.8, "gx": 0.0, "gy": -0.04, "gz": 0.0},
        "baro": {"pressure_hpa": 918.3, "temp_c": 26.5},
    }
    hub.on_frame(raw, 100.0)
    assert hub.last_frame["verdict"]["state"] == "PROCEED"

    hub.handle_lan_command({"cmd": "REPLAY", "params": {"track": "sample_track"}, "seq": 1})
    for i in range(10):
        hub.on_frame(raw, 100.2 + i * 0.2)
    v = hub.last_frame["verdict"]
    assert v["state"] == "WARNING"
    assert v["checks"]["replay"]["flag"]
    assert v["checks"]["barometer"]["flag"]
