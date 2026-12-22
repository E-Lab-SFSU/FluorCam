import numpy as np
import pytest

from fluorcam_camera.focus import SweepPlan, fit_peak, run_sweep, sharpness
from fluorcam_camera.stage import StageError, ZStage


def siemens_star(n=512, spokes=36):
    y, x = np.mgrid[-n // 2:n // 2, -n // 2:n // 2]
    return np.where(np.sin(spokes * np.arctan2(y, x)) > 0, 200.0, 20.0)


def box_blur(img, k):
    if k <= 1:
        return img
    out = img.copy()
    for axis in (0, 1):
        c = np.cumsum(np.pad(out, [(k, k) if a == axis else (0, 0) for a in (0, 1)], mode="edge"), axis=axis)
        hi = np.take(c, np.arange(k, k + out.shape[axis]) + k // 2, axis=axis)
        lo = np.take(c, np.arange(k, k + out.shape[axis]) - (k - k // 2), axis=axis)
        out = (hi - lo) / k
    return out


def test_sharpness_drops_with_blur():
    star = siemens_star()
    scores = [sharpness(box_blur(star, k), crop=400)[0] for k in (1, 5, 15)]
    assert scores[0] > scores[1] > scores[2]


def test_sharpness_ignores_brightness():
    star = siemens_star()
    a, _ = sharpness(star, crop=400)
    b, _ = sharpness(star * 0.5, crop=400)
    assert a == pytest.approx(b, rel=1e-4)


class FakeStage:
    """Focus curve peaked at `peak`; records every commanded dz."""

    def __init__(self, peak, plan, width=8.0):
        self.peak, self.plan, self.dz, self.moves, self.width = peak, plan, 0.0, [], width

    def move(self, dz):
        assert self.plan.allowed(dz), f"move outside envelope: {dz}"
        self.moves.append(dz)
        self.dz = dz

    def measure(self, _tag):
        return 1.0 / (1.0 + ((self.dz - self.peak) / self.width) ** 2)


@pytest.mark.parametrize("peak", [37.3, -12.6, 3.1])
def test_sweep_finds_peak_inside_envelope(peak):
    plan = SweepPlan(up_mm=100, down_mm=50)
    st = FakeStage(peak, plan)
    r = run_sweep(plan, st.move, st.measure)
    assert abs(r.best_dz_mm - peak) <= 0.25
    assert not r.at_limit
    assert st.moves[-1] == r.best_dz_mm
    assert st.moves[-2] < st.moves[-1]  # parked from below


def test_sweep_stops_at_envelope_and_flags_it():
    plan = SweepPlan(up_mm=100, down_mm=20)
    st = FakeStage(118.0, plan)
    r = run_sweep(plan, st.move, st.measure)
    assert r.best_dz_mm == 100.0
    assert r.at_limit
    assert max(st.moves) <= 100.0 and min(st.moves) >= -20.0


def test_fit_peak():
    samples = [{"stage": "x", "dz_mm": z, "sharpness": -(z - 17.9) ** 2} for z in range(10, 24, 2)]
    assert fit_peak(samples) == pytest.approx(17.9, abs=1e-6)


class FakeMoonraker:
    def __init__(self, homed="", target=0.0, slip=0.0):
        self.homed, self.target, self.slip = homed, target, slip
        self.z, self.sent = 100.0, []

    def gcode(self, script):
        self.sent.append(script)
        for line in script.splitlines():
            if line.startswith("SET_KINEMATIC_POSITION"):
                self.z = float(line.split("Z=")[1])
            elif line.startswith("G1 Z"):
                self.z = float(line.split()[1][1:]) + self.slip

    def query(self, *objects):
        return {
            "webhooks": {"state": "ready"},
            "extruder": {"target": self.target},
            "toolhead": {"homed_axes": self.homed, "position": [0.0, 0.0, self.z, 0.0]},
        }


def make_stage(t, up=10, down=10):
    return ZStage(t, up_mm=up, down_mm=down, sleep=lambda _s: None)


def test_stage_never_homes_or_moves_xy():
    t = FakeMoonraker()
    s = make_stage(t)
    s.start()
    s.move(5)
    s.move(-5)
    s.release()
    text = "\n".join(t.sent)
    assert "G28" not in text
    assert " X" not in text and " Y" not in text
    assert t.sent[-1] == "M84"


def test_stage_refuses_outside_envelope():
    t = FakeMoonraker()
    s = make_stage(t, up=10, down=5)
    s.start()
    with pytest.raises(StageError):
        s.move(10.5)
    with pytest.raises(StageError):
        s.move(-6)
    assert not any(c.startswith("G90") for c in t.sent)


def test_stage_refuses_hot_nozzle():
    with pytest.raises(StageError):
        make_stage(FakeMoonraker(target=200.0)).start()


def test_stage_detects_position_mismatch():
    s = make_stage(FakeMoonraker(slip=0.5))
    s.start()
    with pytest.raises(StageError):
        s.move(2)


def test_stage_distrusts_z_homing_by_default():
    # Any G28 through [homing_override] marks Z homed at 0, which is false without a Z stop.
    t = FakeMoonraker(homed="xyz")
    s = make_stage(t)
    s.start()
    s.release()
    assert any(c.startswith("SET_KINEMATIC_POSITION") for c in t.sent)
    assert t.sent[-1] == "M84"


def test_stage_keeps_real_homing_when_trusted():
    t = FakeMoonraker(homed="xyz")
    s = ZStage(t, up_mm=10, down_mm=10, sleep=lambda _s: None, trust_z_homing=True)
    s.start()
    s.release()
    assert not any(c.startswith(("SET_KINEMATIC_POSITION", "M84")) for c in t.sent)


class DriftingStage(FakeStage):
    """Every measurement reads `rate` higher than the one before (light fading).

    Broad focus curve (like the real one, ~4 mm depth of focus at the top).
    """

    def __init__(self, peak, plan, rate):
        super().__init__(peak, plan, width=25.0)
        self.rate, self.n = rate, 0

    def measure(self, tag):
        self.n += 1
        return super().measure(tag) * (1.0 + self.rate * self.n)

    def clock(self):
        return float(self.n)


def test_drift_correction_recovers_peak():
    plan = SweepPlan(up_mm=40, down_mm=40)
    st = DriftingStage(3.1, plan, rate=0.01)
    r = run_sweep(plan, st.move, st.measure, clock=st.clock)
    assert abs(r.best_dz_mm - 3.1) <= 0.5
    assert any(p["stage"].startswith("ref") for p in r.samples)


def test_uncorrected_drift_biases_upward():
    plan = SweepPlan(up_mm=40, down_mm=40, drift_correct=False)
    st = DriftingStage(3.1, plan, rate=0.01)
    r = run_sweep(plan, st.move, st.measure, clock=st.clock)
    assert r.best_dz_mm - 3.1 > 1.0


def test_sharpness_stable_when_light_fades():
    rng = np.random.default_rng(1)
    star = box_blur(siemens_star(800), 3)
    scores = []
    for light in (1.0, 0.5, 0.25):
        sig = star / 200.0 * 200.0 * light * 4  # electrons-ish; shot + read noise
        frame = rng.poisson(sig) + rng.normal(0, 2.0, sig.shape) + 6.0
        scores.append(sharpness(np.clip(frame, 0, 65535), crop=800)[0])
    assert max(scores) / min(scores) < 1.10
