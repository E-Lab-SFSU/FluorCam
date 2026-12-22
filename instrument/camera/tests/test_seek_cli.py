"""End to end: seek-edges with a fake gantry (Klipper over Moonraker) and a synthetic camera."""

import json
import re
from types import SimpleNamespace

import numpy as np
import pytest

import fluorcam_camera.grab as grab_mod
import fluorcam_camera.stage as stage_mod
from fluorcam_camera.__main__ import main
from test_mosaic import CARD_CENTRE, J_TRUE, render
from test_target import FakeMoonraker

pytest.importorskip("PIL")


class FakeGantry(FakeMoonraker):
    def __init__(self, **kw):
        super().__init__(**kw)
        self.max_accel = 40000.0
        self.max_xy = [0.0, 0.0]

    def gcode(self, script):
        for line in script.splitlines():
            m = re.fullmatch(r"SET_VELOCITY_LIMIT ACCEL=(\d+)", line)
            if m:
                self.max_accel = float(m.group(1))
        super().gcode(script)
        self.max_xy = [max(self.max_xy[0], self.xy[0]), max(self.max_xy[1], self.xy[1])]

    def query(self, *objects):
        q = super().query(*objects)
        q["toolhead"]["max_accel"] = self.max_accel
        return q


def run(tmp_path, monkeypatch, scene_origin):
    g = FakeGantry(start=(200.0, 300.0))
    monkeypatch.setattr(stage_mod, "MoonrakerHttp", lambda *_a, **_k: g)
    monkeypatch.setattr(stage_mod.time, "sleep", lambda _s: None)

    def fake_grab(**_kw):
        return SimpleNamespace(frame=render((g.xy[0] - scene_origin[0], g.xy[1] - scene_origin[1])))

    monkeypatch.setattr(grab_mod, "grab_frame", fake_grab)
    cal = tmp_path / "cal.json"
    cal.write_text(json.dumps({"J_mosaic": J_TRUE.tolist()}))
    out = tmp_path / "seek"
    star = np.array(scene_origin) + CARD_CENTRE
    code = main(["seek-edges", "--goto", f"{star[0] + 1.5:.3f}", f"{star[1] - 1.0:.3f}",
                 "--calibration", str(cal), "--exposure-us", "1000", "--gain", "210",
                 "--settle-s", "0", "--out", str(out)])
    return code, g, json.loads((out / "summary.json").read_text()), star


def test_all_edges_in_reach(tmp_path, monkeypatch):
    code, g, s, star = run(tmp_path, monkeypatch, scene_origin=(200.0, 280.0))
    assert code == 0
    assert s["star_center_xy"] == pytest.approx(star.tolist(), abs=0.3)
    assert s["card_width_mm"] == pytest.approx(85.6, abs=0.6)    # edges measured on lines through the star
    assert s["card_height_mm"] == pytest.approx(54.0, abs=0.6)
    assert all(c["in_reach"] for c in s["corners"].values())
    assert g.max_accel == 40000.0                                   # restored
    assert g.sent[-1] == "M84"
    assert g.xy == pytest.approx(star.tolist(), abs=0.3)           # back on the star


def test_edge_just_past_the_limit_is_seen_but_its_corners_are_not_visited(tmp_path, monkeypatch):
    code, g, s, _ = run(tmp_path, monkeypatch, scene_origin=(200.0, 340.0))   # +Y edge near Y 365
    assert code == 0
    assert s["edges_xy"]["+Y"] == pytest.approx(365.0, abs=0.6)     # seen from inside the limit
    assert not s["corners"]["+X+Y"]["in_reach"] and not s["corners"]["-X+Y"]["in_reach"]
    assert s["corners"]["-X-Y"]["in_reach"]
    assert g.max_xy[1] <= 364.0 - 3.0 + 1e-6                        # camera never past the limit minus margin
    assert g.sent[-1] == "M84"


def test_edge_beyond_sight_is_reported_not_driven_into(tmp_path, monkeypatch):
    code, g, s, _ = run(tmp_path, monkeypatch, scene_origin=(200.0, 356.0))   # +Y edge near Y 381
    assert code == 0
    assert s["edge_status"]["+Y"] == "beyond_reach" and s["edges_xy"]["+Y"] is None
    assert s["card_height_mm"] is None and s["corners"] is None
    assert g.max_xy[1] <= 364.0 - 3.0 + 1e-6
    assert all(l == stage_mod.HOME_XY for l in "\n".join(g.sent).splitlines() if l.startswith("G28"))
    assert g.sent[-1] == "M84"
