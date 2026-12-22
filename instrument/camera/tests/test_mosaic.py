import json

import numpy as np
import pytest

from fluorcam_camera.mosaic import (camera_rotation_deg, compare_dimensions, field_mm, fit_J, parse_dimensions,
                                    plan_tiles, run_capture)

# Synthetic optics: ~8 px/mm (the real camera is ~82), camera rotated ~1.7 deg, X/Y 4% apart.
J_TRUE = np.array([[-8.37, -0.08], [0.26, 8.05]])
FRAME_HW = (240, 420)
CARD_MM = (85.6, 54.0)
CARD_CENTRE = np.array([3.0, -2.0])
CARD_ANGLE = np.radians(2.5)


def scene(s):
    """Brightness at scene points s (..., 2) in gantry mm: textured dark bed, textured light card."""
    rng = np.random.default_rng(7)
    tex = np.zeros(s.shape[:-1])
    for _ in range(24):
        f = rng.uniform(0.3, 1.6, 2) * rng.choice([-1, 1], 2)
        tex += np.sin(s[..., 0] * f[0] * 2 * np.pi + s[..., 1] * f[1] * 2 * np.pi + rng.uniform(0, 6.3))
    tex /= 24
    c, sn = np.cos(CARD_ANGLE), np.sin(CARD_ANGLE)
    q = s - CARD_CENTRE
    u, v = c * q[..., 0] + sn * q[..., 1], -sn * q[..., 0] + c * q[..., 1]
    dist = np.minimum(CARD_MM[0] / 2 - np.abs(u), CARD_MM[1] / 2 - np.abs(v))        # >0 inside
    card = np.clip(0.5 + dist * 8.2, 0, 1)
    star = np.where(np.sin(36 * np.arctan2(v, u)) > 0, 1.0, 0.25) * (np.hypot(u, v) < 18) + (np.hypot(u, v) >= 18)
    return 0.15 + 0.08 * tex + card * (0.65 * star - 0.08 * tex + 0.05 * tex)


def render(d_mm, gain=1.0):
    h, w = FRAME_HW
    yy, xx = np.mgrid[0:h, 0:w].astype(float)
    u = np.stack([xx - (w - 1) / 2, yy - (h - 1) / 2], axis=-1)
    s = np.asarray(d_mm) - u @ np.linalg.inv(J_TRUE).T
    return np.clip(scene(s) * gain * 4000, 0, 65535).astype(np.uint16)


def test_plan_covers_area_with_overlap():
    tiles = plan_tiles(J_TRUE, FRAME_HW, 110, 80, overlap=0.3)
    fx, fy = field_mm(J_TRUE, FRAME_HW)
    xs = sorted({t["dx_mm"] for t in tiles})
    ys = sorted({t["dy_mm"] for t in tiles})
    assert xs[-1] - xs[0] + fx >= 110 - 1e-3 and ys[-1] - ys[0] + fy >= 80 - 1e-3
    assert max(np.diff(xs)) <= 0.7 * fx + 1e-6 and max(np.diff(ys)) <= 0.7 * fy + 1e-6
    assert abs(xs[0] + xs[-1]) < 1e-6 and abs(ys[0] + ys[-1]) < 1e-6          # centred on the start
    assert [(t["row"], t["col"]) for t in tiles][:2] == [(0, 0), (0, 1)]       # raster along X


def test_plan_single_tile_when_area_fits():
    assert plan_tiles(J_TRUE, FRAME_HW, 10, 10) == [{"row": 0, "col": 0, "dx_mm": 0.0, "dy_mm": 0.0}]


def test_camera_rotation():
    assert camera_rotation_deg(J_TRUE) == pytest.approx(np.degrees(np.arctan2(0.26, 8.37)))


def test_capture_approaches_from_one_side_and_returns():
    moves = []
    tiles = plan_tiles(J_TRUE, FRAME_HW, 60, 40)
    recs = run_capture(tiles, lambda x, y: moves.append((x, y)), lambda t: {"mean": 1.0}, backlash_mm=0.5)
    assert len(recs) == len(tiles)
    for k, t in enumerate(tiles):
        assert moves[2 * k] == (t["dx_mm"] - 0.5, t["dy_mm"] - 0.5)
        assert moves[2 * k + 1] == (t["dx_mm"], t["dy_mm"])
    assert moves[-2:] == [(-0.5, -0.5), (0.0, 0.0)]


def test_capture_returns_to_start_on_error():
    moves = []

    def grab(t):
        if len(moves) > 3:
            raise RuntimeError("camera timeout")
        return {}

    with pytest.raises(RuntimeError):
        run_capture(plan_tiles(J_TRUE, FRAME_HW, 60, 40), lambda x, y: moves.append((x, y)), grab)
    assert moves[-1] == (0.0, 0.0)


def test_fit_J_recovers_matrix():
    d = np.array([[x, y] for x in (-20, 0, 20) for y in (-10, 0, 10)], float)
    P = -(J_TRUE @ d.T).T + np.array([5.0, -3.0])
    J, rms = fit_J(d, P)
    assert np.allclose(J, J_TRUE) and rms < 1e-9


