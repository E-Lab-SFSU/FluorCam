import numpy as np
import pytest

from fluorcam_camera.exposure import (
    AutoExposurePolicy,
    ExposureSettings,
    auto_expose,
    brightness,
    offset_for_gain,
)


def sensor(light, raw16=False, seed=0):
    """Linear sensor: scene of radiance `light` (ADU per gain-0 microsecond at the brightest pixel)."""
    rng = np.random.default_rng(seed)
    scene = np.linspace(0.05, 1.0, 256 * 256).reshape(256, 256)
    full = 65535 if raw16 else 255

    def capture(st: ExposureSettings):
        sig = scene * light * st.effective_us
        noisy = sig + rng.normal(0, 0.3, sig.shape)
        return np.clip(noisy, 0, full).astype(np.uint16 if raw16 else np.uint8)

    return capture


@pytest.mark.parametrize("light", [1e-5, 1e-3, 0.5, 1.5])
def test_converges_across_light_levels(light):
    policy = AutoExposurePolicy()
    res, _ = auto_expose(sensor(light), policy)
    assert res.converged, res.history
    assert abs(res.level - policy.target_fraction) <= policy.tolerance * policy.target_fraction
    assert res.saturated <= 0.002


def test_prefers_exposure_before_gain():
    p = AutoExposurePolicy()
    st = p.split(1_000_000 * 10 ** (p.base_gain / 200))
    assert st == ExposureSettings(1_000_000, p.base_gain)
    longer = p.split(p.max_exposure_us * 10 ** ((p.base_gain + 100) / 200))
    assert longer.exposure_us == p.max_exposure_us and longer.gain == p.base_gain + 100


def test_bright_scene_drops_gain():
    p = AutoExposurePolicy()
    st = p.split(p.min_exposure_us * 10 ** ((p.base_gain - 60) / 200))
    assert st == ExposureSettings(p.min_exposure_us, p.base_gain - 60)


def test_reports_too_dark():
    res, _ = auto_expose(sensor(1e-12), AutoExposurePolicy())
    assert not res.converged and res.limited == "max"
    assert res.settings.gain == 500 and res.settings.exposure_us == 5_000_000


def test_reports_too_bright():
    res, _ = auto_expose(sensor(30.0), AutoExposurePolicy())
    assert not res.converged and res.limited == "min"
    assert res.settings == ExposureSettings(100, 0)


def test_saturation_backs_off():
    res, _ = auto_expose(sensor(0.2), AutoExposurePolicy())
    assert res.history[0]["saturated"] > 0.5
    assert res.converged


def test_raw16_full_scale():
    frame = np.full((8, 8), 32768, dtype=np.uint16)
    level, mean, sat = brightness(frame, 99)
    assert level == pytest.approx(0.5, abs=1e-4) and sat == 0


def test_offset_presets():
    assert offset_for_gain(0) == 3
    assert offset_for_gain(209) == 3
    assert offset_for_gain(210) == 6
    assert offset_for_gain(370) == 6
    assert offset_for_gain(500) == 120
