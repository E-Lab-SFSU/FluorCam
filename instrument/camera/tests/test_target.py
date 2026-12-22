import numpy as np
import pytest

from fluorcam_camera.stage import HOME_XY, StageError, XYStage, corexy_travel
from fluorcam_camera.target import CenteringPlan, calibrate, frame_offset, run_centering, star_center


def star(h=600, w=900, center=(450.0, 300.0), spokes=36, texture=0.0, seed=0):
    y, x = np.mgrid[0:h, 0:w].astype(float)
    img = np.where(np.sin(spokes * np.arctan2(y - center[1], x - center[0])) > 0, 200.0, 30.0)
    rng = np.random.default_rng(seed)
    if texture:
        img += texture * np.sin(x * 2.1) * np.sin(y * 2.3)      # print halftone-ish pattern
        img += rng.normal(0, texture / 2, img.shape)
    return img


@pytest.mark.parametrize("center", [(450.0, 300.0), (311.4, 222.7), (600.2, 401.9)])
def test_star_center_accuracy(center):
    cx, cy = star_center(star(center=center, texture=25.0))
    assert abs(cx - center[0]) < 1.5 and abs(cy - center[1]) < 1.5


def test_frame_offset_sign():
    off = frame_offset(star(center=(400.0, 350.0)))
    assert off[0] == pytest.approx(400.0 - 449.5, abs=1.5)
    assert off[1] == pytest.approx(350.0 - 299.5, abs=1.5)


class FakeXY:
    """Image offset = off0 + J_true @ position (camera rotated ~2 deg, slightly anisotropic)."""

    J_TRUE = np.array([[-83.7, -0.8], [2.6, 80.5]])

    def __init__(self, off0=(-140.0, -165.0)):
        self.off0 = np.array(off0)
        self.p = np.zeros(2)
        self.moves = []

    def move(self, dx, dy):
        self.moves.append((dx, dy))
        self.p = np.array([dx, dy])

    def measure(self, _tag):
        return self.off0 + self.J_TRUE @ self.p


def test_centering_calibrates_and_converges():
    st = FakeXY()
    r = run_centering(CenteringPlan(), st.move, st.measure)
    assert r.converged and np.hypot(*r.offset_px) < 1e-6
    assert np.allclose(r.J_px_per_mm, FakeXY.J_TRUE, atol=1e-3)
    assert st.moves[:2] == [(2.0, 0.0), (0.0, 2.0)]


def test_centering_with_given_calibration_skips_cal_moves():
    st = FakeXY()
    r = run_centering(CenteringPlan(), st.move, st.measure, J=FakeXY.J_TRUE)
    assert r.converged and len(st.moves) == 1


def test_centering_refuses_large_correction():
    st = FakeXY(off0=(-5000.0, 0.0))
    with pytest.raises(RuntimeError):
        run_centering(CenteringPlan(max_step_mm=10), st.move, st.measure)


def test_calibration_must_shift_image():
    J = calibrate(np.zeros(2), np.array([1.0, 0]), np.array([0, 1.0]), 2.0)
    assert J.shape == (2, 2)
    with pytest.raises(RuntimeError):
        run_centering(CenteringPlan(), lambda dx, dy: None, lambda _t: np.zeros(2))


def test_corexy_travel():
    # A = x + y, B = x - y; 80 steps/mm
    before = {"stepper_x": 0, "stepper_y": 0}
    after = {"stepper_x": int((134 + 40) * 80), "stepper_y": int((134 - 40) * 80)}
    assert corexy_travel(before, after, 1 / 80) == pytest.approx((134.0, 40.0))