@pytest.fixture(scope="module")
def synthetic_mosaic():
    pytest.importorskip("cv2")
    from fluorcam_camera.mosaic import composite, stitch_tiles

    rng = np.random.default_rng(3)
    J_cal = J_TRUE * np.array([[1.0, 1.0], [1.0, 1.0]]) + np.array([[0.15, 0.05], [-0.05, -0.2]])  # imperfect calibration
    tiles = plan_tiles(J_cal, FRAME_HW, 110, 80, overlap=0.3)
    frames = []
    for k, t in enumerate(tiles):
        actual = np.array([t["dx_mm"], t["dy_mm"]]) + rng.normal(0, 0.04, 2)   # stage repeatability
        frames.append(render(actual, gain=1.0 - 0.02 * k))                     # fading light
    res = stitch_tiles(tiles, frames, J_cal)
    img, valid, _ = composite(frames, res.positions_px, res.gains, scale=1.0)
    return tiles, frames, res, img, valid


def test_stitch_refits_J_and_gains(synthetic_mosaic):
    tiles, _, res, _, _ = synthetic_mosaic
    assert sum(p["used"] for p in res.pairs) >= len(tiles)
    assert np.allclose(res.J_fit, J_TRUE, rtol=0, atol=0.03)
    assert res.fit_rms_px < 1.5                                     # ~0.04 mm jitter at 8 px/mm
    expected = 1.0 / (1.0 - 0.02 * np.arange(len(tiles)))
    expected /= np.exp(np.mean(np.log(expected)))
    assert np.allclose(res.gains, expected, rtol=0.02)


def test_card_measured_in_mm(synthetic_mosaic):
    from fluorcam_camera.mosaic import measure_card

    _, _, res, img, valid = synthetic_mosaic
    m = measure_card(img, valid, res.J_fit, scale=1.0)
    assert m.polarity == "light" and m.complete
    assert m.long_mm == pytest.approx(CARD_MM[0], abs=0.25)
    assert m.short_mm == pytest.approx(CARD_MM[1], abs=0.25)
    assert all(abs(a - 90) < 0.3 for a in m.corner_angles_deg)
    v = compare_dimensions(m, (54.0, 85.6))
    assert abs(v["long_error_mm"]) < 0.25 and abs(v["short_error_mm"]) < 0.25


def test_card_measured_on_a_glittering_bed(synthetic_mosaic):
    """Sparse bright specks on the bed (as on the real one) must not merge into a 'light region'."""
    from fluorcam_camera.mosaic import measure_card

    _, _, res, img, valid = synthetic_mosaic
    img = img.copy()
    rng = np.random.default_rng(11)
    bright = float(np.percentile(img[valid], 99.5))
    n = int(0.002 * img.size)                                   # 2x2 specks: ~0.8% of pixels
    ys, xs = rng.integers(0, img.shape[0] - 1, n), rng.integers(0, img.shape[1] - 1, n)
    for dy in (0, 1):
        for dx in (0, 1):
            img[ys + dy, xs + dx] = np.maximum(img[ys + dy, xs + dx], bright)
    m = measure_card(img, valid, res.J_fit, scale=1.0)
    assert m.long_mm == pytest.approx(CARD_MM[0], abs=0.3)
    assert m.short_mm == pytest.approx(CARD_MM[1], abs=0.3)


def test_second_pass_recovers_overlaps_rejected_by_a_wrong_calibration():
    pytest.importorskip("cv2")
    from fluorcam_camera.mosaic import stitch_tiles

    tiles = plan_tiles(J_TRUE, FRAME_HW, 110, 80, overlap=0.3)
    frames = [render((t["dx_mm"], t["dy_mm"])) for t in tiles]
    J_short = J_TRUE * 0.95                         # backlash-shortened calibration, like 21 Dec
    one = stitch_tiles(tiles, frames, J_short, max_correction_px=6.0, passes=1)
    two = stitch_tiles(tiles, frames, J_short, max_correction_px=6.0, passes=2)
    assert sum(p["used"] for p in one.pairs) < len(one.pairs)   # single pass: all over the cap here
    assert all(p["used"] for p in two.pairs)
    assert np.allclose(two.J_fit, J_TRUE, atol=0.03)


def test_card_flagged_when_it_runs_off_the_mosaic():
    pytest.importorskip("cv2")
    from fluorcam_camera.mosaic import composite, measure_card, stitch_tiles

    tiles = plan_tiles(J_TRUE, FRAME_HW, 70, 50, overlap=0.3)      # smaller than the card
    frames = [render((t["dx_mm"], t["dy_mm"])) for t in tiles]
    res = stitch_tiles(tiles, frames, J_TRUE)
    img, valid, _ = composite(frames, res.positions_px, res.gains, scale=1.0)
    with pytest.raises(RuntimeError, match="runs off the mosaic"):
        measure_card(img, valid, J_TRUE, scale=1.0)


def test_qr_roundtrip():
    cv2 = pytest.importorskip("cv2")
    from fluorcam_camera.mosaic import decode_qr

    text = json.dumps({"card": "test", "size_mm": "85.6 x 54"})
    qr = cv2.QRCodeEncoder.create().encode(text)
    big = cv2.resize(qr, None, fx=12, fy=12, interpolation=cv2.INTER_NEAREST)
    canvas = np.full((big.shape[0] + 200, big.shape[1] + 300), 255, np.uint8)
    canvas[100:100 + big.shape[0], 150:150 + big.shape[1]] = big
    assert decode_qr(canvas) == [text]


@pytest.mark.parametrize("text, groups", [
    ("Card 85.6 x 54 mm", [[85.6, 54.0]]),
    ("size: 10x5x0.8cm", [[100.0, 50.0, 8.0]]),
    ('3.37" × 2.13"', [[85.598, 54.102]]),
])
def test_parse_dimension_groups(text, groups):
    assert parse_dimensions(text)["groups"] == groups


def test_parse_named_values():
    assert parse_dimensions("W=100mm; H: 70 mm")["values"] == [["W", 100.0], ["H", 70.0]]
