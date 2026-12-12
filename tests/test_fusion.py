from hub.detectors.base import CheckResult
from hub.fusion import fuse


def res(name, flag=False, warn=False, available=True):
    return CheckResult(name, name, available, flag=flag, warn=warn, value=1.0, threshold=5.0, reason="r")


def test_trusted_when_clean():
    out = fuse({"nis": res("nis"), "cusum": res("cusum")}, "IDLE", 0.0, 0.0)
    assert out["state"] == "TRUSTED"


def test_suspect_on_warn_only():
    out = fuse({"cusum": res("cusum", warn=True)}, "DRAG", 1.0, 0.0)
    assert out["state"] == "SUSPECT"
    assert out["attack_type"] == "DRAG"


def test_rejected_on_hard_flag():
    out = fuse({"nis": res("nis", flag=True)}, "JUMP", 0.0, 0.0)
    assert out["state"] == "REJECTED"
    assert out["attack_type"] == "JUMP"
    assert out["reasons"]


def test_missing_check_reduces_sigma_not_state():
    out = fuse({"nis": res("nis", available=False)}, "IDLE", 0.0, 0.0)
    assert out["state"] == "TRUSTED"
    assert out["sigma"] < 1.0
