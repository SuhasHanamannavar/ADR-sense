from hub.detectors.base import CheckResult
from hub.fusion import fuse


def res(name, flag=False, warn=False, available=True):
    return CheckResult(name, name, available, flag=flag, warn=warn, value=1.0, threshold=5.0, reason="r")


def test_proceed_when_clean():
    out = fuse({"nis": res("nis"), "cusum": res("cusum")}, "IDLE", 0.0, 0.0)
    assert out["state"] == "PROCEED"


def test_not_trusted_on_warn_only():
    out = fuse({"cusum": res("cusum", warn=True)}, "DRAG", 1.0, 0.0)
    assert out["state"] == "NOT TRUSTED"
    assert out["attack_type"] == "DRAG"


def test_warning_on_hard_flag():
    out = fuse({"nis": res("nis", flag=True)}, "JUMP", 0.0, 0.0)
    assert out["state"] == "WARNING"
    assert out["attack_type"] == "JUMP"
    assert out["reasons"]


def test_missing_check_reduces_sigma_not_state():
    out = fuse({"nis": res("nis", available=False)}, "IDLE", 0.0, 0.0)
    assert out["state"] == "PROCEED"
    assert out["sigma"] < 1.0


def test_jam_triggers_not_trusted_then_warning_even_without_fix():
    out1 = fuse({"signal": res("signal")}, "JAM", 0.5, 0.5)
    assert out1["state"] == "NOT TRUSTED"
    out2 = fuse({"signal": res("signal")}, "JAM", 2.5, 2.5)
    assert out2["state"] == "WARNING"
