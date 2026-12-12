from hub.protocol import validate_sensor_frame, parse_command, make_ack, MODES


def test_valid_frame():
    v = validate_sensor_frame({"ts": 1.0, "fix": 1, "lat": 43.7, "lon": 7.2, "sats": 9})
    assert v.ok and v.value["fix"] == 1


def test_bad_lat_rejected():
    v = validate_sensor_frame({"fix": 1, "lat": 200.0, "lon": 0.0})
    assert not v.ok


def test_parse_command():
    cmd = parse_command({"cmd": "JUMP", "params": {"distance_m": 50}, "ts": 1, "seq": 3}, "relay")
    assert cmd and cmd.seq == 3 and cmd.cmd in MODES


def test_invalid_command_rejected():
    assert parse_command({"cmd": "EXPLODE", "seq": 1}, "relay") is None


def test_ack_envelope():
    cmd = parse_command({"cmd": "DRAG", "seq": 2}, "lan")
    ack = make_ack(cmd, "APPLIED", "ok")
    assert ack["seq"] == 2 and ack["status"] == "APPLIED"
