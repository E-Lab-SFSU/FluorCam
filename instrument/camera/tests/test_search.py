"""find-card: grid planning, pixel-to-stage mapping, and an end-to-end search on a synthetic bed."""

import json
import re
from types import SimpleNamespace

import numpy as np
import pytest

import fluorcam_camera.grab as grab_mod
import fluorcam_camera.stage as stage_mod
from fluorcam_camera.__main__ import main
from fluorcam_camera.search import (bin_frame, field_mm, grid_axis, pixel_offsets_mm, serpentine)
from test_mosaic import CARD_CENTRE, FRAME_HW, J_TRUE, render
from test_seek_cli import FakeGantry

pytest.importorskip("PIL")


def test_grid_axis_covers_ends_within_step():
    xs = grid_axis(3.0, 352.0, 80.0)
    assert xs[0] == 3.0 and xs[-1] == 352.0
    assert max(np.diff(xs)) <= 80.0 + 1e-9
    assert grid_axis(5.0, 5.0, 10.0) == [5.0]


def test_serpentine_alternates_rows():
    pts = serpentine([0, 1, 2], [10, 20])
    assert pts == [(0, 10), (1, 10), (2, 10), (2, 20), (1, 20), (0, 20)]


def test_pixel_offsets_match_the_renderer():
    # A frame taken at stage d shows scene point d - J^-1 u at pixel offset u.
    b = 8
    off = pixel_offsets_mm((FRAME_HW[0] // b, FRAME_HW[1] // b), b, FRAME_HW, J_TRUE)
    u = np.array([3 * b + (b - 1) / 2 - (FRAME_HW[1] - 1) / 2, 5 * b + (b - 1) / 2 - (FRAME_HW[0] - 1) / 2])
    assert off[5, 3] == pytest.approx(-(np.linalg.inv(J_TRUE) @ u))
    fx, fy = field_mm(J_TRUE, FRAME_HW)
    assert fx == pytest.approx(FRAME_HW[1] / 8.37, rel=0.1) and fy == pytest.approx(FRAME_HW[0] / 8.05, rel=0.1)   # rotation widens the footprint
    assert bin_frame(np.ones((17, 33)), 8).shape == (2, 4)


def run(tmp_path, monkeypatch, scene_origin, extra=()):
    g = FakeGantry(start=(150.0, 150.0))
    monkeypatch.setattr(stage_mod, "MoonrakerHttp", lambda *_a, **_k: g)
    monkeypatch.setattr(stage_mod.time, "sleep", lambda _s: None)

    def fake_grab(**_kw):
        return SimpleNamespace(frame=render((g.xy[0] - scene_origin[0], g.xy[1] - scene_origin[1])))

    monkeypatch.setattr(grab_mod, "grab_frame", fake_grab)
    cal = tmp_path / "cal.json"
    cal.write_text(json.dumps({"J_mosaic": J_TRUE.tolist()}))
    out = tmp_path / "find"
    code = main(["find-card", "--calibration", str(cal), "--exposure-us", "1000", "--gain", "210",
                 "--settle-s", "0", "--card-mm", "86", "--out", str(out), *extra])
    return code, g, json.loads((out / "summary.json").read_text()), out


def test_finds_the_card_and_centres_on_the_star(tmp_path, monkeypatch):
    origin = np.array([95.0, 250.0])
    code, g, s, out = run(tmp_path, monkeypatch, origin, extra=["--center"])
    card = origin + CARD_CENTRE
    assert code == 0 and s["found"]
    assert len(s["cards"]) == 1
    c = s["cards"][0]
    assert c["center_xy"] == pytest.approx(card.tolist(), abs=1.5)
    assert c["bbox_size_mm"][0] == pytest.approx(85.6, abs=6)      # bounding box of a 2.5 deg tilted card
    assert c["bbox_size_mm"][1] == pytest.approx(54.0, abs=6)
    assert s["star_center_xy"] == pytest.approx(card.tolist(), abs=0.3)
    assert (out / "map.png").exists()
    assert all(l == stage_mod.HOME_XY for l in "\n".join(g.sent).splitlines() if l.startswith("G28"))
    assert not any(re.search(r"\bZ", l) for l in "\n".join(g.sent).splitlines() if l.startswith("G1"))
    assert g.max_xy[0] <= 355.0 - 3.0 + 1e-6 and g.max_xy[1] <= 364.0 - 3.0 + 1e-6
    assert g.max_accel == 40000.0                                     # restored
    assert g.sent[-1] == "M84"


def test_reports_not_found_and_still_releases(tmp_path, monkeypatch):
    code, g, s, _ = run(tmp_path, monkeypatch, scene_origin=(900.0, 900.0))   # card far off the bed
    assert code == 3 and s["found"] is False and s["cards"] == []
    assert g.sent[-1] == "M84"
    assert g.max_accel == 40000.0


def test_finds_two_cards(tmp_path, monkeypatch):
    a, b = np.array([95.0, 250.0]), np.array([250.0, 90.0])
    g = FakeGantry(start=(150.0, 150.0))
    monkeypatch.setattr(stage_mod, "MoonrakerHttp", lambda *_a, **_k: g)
    monkeypatch.setattr(stage_mod.time, "sleep", lambda _s: None)

    def fake_grab(**_kw):
        fa = render((g.xy[0] - a[0], g.xy[1] - a[1])).astype(np.int32)
        fb = render((g.xy[0] - b[0], g.xy[1] - b[1]), gain=0.8).astype(np.int32)   # dimmer, e.g. out of focus
        bed = render((g.xy[0] + 900.0, g.xy[1] + 900.0)).astype(np.int32)
        return SimpleNamespace(frame=np.clip(fa + fb - bed, 0, 65535).astype(np.uint16))

    monkeypatch.setattr(grab_mod, "grab_frame", fake_grab)
    cal = tmp_path / "cal.json"
    cal.write_text(json.dumps({"J_mosaic": J_TRUE.tolist()}))
    out = tmp_path / "find2"
    code = main(["find-card", "--calibration", str(cal), "--exposure-us", "1000", "--gain", "210",
                 "--settle-s", "0", "--card-mm", "86", "--center", "2", "--out", str(out)])
    s = json.loads((out / "summary.json").read_text())
    assert code == 0 and len(s["cards"]) == 2
    got = sorted(tuple(c["center_xy"]) for c in s["cards"])
    want = sorted(tuple(v) for v in ((a + CARD_CENTRE).tolist(), (b + CARD_CENTRE).tolist()))
    for g_, w_ in zip(got, want):
        assert g_ == pytest.approx(w_, abs=1.5)
    assert s["star_center_xy"] == pytest.approx(s["cards"][1]["center_xy"], abs=1.0)
    assert g.sent[-1] == "M84"
