import re

import pytest

from fluorcam_camera.stage import DEFAULT_ACCEL, AccelLimit


class FakeKlipper:
    """Tracks max_accel through SET_VELOCITY_LIMIT, like Klipper's toolhead."""

    def __init__(self, max_accel=40000.0, fail_on=None):
        self.max_accel = max_accel
        self.sent = []
        self.fail_on = fail_on

    def gcode(self, script):
        self.sent.append(script)
        if self.fail_on and self.fail_on in script:
            raise RuntimeError("klipper went away")
        m = re.fullmatch(r"SET_VELOCITY_LIMIT ACCEL=(\d+)", script)
        if m:
            self.max_accel = float(m.group(1))

    def query(self, *objects):
        assert objects == ("toolhead=max_accel",)
        return {"toolhead": {"max_accel": self.max_accel}}


def test_caps_and_restores():
    k = FakeKlipper()
    lim = AccelLimit(k, 500)
    assert lim.apply() == 40000.0
    assert k.max_accel == 500
    lim.restore()
    assert k.max_accel == 40000
    lim.restore()                                  # second restore is a no-op
    assert k.sent == ["SET_VELOCITY_LIMIT ACCEL=500", "SET_VELOCITY_LIMIT ACCEL=40000"]


def test_default_is_gentle():
    assert DEFAULT_ACCEL <= 1000


@pytest.mark.parametrize("cap", [0, -1])
def test_zero_leaves_accel_alone(cap):
    k = FakeKlipper()
    lim = AccelLimit(k, cap)
    assert lim.apply() is None
    lim.restore()
    assert k.sent == [] and k.max_accel == 40000


def test_never_raises_the_limit():
    k = FakeKlipper(max_accel=300.0)              # e.g. printer.cfg already lowered
    lim = AccelLimit(k, 500)
    assert lim.apply() is None
    lim.restore()
    assert k.sent == [] and k.max_accel == 300


def test_restore_failure_propagates_and_cli_reports_it(capsys):
    from fluorcam_camera.__main__ import restore_accel

    k = FakeKlipper(fail_on="ACCEL=40000")
    lim = AccelLimit(k, 500)
    lim.apply()
    assert restore_accel(lim) == 1
    assert "stays capped until Klipper restarts" in capsys.readouterr().err