class FakeMoonraker:
    """Enough Klipper for XYStage: SET_KINEMATIC_POSITION, G1, G28 X Y, GET_POSITION, M84."""

    def __init__(self, start=(213.0, 320.0), target=0.0):
        self.xy = list(start)               # true physical position
        self.k = [0.0, 0.0, 0.0]            # Klipper's belief
        self.homed, self.target = "", target
        self.steps = {"stepper_x": 1000, "stepper_y": -500}
        self.sent, self.store = [], []

    def _move_true(self, dx, dy):
        self.xy[0] += dx; self.xy[1] += dy
        self.steps["stepper_x"] += round((dx + dy) * 80)
        self.steps["stepper_y"] += round((dx - dy) * 80)

    def gcode(self, script):
        self.sent.append(script)
        self.store.append({"type": "command", "message": script})
        for line in script.splitlines():
            w = line.split()
            if w[0] == "SET_KINEMATIC_POSITION":
                for kv in w[1:]:
                    a, v = kv.split("="); self.k["XYZ".index(a)] = float(v)
                self.homed = "xyz"
            elif w[0] == "G1":
                kv = {t[0]: float(t[1:]) for t in w[1:]}
                assert "Z" not in kv
                dx, dy = kv.get("X", self.k[0]) - self.k[0], kv.get("Y", self.k[1]) - self.k[1]
                self._move_true(dx, dy)
                self.k[0], self.k[1] = kv.get("X", self.k[0]), kv.get("Y", self.k[1])
            elif w[0] == "G28":
                assert line == HOME_XY
                self._move_true(355 - self.xy[0], 364 - self.xy[1])        # to the stops
                self._move_true(0, -4); self._move_true(-7, 0)              # back off to 348, 360
                self.k = [348.0, 360.0, 0.0]; self.homed = "xyz"             # set_position_z: 0
            elif w[0] == "GET_POSITION":
                self.store.append({"type": "response",
                                   "message": f"// mcu: stepper_x:{self.steps['stepper_x']} stepper_y:{self.steps['stepper_y']}\n// stepper: ..."})
            elif w[0] == "M84":
                self.homed = ""

    def query(self, *objects):
        return {"webhooks": {"state": "ready"}, "extruder": {"target": self.target},
                "toolhead": {"homed_axes": self.homed, "position": self.k + [0.0]},
                "configfile": {"settings": {"stepper_x": {"rotation_distance": 40, "full_steps_per_rotation": 200,
                                                          "microsteps": 16}}}}

    def gcode_store(self, count=50):
        return self.store[-count:]


def xy(t, envelope=15):
    return XYStage(t, envelope_mm=envelope, sleep=lambda _s: None)


def test_xy_never_homes_z_or_moves_z():
    t = FakeMoonraker()
    s = xy(t)
    s.start(home=True)
    s.move(2, -3)
    s.release()
    text = "\n".join(t.sent)
    assert "G28" in text and all(l == HOME_XY for l in text.splitlines() if l.startswith("G28"))
    assert not any(" Z" in l for l in text.splitlines() if l.startswith("G1"))
    assert t.sent[-1] == "M84"


def test_xy_home_returns_to_start():
    t = FakeMoonraker(start=(213.0, 320.0))
    s = xy(t)
    s.start(home=True)
    assert t.xy == pytest.approx([213.0, 320.0], abs=0.02)
    assert s.absolute() == pytest.approx((213.0, 320.0), abs=0.02)


def test_xy_goto_absolute():
    t = FakeMoonraker(start=(100.0, 100.0))
    s = xy(t)
    s.start(home=True, goto=(220.98, 319.86))
    assert t.xy == pytest.approx([220.98, 319.86], abs=0.02)


def test_xy_refuses_outside_envelope_and_goto_without_home():
    t = FakeMoonraker()
    s = xy(t, envelope=5)
    s.start()
    with pytest.raises(StageError):
        s.move(5.5, 0)
    with pytest.raises(StageError):
        xy(FakeMoonraker()).start(goto=(1.0, 2.0))


def test_xy_refuses_hot_nozzle():
    with pytest.raises(StageError):
        xy(FakeMoonraker(target=200.0)).start()


def test_xy_unhomed_has_no_absolute():
    s = xy(FakeMoonraker())
    s.start()
    s.move(1, 1)
    assert s.absolute() is None
